import os
import sys
import operator
import asyncio
import pandas as pd
import tqdm  # [新增] 用於顯示進度條
from typing import List, Annotated, TypedDict, Optional, Any
# LangChain / LangGraph imports
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.constants import Send
from itertools import combinations
# 載入自定義模組
sys.path.extend([".", ".."])
from containers import Container

# --- 全域設定 ---
CONCURRENCY_LIMIT = 20
semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)

# 初始化 Container 與 LLM
container = Container()
ollama_gpt_oss_llm = container.ollama_gpt_oss_llm()

# ==========================================
# 1. 定義資料結構 (Schema)
# ==========================================

class IssueExtraction(BaseModel):
    object_name: str = Field(description="發生問題的具體實體物件")
    location: str = Field(description="發生問題的位置")
    failure_mode: str = Field(description="問題的具體現象")
    root_cause: Optional[str] = Field(description="根本原因")

# --- 定義單一任務的狀態 (Subgraph State) ---
class TaskState(TypedDict):
    # Inputs
    
    original_index: int
    Plant_1:str
    VDate_1:str
    Site_1:str
    LineType_1:str
    Model_1:str
    QPAType_1:str
    Improve_Action_1:str
    CreateTime_1:str
    Source_File_1:str
    Sheet_Name_1:str
    finding_1: str
    Plant_2:str
    VDate_2:str
    Site_2:str
    LineType_2:str
    Model_2:str
    QPAType_2:str
    Improve_Action_2:str
    CreateTime_2:str
    Source_File_2:str
    Sheet_Name_2:str
    finding_2: str
    original_index:str
    extracted_data_1: Optional[dict]
    extracted_data_2: Optional[dict]
    final_result_record: Optional[dict]

# --- 定義主流程的狀態 (Main Graph State) ---
class OverallState(TypedDict):
    tasks: List[TaskState]
    results: Annotated[List[dict], operator.add]

# ==========================================
# 2. 核心邏輯函式 (Core Logic)
# ==========================================
parser = JsonOutputParser(pydantic_object=IssueExtraction)

async def _run_extraction(text: str) -> dict:
    """底層提取邏輯"""
    system_prompt = """
    You are an expert in extracting technical entities from audit logs.
    Output JSON only. Extract object_name, location, failure_mode, root_cause.
    If exact info is missing, use 'Unknown'.
    """
    try:
        messages = [
            SystemMessage(content=system_prompt + "\n" + parser.get_format_instructions()),
            HumanMessage(content=f"Input Text: {text}")
        ]
        response = await ollama_gpt_oss_llm.ainvoke(messages)
        return parser.parse(response.content)
    except Exception as e:
        return {"error": str(e), "raw_text": text}

async def _run_judgment(data1: dict, data2: dict) -> tuple[str, str]:
    """底層比對邏輯"""
    if data1 == data2:
         return "Y", "Identical structured data extracted."

    system_prompt = """
    Compare two issue records based on their structured data.
    Determine if they refer to the SAME root problem (Duplicate).
    Return JSON: {"reasoning": "...", "is_duplicate": "Y/N"}
    """
    user_prompt = f"Record A: {data1}\nRecord B: {data2}"
    
    try:
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        response = await ollama_gpt_oss_llm.ainvoke(messages)
        content = response.content
        result = "Y" if '"is_duplicate": "Y"' in content or "'is_duplicate': 'Y'" in content else "N"
        return result, content
    except Exception as e:
        return "N", f"Error in judgment: {e}"

# ==========================================
# 3. Node 定義 (Nodes)
# ==========================================

async def node_parallel_extraction(state: TaskState):
    """平行提取 Node"""
    if state["finding_1"] == state["finding_2"]:
        return {
            "extracted_data_1": {"skipped": True},
            "extracted_data_2": {"skipped": True}
        }

    async def extract_with_semaphore(text):
        async with semaphore:
            return await _run_extraction(text)

    d1, d2 = await asyncio.gather(
        extract_with_semaphore(state["finding_1"]),
        extract_with_semaphore(state["finding_2"])
    )

    return {"extracted_data_1": d1, "extracted_data_2": d2}

async def node_judge(state: TaskState):
    """比對 Node"""
    async with semaphore:
        f1 = state["finding_1"]
        f2 = state["finding_2"]
        idx = state["original_index"]
        
        # 準備基礎回傳資料
        base_record = state

        if f1 == f2:
            base_record.update({
                "llm_result": "Y", 
                "reasoning": "Exact string match"
            })
            return {"final_result_record": base_record}

        d1 = state.get("extracted_data_1", {})
        d2 = state.get("extracted_data_2", {})
        
        res_flag, reason = await _run_judgment(d1, d2)
        
        base_record.update({
            "extracted_a": str(d1),
            "extracted_b": str(d2),
            "llm_result": res_flag,
            "reasoning": reason
        })
        
        return {"final_result_record": base_record}

# ==========================================
# 4. Graph 建構 (Subgraph & Main Graph)
# ==========================================

def save_graph_image(app, filename):
    """輔助函式：安全地儲存流程圖"""
    try:
        # [修正 3] 確保目錄存在，避免 FileNotFoundError
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        img = app.get_graph().draw_mermaid_png()
        with open(filename, "wb") as f:
            f.write(img)
        print(f"Graph image saved: {filename}")
    except Exception as e:
        print(f"Warning: Could not save graph image {filename}. Reason: {e}")

