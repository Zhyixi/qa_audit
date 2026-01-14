from langchain_openai import ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
import pandas as pd
import numpy as np
import json
from sentence_transformers import SentenceTransformer, CrossEncoder
import os
import tqdm
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langgraph.graph import StateGraph, END
from typing import Dict, List, Annotated, TypedDict, Optional, Any, Tuple
from pydantic import BaseModel, Field
from langchain_core.output_parsers import JsonOutputParser
import sys
sys.path.extend([".", ".."])
from containers import Container
container = Container()
ollama_gpt_oss_llm = container.ollama_gpt_oss_llm()


def create_graph():
    
    # --- 1. 定義基礎實體結構 (包含原始值與改寫值) ---
    class Entity(BaseModel):
        original: str = Field(description="從文本中提取的原始文字 (Exact text)")
        rewritten: str = Field(description="標準化後的實體名稱 (Normalized entity). 例如: 'STRU station LUX' -> 'STRU station'")
    # --- 2. 定義完整的輸出結構 ---
    class AuditKeywords(BaseModel):
        """
        Component: 發生問題的具體實體物件 (例如: Battery, Hinge)
        Location: 發生問題的位置 (例如: Assembly Line, STRU station)
        Failure: 問題的具體現象 (例如: Scratch, Gap)
        RootCause: 根本原因
        """
        component: Entity = Field(description="The component/object having the issue.")
        location: Entity = Field(description="The location where the issue occurred.")
        failure_mode: Entity = Field(description="The description of the failure.")
        root_cause: Entity = Field(description="The root cause of the issue.")
    
    parser = JsonOutputParser(pydantic_object=AuditKeywords)
    
    class GraphState(TypedDict):
        text: str
        keywords: Dict # 這裡會存放解析後的 JSON 字典

    def extract_keywords_node(state: GraphState):
        text_content = state["text"]
            
        # --- 3. 更新 System Prompt 強調標準化邏輯 ---
        system_prompt = """
        You are an expert in extracting and normalizing technical entities from Notebook Manufacturing Audit logs.
        
        Your Task:
        1. Extract the following entities: Component, Location, Failure Mode, Root Cause.
        2. For each entity, provide two fields:
           - 'original': The exact text found in the source.
           - 'rewritten': A standardized/normalized version of the text.
        
        Normalization Rules:
        - **Generalize locations**: Merge similar stations. Example: "STRU station LUX", "STRU station #1" -> "STRU station".
        - **Standardize components**: Use common naming. Example: "batt" -> "Battery".
        - **Handling Unknowns**: If information is missing, set both fields to 'Unknown'.
        
        Output must be valid JSON matching the provided schema.
        """
        
        messages = [
            SystemMessage(content=system_prompt + "\n" + parser.get_format_instructions()),
            HumanMessage(content=f"Audit Log Text: {text_content}")
        ]
        
        # 呼叫 LLM
        response = ollama_gpt_oss_llm.invoke(messages)
        
        try:
            parsed_result = parser.parse(response.content)
        except Exception as e:
            # 簡單的錯誤處理，若解析失敗回傳空結構
            print(f"Parsing Error: {e}")
            parsed_result = {}
            
        return {"keywords": parsed_result}
        
    workflow = StateGraph(GraphState)
    workflow.add_node("extract", extract_keywords_node)
    workflow.set_entry_point("extract")
    workflow.add_edge("extract", END)
    app = workflow.compile()
    return app


if __name__ == "__main__":
    # 設定讀取目錄
    input_path = "pcr_system/pcr_file/Consolidated_Findings_Report.xlsx"
    output_path = "pcr_system/pcr_result/keyword_extraction_results.xlsx"
    
    large_combined_df = pd.read_excel(input_path)
    # 初始化 Graph
    app = create_graph()
    # --- Process DataFrame ---
    N = len(large_combined_df)
    progress_bar = tqdm.tqdm(total=N, desc="Processing rows")
    
    # 預先定義我們要存入的欄位，避免 DataFrame Fragment 問題
    fields_to_extract = ['component', 'location', 'failure_mode', 'root_cause']
    
    for idx, row in large_combined_df.iterrows():
        input_content = row.get("finding", "")
        if not isinstance(input_content, str):
            progress_bar.update(1)
            continue
        result = app.invoke({"text": input_content})
        pass
        keywords = result.get('keywords', {})
        # print(f"Row {idx} Extracted: {keywords}")
        
        if keywords:
            # --- 4. 展開巢狀字典存入 DataFrame ---
            # 將 {original, rewritten} 分別存成 _raw 與 _std 欄位
            for field_name in fields_to_extract:
                entity_data = keywords.get(field_name, {})
                if entity_data:
                    # 寫入原始抓取值
                    large_combined_df.loc[idx, f"{field_name}_raw"] = entity_data.get('original', 'Unknown')
                    # 寫入改寫後的標準值
                    large_combined_df.loc[idx, f"{field_name}_std"] = entity_data.get('rewritten', 'Unknown')
        
        progress_bar.update(1)

    # 確保目錄存在
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    large_combined_df.to_excel(output_path, index=False)
    print(f"✅ Results saved to {output_path}")
    
    # 顯示前幾筆結果確認
    print("\n--- Preview Results ---")
    preview_cols = [c for c in large_combined_df.columns if '_std' in c or 'finding' in c]
    print(large_combined_df[preview_cols].head().to_string())