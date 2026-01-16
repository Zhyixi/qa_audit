"""Services module."""
import os, sys, re
sys.path.extend(['.', '..']) # 視執行環境保留或移除
# from fast_api_service.api.qa_audit.schemas import CompareSchema # 模擬時先註解
from repositories.repositories import ElasticsearchManagerRepository
import datetime
import pandas as pd
import logging
import numpy as np
from elasticsearch import Elasticsearch, helpers
from elasticsearch.helpers import async_scan
from itertools import combinations



class QAService():
    def __init__(self, es_repo:ElasticsearchManagerRepository=None):
        super().__init__()
        self.es_repo = es_repo
        
        
    async def _execute_query_to_df(self, index, query_body):
        """
        內部工具：執行 ES 查詢並將所有結果轉換為 DataFrame
        使用 async_scan 處理非同步的大量數據
        """
        # 1. 確保使用 async_scan
        results_gen = async_scan(
            client=self.es_repo.es,
            query=query_body,
            index=index,
            preserve_order=True 
        )

        # 2. 修正這裡：使用 [ ... async for ... ] 語法
        # 這是 Python 3.6+ 支援的非同步列表生成式
        data_list = [r['_source'] async for r in results_gen]

        if not data_list:
            return pd.DataFrame()

        return pd.DataFrame(data_list)

    # data source : ES
    async def get_raw_data_dfs(self, params, index_name="raw_data"):
        """
        替換原有的 filter_raw_data
        直接回傳兩個 DataFrames (Plant_1 和 Plant_2)
        """
        # --- 內部函數：建構 Raw Query ---
        def build_raw_body(target_plant):
            filters = []
            ignore = ["CreateTimeS", "CreateTimeE", "Plant_1", "Plant_2", "role"]
            
            # 1. 針對所有參數，強制使用精確比對
            for k, v in params.items():
                if v and k not in ignore:
                    # 【關鍵修改】
                    # 使用 .raw 避開 N-gram 分析
                    # 使用 term 代表「完全相等」
                    filters.append({"term": {f"{k}.raw": v}})
            
            # 2. 針對 Plant，同樣強制使用 .raw
            if target_plant:
                filters.append({"term": {"Plant.raw": target_plant}})
            
            # 3. 時間區間 (保持原本修正後的 ISO 格式寫法)
            if params.get("CreateTimeS") and params.get("CreateTimeE"):
                start_time = str(params["CreateTimeS"]).replace(" ", "T")
                end_time = str(params["CreateTimeE"]).replace(" ", "T")
                filters.append({
                    "range": {
                        "CreateTime": {
                            "gte": start_time,
                            "lte": end_time
                        }
                    }
                })
            
            return {"query": {"bool": {"filter": filters}}}
        # --------------------------------

        # 1. 取得 Plant_1 數據 
        query_1 = build_raw_body(params['Plant_1'])
        df_1 = await self._execute_query_to_df(index_name, query_1)
        
        # 2. 取得 Plant_2 數據
        query_2 = build_raw_body(params['Plant_2'])
        df_2 = await self._execute_query_to_df(index_name, query_2)

        # 3. 確保時間格式
        if not df_1.empty and 'CreateTime' in df_1.columns:
            df_1['CreateTime'] = pd.to_datetime(df_1['CreateTime'])
        if not df_2.empty and 'CreateTime' in df_2.columns:
            df_2['CreateTime'] = pd.to_datetime(df_2['CreateTime'])

        return df_1, df_2

    # data source : ES
    async def get_compare_data_df(self, params, index_name="similarity_result"):
    
        # 1. 通用過濾條件 (不涉及 1/2 對調的，例如 LLM 結果)
        common_filters = [{"term": {"llm_result.raw": "Y"}}]
        
        # 2. 準備兩組過濾器列表
        # normal_filters: 嚴格按照用戶輸入的 _1 查 _1, _2 查 _2
        # swapped_filters: 將用戶輸入的 _1 拿去查 _2, _2 拿去查 _1
        normal_filters = []
        swapped_filters = []

        # 3. 處理參數 (Plant, Unit, etc.)
        for k, v in params.items():
            if not v or "CreateTime" in k: 
                continue
            
            # 判斷這個參數是針對 _1 還是 _2
            if k.endswith("_1"):
                # 正向：Plant_1 = v
                normal_filters.append({"term": {f"{k}.raw": v}})
                # 反向：Plant_2 = v (把 key 的 _1 換成 _2)
                swapped_key = k.replace("_1", "_2")
                swapped_filters.append({"term": {f"{swapped_key}.raw": v}})
                
            elif k.endswith("_2"):
                # 正向：Plant_2 = v
                normal_filters.append({"term": {f"{k}.raw": v}})
                # 反向：Plant_1 = v (把 key 的 _2 換成 _1)
                swapped_key = k.replace("_2", "_1")
                swapped_filters.append({"term": {f"{swapped_key}.raw": v}})
            
            # 如果有些參數沒有 _1/_2 後綴 (例如 'Plant')，通常需要兩邊都加
            else:
                pass
                normal_filters.append({"term": {f"{k}_1.raw": v}})
                normal_filters.append({"term": {f"{k}_2.raw": v}})
                swapped_filters.append({"term": {f"{k}_1.raw": v}})
                swapped_filters.append({"term": {f"{k}_2.raw": v}})

        # 4. 處理時間區間 (同樣要鏡像處理)
        if params.get("CreateTimeS") and params.get("CreateTimeE"):
            start_time = str(params["CreateTimeS"]).replace(" ", "T")
            end_time = str(params["CreateTimeE"]).replace(" ", "T")
            tr = {"gte": start_time, "lte": end_time}
            
            # 正向：時間區間限制 CreateTime_1 與 CreateTime_2
            normal_filters.append({"range": {"CreateTime_1": tr}})
            normal_filters.append({"range": {"CreateTime_2": tr}})
            
            # 反向：其實若兩邊時間都要符合同一區間，反向邏輯是一樣的。
            # 但如果你的邏輯是「CreateTimeS_1」查「CreateTime_1」，那就需要交換。
            # 假設這裡是通用區間：
            swapped_filters.append({"range": {"CreateTime_1": tr}})
            swapped_filters.append({"range": {"CreateTime_2": tr}})

        # 5. 組裝 Query Body
        # 邏輯：(Common) AND ( Normal_Group OR Swapped_Group )
        query_body = {
            "query": {
                "bool": {
                    "filter": common_filters + [
                        {
                            "bool": {
                                "should": [
                                    # 這一組必須全部符合 (bool filter 內的 list 是 AND)
                                    {"bool": {"filter": normal_filters}},
                                    {"bool": {"filter": swapped_filters}}
                                ],
                                "minimum_should_match": 1
                            }
                        }
                    ]
                }
            }
        }
        # 6. 執行查詢
        df_result = await self._execute_query_to_df(index_name, query_body)

        # 7. 後續處理
        if not df_result.empty:
            for col in ['CreateTime_1', 'CreateTime_2']:
                if col in df_result.columns:
                    df_result[col] = pd.to_datetime(df_result[col])
            # 因為這是鏡像查詢，不需要擔心漏掉，直接去重即可
            df_result = df_result.drop_duplicates(keep='first')
        return df_result
    
    async def update2es(self, df: pd.DataFrame, index_name: str, overwrite: bool = False):
        """
        更新相似度結果至 Elasticsearch。
        """
        # 1. 基本檢查
        if df.empty:
            logging.warning("DataFrame is empty, skipping process.")
            return

        # ==========================================
        # 2. 檢查 Index 狀態 (呼叫 Repo 方法)
        # ==========================================
        # 這裡不再去抓 raw client，而是使用 Repo 提供的方法
        index_exists = await self.es_repo.index_exists(index_name)
        should_create_index = False

        if index_exists:
            if overwrite:
                logging.info(f"Index '{index_name}' exists and overwrite=True. Deleting...")
                await self.es_repo.delete_index(index_name)
                should_create_index = True
            else:
                logging.info(f"Index '{index_name}' exists. Appending data...")
                should_create_index = False
        else:
            logging.info(f"Index '{index_name}' does not exist. Creating new...")
            should_create_index = True

        # ==========================================
        # 3. 定義 Settings & Mapping (僅建立時需要)
        # ==========================================
        if should_create_index:
            # --- A. Settings (N-gram) ---
            settings = {
                "analysis": {
                    "char_filter": {
                        "symbol_cleaner": {
                            "type": "pattern_replace",
                            "pattern": "[{}\"\\n\\r?]",
                            "replacement": ""
                        }
                    },
                    "tokenizer": {
                        "my_ngram_tokenizer": {
                            "type": "ngram",
                            "min_gram": 1,
                            "max_gram": 2,
                            "token_chars": ["letter", "digit"]
                        }
                    },
                    "analyzer": {
                        "custom_index_analyzer": {
                            "type": "custom",
                            "char_filter": ["symbol_cleaner"],
                            "tokenizer": "my_ngram_tokenizer",
                            "filter": ["lowercase"]
                        },
                        "custom_search_analyzer": {
                            "type": "custom",
                            "tokenizer": "my_ngram_tokenizer",
                            "filter": ["lowercase"]
                        },
                    }
                }
            }

            # --- B. Properties (Auto-detect) ---
            properties = {}
            for column in df.columns:
                dtype = df[column].dtype
                
                if column == 'embedding':
                    try:
                        first_valid_idx = df[column].first_valid_index()
                        if first_valid_idx is not None:
                            first_item = df[column].loc[first_valid_idx]
                            dims = len(first_item) if hasattr(first_item, '__len__') else 1024
                        else:
                            dims = 1024
                    except Exception:
                        dims = 1024
                        logging.warning(f"Warning: Could not infer dimensions for '{column}', defaulting to {dims}")

                    properties[column] = {
                        "type": "dense_vector",
                        "dims": dims,
                        "index": True,
                        "similarity": "cosine"
                    }
                    continue

                if pd.api.types.is_integer_dtype(dtype):
                    properties[column] = {"type": "integer"}
                elif pd.api.types.is_float_dtype(dtype):
                    properties[column] = {"type": "float"}
                elif pd.api.types.is_datetime64_any_dtype(dtype):
                    properties[column] = {"type": "date"}
                else:
                    properties[column] = {
                        "type": "text",
                        "analyzer": "custom_index_analyzer",
                        "search_analyzer": "custom_search_analyzer",
                        "fields": {"raw": {"type": "keyword", "ignore_above": 256}}
                    }

            mapping = {
                "dynamic": False,
                "properties": properties
            }

            # --- C. 呼叫 Repo 建立 Index ---
            await self.es_repo.create_index(index_name=index_name, mapping=mapping, settings=settings)

        # ==========================================
        # 4. 資料預處理 (Data Cleaning)
        # ==========================================
        logging.info("Preparing data for upload...")
        
        # A. NaN -> None
        df_clean = df.replace({np.nan: None})

        # B. Numpy Array -> List
        if 'embedding' in df_clean.columns:
            try:
                sample = df_clean['embedding'].iloc[0] if not df_clean.empty else None
                if isinstance(sample, np.ndarray):
                    df_clean['embedding'] = df_clean['embedding'].apply(
                        lambda x: x.tolist() if isinstance(x, np.ndarray) else x
                    )
            except Exception as e:
                logging.error(f"Warning processing embeddings: {e}")

        # C. 轉字典
        documents = df_clean.to_dict(orient='records')

        # ==========================================
        # 5. 批次上傳 (呼叫 Repo 方法)
        # ==========================================
        actions = [
            {
                "_index": index_name,
                "_source": doc
            }
            for doc in documents
        ]

        logging.info(f"Uploading {len(actions)} documents to '{index_name}'...")
        
        # 使用 Repo 封裝好的 bulk_insert
        await self.es_repo.bulk_insert(actions)
        return True
    
    
    # data source : DataFrame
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
    
    # data source : DataFrame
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
    
    async def compare(self, params):
        #TEST!
        if 0:
            df_raw = pd.read_excel("pcr_system/pcr_file/Consolidated_Findings_Report.xlsx")
            df_llm1 = pd.read_excel(f"pcr_system/pcr_result/文本相似度比對_CCD_CTY.xlsx")
            df_llm2 = pd.read_excel(f"pcr_system/pcr_result/文本相似度比對_CKS_CCD.xlsx")
            df_llm3 = pd.read_excel(f"pcr_system/pcr_result/文本相似度比對_CKS_CTY.xlsx")
            df_llm = pd.concat([df_llm1, df_llm2, df_llm3], ignore_index=True)
            succeed1 = await self.update2es(df_llm, index_name="similarity_result",overwrite=True)
            succeed2 = await self.update2es(df_raw, index_name="raw_data",overwrite=True)
        
        # Strip unnecessary parameters.
        # 提取必要資料
        plants = params.pop('Plant', [])
        # pop 'role' 以清除不需要的參數，同時不影響原代碼後續邏輯
        params.pop('role', None) 

        # 使用列表推導式 (List Comprehension) 達成
        new_params = [
            {'Plant_1': p1, 'Plant_2': p2, **params} 
            for p1, p2 in combinations(plants, 2)
        ]
        ####
        finally_result = []
        for params in new_params:
            # print the params
            for k, v in params.items():
                if v:
                    logging.info(f"{k}: {v}")
            # 
            df_a_raw, df_b_raw = await self.get_raw_data_dfs(params)
            df_matches = await self.get_compare_data_df(params)
            count_a_total = len(df_a_raw)
            count_b_total = len(df_b_raw)
            overlap_count = len(df_matches)
            logging.info(f"group 1 條件篩選後筆數: {count_a_total}")
            logging.info(f"group 2 條件篩選後筆數: {count_b_total}")
            logging.info(f"重疊 (相似且符合雙邊條件) 議題數: {overlap_count}")
            if not df_matches.empty:
                # Deal with df_matches
                # 移除所有包含 'extracted' 的欄位
                df = df_matches.copy()
                # 移除不必要的 extracted 欄位
                df_clean = df.drop(columns=df.filter(like='extracted').columns)
                # 自動提取前綴, 找所有以 _1 結尾的欄位並去掉最後兩個字元
                stubs = [col[:-2] for col in df_clean.columns if col.endswith('_1')]
                # 3. 建立 pair_id (讓原本同一列的資料擁有相同的 ID)
                df_clean['pair_id'] = range(1, len(df_clean) + 1)
                # 執行 wide_to_long
                # i: 這裡放入要重複出現的固定資訊 (pair_id, llm_result, reasoning)
                # j: 新的序號欄位 (1 或 2)
                df_long = pd.wide_to_long(
                    df_clean,
                    stubnames=stubs,
                    i=['pair_id', 'llm_result', 'reasoning'],
                    j='version',
                    sep='_',
                    suffix=r'\d+'
                ).reset_index()
                # 調整欄位順序，讓 pair_id 與 version 在最前面
                fixed_cols = ['pair_id', 'version']
                other_cols = [c for c in df_long.columns if c not in fixed_cols]
                df_result = df_long[fixed_cols + other_cols]
                # 排序，確保 1-1, 1-2, 2-1, 2-2 這樣排列
                df_result = df_result.sort_values(['pair_id', 'version']).reset_index(drop=True)
                # 正確的做法：一次性刪除多個關鍵字相關欄位
                drop_keywords = ['version', 'reasoning', 'llm_result', 'extracted']
                df_result = df_result.drop(columns=df_result.filter(regex='|'.join(drop_keywords)).columns)
                finally_result.append({
                    'plant_size': {params["Plant_1"]: count_a_total, params["Plant_2"]: count_b_total},
                    'overlap': overlap_count, 
                    'overlap_content': df_result.to_dict(orient='records')
                })
            else:
                pass
                finally_result.append({
                    'plant_size': {params["Plant_1"]: count_a_total, params["Plant_2"]: count_b_total},
                    'overlap': 0, 
                    'overlap_content': []
                })
        return finally_result

    