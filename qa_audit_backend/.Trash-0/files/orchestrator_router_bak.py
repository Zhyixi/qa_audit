import os, sys, re
sys.path.extend(['.', '..'])
from aws_agent.mcp_servers.faca_db_mcp_server import faca_entity_map
from containers import Container
from log import init_logging
import logging
import datetime
from utils import extract_deepseek_outpus
from strands import tool
import os
import uuid
from utils import extract_deepseek_outpus
from aws_agent.specialized_agents.faca_agent import faca_agent
from aws_agent.specialized_agents.smt_agent import smt_agent
from reflection_tool import agent_reflect
from mcp_servers.smt_db_mcp_server import smt_entity_map
from strands import tool
import ast
init_logging("orchestrator_agent")


from strands.telemetry import StrandsTelemetry
strands_telemetry = StrandsTelemetry()
strands_telemetry.setup_otlp_exporter()

def make_smt_agent_with_id(agent_id):
    @tool
    def smt_agent_with_id(query: str) -> str:
        return 
    return smt_agent_with_id

def make_faca_agent_with_id(agent_id):
    @tool
    def faca_agent_with_id(query: str) -> str:
        return faca_agent(query=query, agent_id=agent_id)
    return faca_agent_with_id

def smt_judge(new_query):
    a = smt_entity_map(new_query)
    a = a.replace("關鍵字對應:\n","")
    d = ast.literal_eval(a)
    if not isinstance(d, dict):
        raise AssertionError("XXXXXXX")
    flag = False
    for k, v in d.items():
        if len(v) != 0:
            flag = True
            break
    return flag

def faca_judge(new_query):
    a = faca_entity_map(new_query)
    a = a.replace("關鍵字對應:\n","")
    d = ast.literal_eval(a)
    if not isinstance(d, dict):
        raise AssertionError("XXXXXXX")
    flag = False
    for k, v in d.items():
        if len(v) != 0:
            flag = True
            break
    return flag 

def decide_ketword(query, inference_llm):
    t0 = datetime.datetime.now()
    prompt = f"""你是一位語意理解助手，請協助我從每一句話中提取「部件 (Component)」與「症狀(Symptom)」兩個核心, 並遵守以下原則:
        * 保留有意義的字
        * '原因'和'解決方案'不是核心, 也不是有意義的字。
        * 僅輸出句子的核心意義,不要有其他解釋。
        * 請輸出簡體與繁體的詞 例如 '螺絲' 、 '螺丝'
        Ex1: cover to bezel gap out spec -> 輸出： cover bezel gap, out spec
        Ex2: 缝大 -> 輸出：缝大
        Ex3: 徐熊(624170/526728)的主管是誰? -> 輸出： 徐熊
        Ex4: typeC 不良原因 -> 輸出： typeC 不良
        Ex5: 荧屏问题 -> 輸出： 荧屏, 螢屏
        Ex6: JDB47 no power -> 輸出： JDB47, no power
        Ex7: 螺絲 -> 輸出： 螺丝, 螺絲
        Ex8: 螺絲 -> 輸出： 螺丝, 螺絲
        句子：{query}
        """
    new_query = inference_llm.complete(prompt).text.strip()
    t1 = datetime.datetime.now()
    print(f"判斷關鍵字:{(t1-t0).total_seconds()} sec")
    return new_query
@tool
def orchestrator_agent(query: str, agent_id: str = None,user_id: str = "default", inference_llm = None) -> str:
    if agent_id is None:
        agent_id = str(uuid.uuid4())
    try:
        new_query = decide_ketword(query, inference_llm)
        faca_flag = faca_judge(new_query)
        if faca_flag:
            agent_machine = faca_agent
            
        else:
            smt_flag = smt_judge(new_query)
            if smt_flag:
                agent_machine = smt_agent
                
        agent_response = agent_machine(query=query, agent_id=agent_id)
        if "清除紀錄" in query:
            return "✅ 對話紀錄已清除。"
        return str(agent_response)
    except Exception as e:
        return f"Error in orchestrator router: {str(e)}"
      
if __name__ == "__main__":
  container = Container()
  model_instance = container.openai_llm()
  while True:
    user_input = input("🧑 User: ")
    logging.debug(f"🧑 user_input: {user_input}")
    if user_input.lower() == "exit":
        break
    t0 = datetime.datetime.now()
    response = orchestrator_agent(f"{user_input}", agent_id="orchestrator_agent_test", inference_llm = model_instance)
    t1 = datetime .datetime.now()
    raw_response = str(response)
    response = extract_deepseek_outpus(text = raw_response)
    logging.info(f"\n🤖 Agent: \n{response}\n")
    pass
    # 請提供開始時間: 2025-01-01 09:00:00到結束時間: 2025-07-16 18:00:00 的回鍋List
