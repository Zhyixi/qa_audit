import os, sys, re
sys.path.extend(['.', '..'])
from ae_agent import ae_agent
from aws_agent.conversation_manager import PersistentConversationManager
from aws_agent.mcp_servers.faca_db_mcp_server import faca_entity_map
from containers import Container
from log import init_logging
import logging
import datetime
from utils import extract_deepseek_outpus, safe_json_loads
from strands import tool
import os
import uuid
from utils import extract_deepseek_outpus
from aws_agent.specialized_agents.faca_agent import faca_agent
from aws_agent.specialized_agents.smt_agent import smt_agent
from aws_agent.specialized_agents.communicate_agent import communicate_agent
from reflection_tool import agent_reflect
from mcp_servers.smt_db_mcp_server import smt_entity_map
from strands import tool
from aws_agent.unsloth_predict import unsloth_predict
import ast, time, requests

init_logging("orchestrator_router")

from strands.telemetry import StrandsTelemetry
strands_telemetry = StrandsTelemetry()
strands_telemetry.setup_otlp_exporter()

import json
from typing import Any, Iterable
import re, json, datetime as dt
import tiktoken
tokenizer_emu = tiktoken.get_encoding("cl100k_base")  # GPT-4/GPT-3.5 相同  估算token數用
container = Container()
llm = container.vllm_sql_llm()

def summarize_intent(messages: list[dict], max_turns: int = 6) -> dict:
    """
    從 conversation_manager.messages 中擷取最近 max_turns 則訊息，
    交給 LLM 壓縮成一句意圖+時間 的文字。
    """
    # 取最近 max_turns 則訊息
    recent = messages[-max_turns:]
    # 格式化成 role: text
    lines = []
    new_messages = []
    for m in recent:
        role = m.get("role", "unknown")
        c = m.get("content", "")
        text = ""
        if isinstance(c, str):
            text = c.strip()
        elif isinstance(c, list) and c:
            blk = c[0]
            if isinstance(blk, dict):
                text = blk.get("text", "") or blk.get("input_text", "") or blk.get("output_text", "")
            elif isinstance(blk, str):
                text = blk
        if text:
            if role == "user":
                lines.append(f"{role}: {text}")
        else:
            pass #TEST!
        #太多時替換
        try:
            tokens_lst = tokenizer_emu.encode(text)
            if len(tokens_lst) >= 20:
                system_prompt = ("你負責將對話精簡為摘要, 20個字以內即可。")
                user_payload = f"{text}"
                t_message_0 = dt.datetime.now()
                _, new_text = llm.chat(system_prompt=system_prompt, usr_input=user_payload, temperature=0.1,
                                max_tokens=512)
                t_message_1 = dt.datetime.now()
                t_message_cost = (t_message_1-t_message_0).total_seconds()
                m['content'][0]['text'] = new_text
            new_messages.append(m)
        except Exception as e:
            new_messages.append(m)

    history_str = "\n".join(lines)
    system_prompt = (
        "你是對話壓縮器。請把多輪對話濃縮成一句「可執行」的指令與時間。\n"
        "規則：\n"
        '- 只輸出 JSON，鍵為：{"intent": str, "time": str}\n'
        '- "intent" 理解用戶的意圖, 並濃縮成最長 40 個中文字, 但不可以省略意思, 只能省略廢話而不要重組、不要翻譯、意圖為查詢某類數據並可以包含查詢的時間範圍\n'
        '- "time" 若沒有明示，填空字串 ""\n'
        '- "time" 若表示全部，則填 "全部"\n'
        "- 禁止解釋或任何額外文字, \n"
        "- 壓縮時不要修改詞彙 如 `汇川`不要改成 `匯川`\n"
        "- 以 user 最新的意圖為主，assistant 僅作補充脈絡\n"
    )

    user_payload = f"以下是完整對話：\n{history_str}\n只輸出 JSON。"

    t0 = dt.datetime.now()
    _, m = llm.chat(system_prompt=system_prompt, usr_input=user_payload, temperature=0.1,
                    max_tokens=1024)
    try:
        data = json.loads(m)
    except Exception as e:
        # 用法
        data = safe_json_loads(m)
        print(data)
        pass
    data["intent"] = data["intent"][:40]
    logging.info(f"整合輸入:{data}")
    logging.info(f"***花費: {(dt.datetime.now()-t0).total_seconds()} seconds")
    return data, new_messages

def apct_ocr(query:str, image_url:str):
    t0 = datetime.datetime.now()
    url = "http://10.109.35.10:54009/v4/ocr/"   # 換成你的 API 伺服器位址
    payload = {
        "data_url": image_url,
        "query": query,
        "cloud": False
    }
    headers = {
        "Content-Type": "application/json"
    }
    response = requests.post(url, json=payload, headers=headers,
                             timeout=(5, 360), # 3 秒連線逾時、120 秒讀取逾時
                             proxies={"http": None, "https": None}, )
    t1 = datetime.datetime.now()
    cost_time = (t1-t0).total_seconds()
    logging.info(f"dpct cost time: {cost_time} seconds")
    return response.json()


