"""Services module."""
import datetime
import os, sys, re
# sys.path.extend(['.', '..']) # 視執行環境保留或移除
# from fast_api_service.api.qa_audit.schemas import CompareSchema # 模擬時先註解
# from repositories.repositories import ElasticsearchManagerRepository # 模擬時先註解
import pandas as pd
import logging
# from aws_agent.utils import make_arrow_compatible # 模擬時先註解

class QAService():
    def __init__(self, es_repo=None):
        super().__init__()
        self.es_repo = es_repo
    
    def filter_raw_data(self, df_raw, params):
        """
        篩選原始資料 (Consolidated_Findings_Report)
        """
        # 確保時間欄位格式正確
        df_raw['CreateTime'] = pd.to_datetime(df_raw['CreateTime'], errors='coerce')
        # 初始化兩個獨立的 mask
        mask_1 = pd.Series(True, index=df_raw.index)
        # 根據輸入參數更新遮罩
        for key, value in params.items():
            if value is None or value == "":
                continue
            col_name = key
            if col_name in df_raw.columns and key not in ["CreateTimeS", "CreateTimeE", "Plant"]:
                mask_1 &= (df_raw[col_name] == value)
        # 處理時間區間
        if params.get("CreateTimeS") and params.get("CreateTimeE"):
            start_dt = pd.to_datetime(params["CreateTimeS"])
            end_dt = pd.to_datetime(params["CreateTimeE"])
            mask_1 &= ((df_raw["CreateTime"] >= start_dt) & (df_raw["CreateTime"] <= end_dt))
        df_raw_filted = df_raw[mask_1].copy().reset_index(drop=True)
        # 廠區篩選
        df_raw_1 = df_raw_filted[df_raw_filted['Plant'] == params['Plant_1']].copy().reset_index(drop=True)
        df_raw_2 = df_raw_filted[df_raw_filted['Plant'] == params['Plant_2']].copy().reset_index(drop=True)
        return df_raw_1, df_raw_2
    
    
    def filter_compare_data(self, df_compare, params):
        """
        篩選比對結果
        這裡必須找【交集】：同時符合左邊條件 AND 右邊條件 AND 相似度為Y
        """
        # 1. 基礎篩選：只取 LLM 判定為相似 ('Y') 的資料
        # 注意：CSV 讀入時 llm_result 可能有空白，建議 strip()
        df_match = df_compare[df_compare['llm_result'].astype(str).str.strip() == 'Y'].copy()
        
        # 確保時間欄位格式正確
        df_match['CreateTime_1'] = pd.to_datetime(df_match['CreateTime_1'], errors='coerce')
        df_match['CreateTime_2'] = pd.to_datetime(df_match['CreateTime_2'], errors='coerce')

        # 2. 初始化單一 Mask (找交集)
        mask = pd.Series(True, index=df_match.index)

        # 3. 迭代參數進行篩選
        for key, value in params.items():
            if value is None or value == "":
                continue
            
            # 跳過時間參數 (後面單獨處理)
            if "CreateTime" in key:
                continue

            # 只要欄位存在於 DataFrame 中，就加入篩選條件 (例如 Plant_1, Model_2...)
            for att in ['_1','_2']:
                if key in ["Plant_1", "Plant_2"]:
                    kk = key
                else:
                    kk = ''
                    kk += key+att
                if kk in df_match.columns:
                    mask &= (df_match[kk] == value)

        # 4. 處理時間區間
        if params.get("CreateTimeS") and params.get("CreateTimeE"):
            start_dt = pd.to_datetime(params["CreateTimeS"])
            end_dt = pd.to_datetime(params["CreateTimeE"])
            mask &= ((df_match["CreateTime_1"] >= start_dt) & (df_match["CreateTime_1"] <= end_dt))

        if params.get("CreateTimeS") and params.get("CreateTimeE"):
            start_dt = pd.to_datetime(params["CreateTimeS"])
            end_dt = pd.to_datetime(params["CreateTimeE"])
            mask &= ((df_match["CreateTime_2"] >= start_dt) & (df_match["CreateTime_2"] <= end_dt))

        # 5. 回傳結果
        df_result = df_match[mask].copy().reset_index(drop=True)
        return df_result
    
    def compare(self, params):
        df_raw = pd.read_excel("pcr_system/pcr_file/Consolidated_Findings_Report.xlsx")
        df_llm1 = pd.read_excel(f"pcr_system/pcr_result/文本相似度比對_CCD_CTY.xlsx")
        df_llm2 = pd.read_excel(f"pcr_system/pcr_result/文本相似度比對_CKS_CCD.xlsx")
        df_llm = pd.concat([df_llm1, df_llm2], ignore_index=True)

        df_matches = self.filter_compare_data(df_llm, params)
        df_a_raw, df_b_raw = self.filter_raw_data(df_raw, params)

        count_a_total = len(df_a_raw)
        count_b_total = len(df_b_raw)
        overlap_count = len(df_matches)
        
        print(f"group 1 條件篩選後筆數: {count_a_total}")
        print(f"group 2 條件篩選後筆數: {count_b_total}")
        print(f"重疊 (相似且符合雙邊條件) 議題數: {overlap_count}")
        
        return {
            'group_1': count_a_total,
            'group_2': count_b_total, 
            'overlap': overlap_count, 
            'overlap_content': df_matches.to_dict(orient='records')
        }
# --- 測試執行 ---
if __name__ == "__main__":
    service = QAService()
    # 這是您原本的參數，我會在下方分析為什麼查不到
    params = {
        'role': '10038437', 
        'Plant_1': 'CCD', 
        'LineType_1': 'CELLA', 
        'Model_1': 'FDI45', 
        'QPAType_1': 'AP QPA', 
        'CreateTimeS_1': '2020-01-01 00:00:00', 
        'CreateTimeE_1': '2021-01-01 00:00:00', 
        'Plant_2': 'CTY', 
        'LineType_2': 'T3FA31ASSYH', 
        'Model_2': 'EDB51', 
        'QPAType_2': 'PCR', 
        'CreateTimeS_2': '2020-01-01 00:00:00', 
        'CreateTimeE_2': '2021-01-01 00:00:00'
    }
    params = {
        'Plant_1': 'CCD', 
        'Plant_2': 'CTY', 
    }
    params = {
        'Plant_1': 'CKS', 
        'Plant_2': 'CCD', 
    }
    # 執行測試
    result = service.compare(params)