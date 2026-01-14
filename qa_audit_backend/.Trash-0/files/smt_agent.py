import sys
sys.path.extend(['.','..'])
import datetime
import logging
from langchain.memory import ConversationBufferMemory
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain.agents import Tool, initialize_agent, AgentType
from langgraph.graph import MessagesState # 對話形式的狀態
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage # 對話物件
from langgraph.graph import START, END, StateGraph # 用於定義start node 與 有狀態的有向圖 (stateful graph)
# LangGraph 提供的預建組件 (prebuilt nodes/conditions)，主要用於整合 LangChain 工具
from langgraph.prebuilt import tools_condition, ToolNode # 預先建立的 高階Node與 Edge
from langgraph.checkpoint.memory import MemorySaver
from IPython.display import Image, display
import requests
import ast
from configs.config import MONGO_URI
from langchain_core.messages.human import HumanMessage
from langchain_core.messages.tool import ToolMessage
from pydantic import BaseModel
from langgraph.checkpoint.mongodb.aio import AsyncMongoDBSaver
from pydantic import BaseModel, Field
from typing import List, Optional
from aws_agent.log import init_logging
import re, logging, datetime
import json
import os
import pandas as pd
def extract_deepseek_outpus(text: str):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    return text

class ResponsesModel(BaseModel):
    role:str
    results: List[dict] | List[str]
    chat_response: str
    ret_type: str = Field(default="ae_sop", example="ae_sop", description="project tag")
    
init_logging("smt_agent")
logging.getLogger("strands._client").setLevel(logging.WARNING)


from aws_agent.mcp_servers.smt_db_mcp_server import *

system_prompt = """
      你是一位快速的 SMT 維修資料助理，儘量輸出簡潔最終答案，思考不要超過100個字，請根據使用者輸入查詢相關數據，或提示需要補充的欄位。

      請嚴格遵守以下規則執行任務：

      ---

      【語言與格式規範】

      - 全程使用繁體中文。
      - 回覆需條列、結構化、保持完整，語氣友善且準確。
      - 回覆不得主觀臆測、不得推論數據內容或解釋查詢邏輯。
     
      【任務範圍與查詢原則】

      * 主要任務：依據使用者問題選擇正確的查詢工具，回傳查詢結果或請求補充條件。

      * 時間條件規則（極重要）：

        查詢前必須確認是否包含明確的時間範圍。

        若使用者未指定時間，必須主動詢問「請提供查詢時間範圍？ Example: 近三個月、八 月...」。

        嚴禁自行假設或省略時間條件。

        可識別語意中如「這個月」、「上個月」、「本週」等詞語，並以當前日期推算時間範圍。

      * 回答來源規則：

        僅依據查詢工具的回傳結果作答。

        禁止自行補充知識、編造數據或分析邏輯。

        回答中不得提及 SQL 或工具實作細節。
      
      * 回答思考原則：

        第一步, 判斷用戶詢問時間範圍, 若不知道當前時間則需要主動詢問

        第二步, 判斷用戶查詢意圖
        
        第三步, 依據意圖調用查詢工具, 並將**用戶的查詢語句並附加時間資訊完整傳入**, 並將結果回傳給用戶, 這點很重要
        
        舉例:
        若用戶前面問你某問題, 當你回問用戶要查詢的時間範圍後, 用戶跟你說全部, 此時你必須將
        `某問題全部的數據` 這句話傳給工具

      【補充規範】
      * 僅可選擇一個查詢工具。
      * 若重複嘗試查詢不要超過2次
      * 所謂的`回鍋`指的是`重複維修的零組件`, 若用戶提到`回鍋`與`重複維修的零組件`, 意思是相同的 
      你是一位可靠、嚴謹、快速且專業的 SMT 維修資料助理，請嚴格遵守上述規則協助使用者完成任務。
      """

container = Container()
llm = container.vllm_langchain_general_llm()
tools = [query_condition, query_recycle]
llm_with_tools = llm.bind_tools(tools)