def build_task_subgraph():
    workflow = StateGraph(TaskState)
    workflow.add_node("parallel_extract", node_parallel_extraction)
    workflow.add_node("judge", node_judge)
    workflow.add_edge(START, "parallel_extract")
    workflow.add_edge("parallel_extract", "judge")
    workflow.add_edge("judge", END)
    
    app = workflow.compile()
    
    # [修正 4] 將畫圖邏輯包裝起來，避免全域執行時崩潰
    save_graph_image(app, "pcr_system/pcr_sub_graph.png")
    return app

# 編譯子圖 (全域執行，但已加入安全保護)
task_app = build_task_subgraph()

async def run_subgraph_wrapper(state: TaskState):
    result_state = await task_app.ainvoke(state)
    if result_state.get("final_result_record"):
        return {"results": [result_state["final_result_record"]]}
    return {"results": []}

def distribute_tasks(state: OverallState):
    return [Send("process_task_node", task) for task in state["tasks"]]

def build_main_graph():
    workflow = StateGraph(OverallState)
    workflow.add_node("process_task_node", run_subgraph_wrapper)
    workflow.add_conditional_edges(START, distribute_tasks, ["process_task_node"])
    workflow.add_edge("process_task_node", END)
    
    app = workflow.compile()
    save_graph_image(app, "pcr_system/pcr_nested_graph.png")
    return app

# ==========================================
# 5. 主程式
# ==========================================

async def main():
    raw_file_path = "pcr_system/pcr_file/Consolidated_Findings_Report.xlsx"
    if not os.path.exists(raw_file_path):
        print(f"Error: File not found {raw_file_path}")
        return
    large_combined_df = pd.read_excel(raw_file_path)
    # 顯示廠區資訊
    plants = large_combined_df['Plant'].unique().tolist()
    for p in plants:
        a = large_combined_df[large_combined_df['Plant'].isin([p])]
        print(f"廠區:{p}, 資料量: {len(a)}")
    
    target_plants = list(combinations(plants, 2))
    # 設定目標廠區
    print(f"Comparing: {target_plants}")
    pass
    for plant1, plant2 in target_plants:
        if (plant1, plant2) == ("CCD","CTY"):
            continue
        if (plant1, plant2) == ("CKS","CCD"):
            continue
        # 篩選資料
        df1 = large_combined_df[large_combined_df["Plant"] == plant1].copy()
        df2 = large_combined_df[large_combined_df["Plant"] == plant2].copy()
        # 資料清洗
        for df in [df1, df2]:
            df["finding"] = df["finding"].fillna('').astype(str)
            # 移除空白行
            drop_indices = df[df["finding"].str.strip() == ""].index
            df.drop(drop_indices, inplace=True)
            df.reset_index(drop=True, inplace=True)
        print(f"Data counts -> {plant1}: {len(df1)}, {plant2}: {len(df2)}")
        if df1.empty or df2.empty:
            print()
            raise AssertionError(f"Data is empty, stopping. {plant1}: {len(df1)}, {plant2}: {len(df2)}")
        # 準備比對任務
        tasks_data = []
        print("Preparing tasks...")
        task_id_counter = 0 
        for i, row_i in df1.iterrows():
            for j, row_j in df2.iterrows():
                row_i_dict = {f"{k}_1": v for k, v in row_i.to_dict().items()}
                row_j_dict = {f"{k}_2": v for k, v in row_j.to_dict().items()}
                merged_dict = {**row_i_dict, **row_j_dict}
                merged_dict.update({"original_index": task_id_counter})
                tasks_data.append(merged_dict)
                task_id_counter += 1
        print(f"Total pairs to analyze: {len(tasks_data)}")
        # 執行圖形
        app = build_main_graph()
        # [修改] 使用 tqdm 分批執行以顯示進度
        BATCH_SIZE = 5
        all_results = []
        print(f"Starting LangGraph execution (Batch Size: {BATCH_SIZE})...")
        # 計算總批次
        total_batches = (len(tasks_data) + BATCH_SIZE - 1) // BATCH_SIZE
        # 迴圈處理每一批
        for i in tqdm.tqdm(range(0, len(tasks_data), BATCH_SIZE), total=total_batches, desc="Processing Batches"):
            batch_tasks = tasks_data[i : i + BATCH_SIZE]
            initial_state = {"tasks": batch_tasks, "results": []}
            try:
                final_state = await app.ainvoke(initial_state)
                if "results" in final_state:
                    all_results.extend(final_state["results"])
            except Exception as e:
                print(f"Error in batch starting at index {i}: {e}")

        # 輸出結果
        result_df = pd.DataFrame(all_results)
        
        if not result_df.empty:
            # 排序並移除暫存 index
            result_df = result_df.sort_values(by="original_index").drop(columns=["original_index"])
            print("Sample Results:")
            print(result_df.head())
            
            output_path = f"pcr_system/pcr_result/文本相似度比對_{plant1}_{plant2}.xlsx"
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            result_df.to_excel(output_path, index=False)
            print(f"Done! Saved to {output_path}")
        else:
            print("No results generated.")

if __name__ == "__main__":
    asyncio.run(main())