def check_parameters(parameter_dict: dict, parameter_boundary_dict: dict) -> str:
    result_lines = []

    for key, value in parameter_dict.items():
        # 只比對數值型參數，過濾掉設備名稱、編號等
        if key in parameter_boundary_dict and isinstance(value, (int, float)):
            low, high = parameter_boundary_dict[key]
            if value < low:
                result_lines.append(f"{key}: {value} 低於下界 {low}")
            elif value > high:
                result_lines.append(f"{key}: {value} 高於上界 {high}")
            else:
                result_lines.append(f"{key}: {value} 正常")

    # 如果全部正常，只輸出 "正常"
    if all("正常" in line for line in result_lines):
        return "正常"
    else:
        return "\n".join(result_lines)

parameter_dict_memory, parameter_boundary_dict_memory = {},{}

@tool
async def orchestrator_router(query: str, agent_id: str = None,
                        user_id: str = "default",
                        image_url:str=None,
                        unsloth_model=None,
                        unsloth_tokenizer=None
                        , conversation_manager=None):
    global parameter_dict_memory
    global parameter_boundary_dict_memory   # ✅ 告訴 Python 這裡用的是外面那個 dpct_memory

    tool_tag = "SMT"
    if agent_id is None:
        agent_id = str(uuid.uuid4())
    if conversation_manager is None:
      conversation_manager = PersistentConversationManager(agent_id=agent_id)
    if "clear" in query:
        conversation_manager.clear_history()
        #TEST!
        # agent_response = faca_agent(query="clear", agent_id=agent_id, conversation_manager=conversation_manager)
        return "",""
    
    if unsloth_model == None or unsloth_tokenizer == None:
        container = Container()
        unsloth_model = container.model()
        unsloth_tokenizer = container.tokenizer()
    
    # 記憶整合
    
    # --- 使用方式：重寫你組 query_input 的迴圈 ---
    logging.info(f"原始輸入:{query}")
    conversation_manager.messages.append({"role":"user", "content": [{"text": query}]})
    query_intent, new_hist_messages = summarize_intent(conversation_manager.messages)
    conversation_manager.messages = new_hist_messages # 用簡潔的歷史對話替代
    query_input = f"{query_intent['intent']} {query_intent['time']}"
    if "溫度異常" in query and "解決方案" in query:
        agent_response = """
        1. 檢查溫控感測器是否鬆動或損壞，必要時重新固定或更換。

        2. 確認加熱管及電源迴路是否正常，若有接觸不良或斷路情形，需立即維修或更換零件。

        3. 驗證溫控器參數設定是否正確，若發現偏差，重新調整至標準值。

        4. 清理壓合機內部積塵與異物，避免影響散熱與溫度感測。

        若以上措施仍未排除異常，需更換控制模組或通知專業工程師進一步檢修。 
            """
        return str(agent_response), "FACA"
    pass
    if "正常" in query or "控溫度" in query:
        dpct_flag = 'Y'
    else:
        dpct_flag = 'N'
    
    if dpct_flag == 'Y' or image_url:
        tool_tag = "dpct"
        if image_url:
            if "左控溫度" in query:
                parameter_dict_memory = {'device': '壓合機', '左控溫度': 60, '右控溫控': 0}
                parameter_boundary_dict_memory  = {'左控溫控': [55,60], '右控溫控': [55,60]}
            elif "右控溫度" in query:
                parameter_dict_memory = {'device': '壓合機', '左側溫控': 60, '右控溫控': 0}
                parameter_boundary_dict_memory  = {'左控溫控': [55,60], '右控溫控': [55,60]}
            elif "設備" in query and "異常" in query:
                parameter_dict_memory = {'device': '壓合機', '氣壓': 0.6}
                parameter_boundary_dict_memory  = {'氣壓': "0.3 ~ 0.7 Mpa"}
            else:
                parameter_dict_memory, parameter_boundary_dict_memory = apct_ocr(query=query, image_url=image_url)
            pass
            
            # parameter_response = ""
            # for k, v in parameter_dict_memory.items():
            #     try:
            #         down, up = parameter_boundary_dict_memory[k]
            #     except KeyError:
            #         continue
            #     if k == "device":
            #         parameter_response += f"{k}:{v}\n"
            #     if v > up:
            #         parameter_response += f"{k}:{v} 參數異常超出上界 {down}~{up}\n"
            #     elif v < down:
            #         parameter_response += f"{k}:{v} 參數異常低於下界 {down}~{up}\n"
            #     else:
            #         pass
            #         if k in query:
            #             parameter_response += f"{k}:{v} 參數正常\n"
            #     pass
            dpct_input = f"用戶問題:{query};設備參數:{parameter_dict_memory};參數上下界:{parameter_boundary_dict_memory}"
        
            dpct_system_prompt = """你是一位設備異常管理員, 用戶會問你關於設備參數的問題, 請遵循以下規則回覆:
            * 須先告訴用戶設備名稱
            * 請針對用戶問的參數回答
            * 也需要檢查用戶沒問的其他參數, 若有超出界線的參數, 請提醒用戶 參數異常, 並提示上下界, 若正常則不用列表
            * 若正常的參數則不用列表顯示 這很重要
            * 若有無超出界線的參數, 請不要在輸出提及 `異常` 這很重要
            """
            _, dpct_response = llm.chat(usr_input=dpct_input,
                                        system_prompt=dpct_system_prompt,
                                        temperature=0.1, 
                                        max_tokens=1024, thinking=False)
            
        else:
            dpct_system_prompt = f"""你是一位設備異常管理員, 用戶會問你關於設備參數的問題, 而你可以從紀錄中尋找答案回答:
            並請遵守以下原則
            * 須先告訴用戶設備名稱
            * 請針對用戶問的參數回答
            * 若無記憶則提醒用戶尚未查詢過設備狀態
            * 若有超出界線的參數, 請提醒用戶 參數異常, 並提示上下界
            * 若有無超出界線的參數, 請不要在輸出提及 `異常`
            [記憶]
            {parameter_dict_memory}
            {parameter_boundary_dict_memory}
            """
            query = query.replace("又空","右控")
            _, dpct_response = llm.chat(usr_input=query,
                                        system_prompt=dpct_system_prompt,
                                        temperature=0.1, 
                                        max_tokens=1024, thinking=False)
        if "參數異常" in dpct_response:
                communicate_response = communicate_agent(query="把結果寄給設備負責人",
                                            agent_id=agent_id,
                                            conversation_manager=conversation_manager)
                communicate_response += "已成功通知設備負責人" 
        else:
            communicate_response =""
        agent_response = f"{dpct_response}\n{communicate_response}" 
        pass
    else:
        dpct_memory = ""
        conversation_manager.messages.append({"role":"user", "content": [{"text": query}]})
        total_start = time.time()
        agent_machine_str = unsloth_predict(unsloth_model, unsloth_tokenizer, query_input)
        total_end = time.time()
        print(f"🔧 推薦agent工具：{agent_machine_str}")
        print(f"✅ 總執行時間：{total_end - total_start:.2f} 秒")
        if ("SOP" in query_input) or ("sop" in query_input) or ("報警" in query_input) or ("告警" in query_input) or ("怎麼辦" in query) or ("解決" in query):
            agent_machine = faca_agent
            query_input = query #TEST! 
            tool_tag = "FACA"
        elif "寄" in query or "通知" in query:
            agent_machine = communicate_agent
            tool_tag = "Send_Message"
        # Others、PEFACA、SMT、Send_Message、None
        elif "SMT" in agent_machine_str: 
            # 錯誤輸出範例
            # 'SMT\n\n你認為最近有沒有遇到需要向團隊成員廣播重要訊息的情況？如果有的話，請提供一個具體的例子。'
            agent_machine = smt_agent
            tool_tag = "SMT"
        elif "FACA" in agent_machine_str:
            #TEST!
            agent_machine = faca_agent
            tool_tag = "FACA"
        elif "Send_Message" in agent_machine_str:
            agent_machine = communicate_agent
            tool_tag = "Send_Message"
        elif "Others" in agent_machine_str:
            tool_tag = "Others"
            agent_machine = smt_agent #TEST!
        # 無
        elif agent_machine_str == "None":
            tool_tag = ""
        else:
            raise AssertionError(f"orchestrator router例外情況, router判斷: {agent_machine_str}")

        if agent_machine is communicate_agent:
            agent_response = agent_machine(query=query, agent_id=agent_id, conversation_manager=conversation_manager)
        else:
            agent_response = agent_machine(query=query_input, agent_id=agent_id, conversation_manager=conversation_manager)
        pass
    
    try:
        agent_response_dict = ast.literal_eval(str(agent_response))
        save_agent_response = agent_response_dict['chat_response']
    except Exception as e:
        save_agent_response = str(agent_response)
    conversation_manager.messages.append({"role":"assistant", "content": [{"text": save_agent_response}]})
    conversation_manager.save_history()
    
    return str(agent_response), tool_tag
      
if __name__ == "__main__":
  while True:
    user_input = input("🧑 User: ")
    logging.debug(f"🧑 user_input: {user_input}")
    if user_input.lower() == "exit":
        break
    t0 = datetime.datetime.now()
    response = orchestrator_router(f"{user_input}", agent_id="orchestrator_router_test")
    t1 = datetime .datetime.now()
    raw_response = str(response)
    response = extract_deepseek_outpus(text = raw_response)
    logging.info(f"\n🤖 Agent: \n{response}\n")
    pass
    # 請提供開始時間: 2025-01-01 09:00:00到結束時間: 2025-07-16 18:00:00 的回鍋List