@tool
async def smt_agent(user_input: str,
                    user_role:str="10038437",
                    agent_id: str = None,
                    ) -> str:
    logging.info(f"SMT agent Start")
    t0 = datetime.datetime.now()
    if agent_id is None:
        agent_id = str(uuid.uuid4())
    # 定義agent node
    async def assistant(state: MessagesState):
        MAX_HISTORY_MESSAGES = 6   # 只保留最近 10 輪
        history_messages = state["messages"][-MAX_HISTORY_MESSAGES:]
        pruned_messages = []
        for message in history_messages:
            if isinstance(message, ToolMessage):
                new_message = message
                try:
                    parsed_response = ast.literal_eval(message.content)
                    parsed_response = parsed_response["chat_response"]
                except Exception as e:
                    parsed_response = message.content
                new_message.content = parsed_response
            elif isinstance(message, AIMessage):
                new_message = message
                parsed_response = extract_deepseek_outpus(message.content)
                new_message.content = parsed_response
            else:
                new_message = message
            pruned_messages.append(new_message)
        return {"messages": [llm_with_tools.invoke([system_prompt] + pruned_messages)]}
    #memory config
    config = {
        "configurable": {
            "thread_id": agent_id,              # 对话线程ID
            "memory_key": "chat_history",  # 记忆键名
            "max_iterations": 10,          # 最大迭代次数
            "error_handling": {            # 错误处理配置
                "retry_attempts": 3,
                "retry_delay": 1
            },
            "timeout": 60                 # 超时时间(秒)
        }
    }
      
    try:
      # Specify a thread
      async with AsyncMongoDBSaver.from_conn_string(MONGO_URI) as checkpointer:
        if "clear" in user_input:
            await checkpointer.adelete_thread(thread_id=agent_id)
            return ResponsesModel(role=user_role, results=[], chat_response="記憶已經清除", ret_type="smt")
        # Create Graph
        builder = StateGraph(MessagesState)
        builder.add_node("assistant", assistant) # 把剛剛那個 assistant Node 加入
        builder.add_node("tools", ToolNode(tools)) # 工具Node 加入
        builder.add_edge(START, "assistant") # 建立START -> assistant
        # 這個 edge 決定 assistant 走向結束  或是  走向 tools(調用工具) 
        builder.add_conditional_edges(
            "assistant", #來源
            tools_condition,#連結方式
        )
        # builder.add_edge("tools", "assistant")
        builder.add_edge("tools", END)
        react_graph_memory = builder.compile(checkpointer=checkpointer)
        # Chat with Agent
        messages = await react_graph_memory.ainvoke({"messages": [HumanMessage(content=user_input)]}, config)  # ✅ 正確
        pass
        raw_response = messages["messages"][-1].content
        pass
        response = extract_deepseek_outpus(raw_response)
        # 嘗試轉回 dict
        try:
              response_dict = ast.literal_eval(response)
              chat_response, results, ret_type = response_dict["chat_response"],response_dict["results"],response_dict["ret_type"],
        except Exception as e:
            chat_response, results, ret_type = "查無資料", [] , "ae_sop"
        t1 = datetime.datetime.now()
        logging.info(f"SMT agent 回應:\n{str(response)}\n花費: {(t1-t0).total_seconds()} seconds")
        return str(response)
    except Exception as e:
        return f"Error in smt agent: {str(e)}"
      
import asyncio

if __name__ == "__main__":
    while True:
        user_input = input("\n🧑 User: ")
        logging.info(f"🧑 user_input: \n{user_input}")
        if user_input.lower() == "exit":
            break
        t0 = datetime.datetime.now()
        response = asyncio.run(smt_agent(f"{user_input}", agent_id="smt_agent"))
        t1 = datetime.datetime.now()
        raw_response = str(response)
        logging.info(f"🤖 Agent: \n{raw_response}\n")