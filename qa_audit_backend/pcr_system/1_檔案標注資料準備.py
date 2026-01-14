from langchain_openai import ChatOpenAI
import pandas as pd
import numpy as np
import json
from langchain_core.messages import HumanMessage, SystemMessage
from sentence_transformers import SentenceTransformer, CrossEncoder
import os
import itertools
from typing import List, Tuple
import tqdm
from sentence_transformers import CrossEncoder
import torch
from datasets import load_dataset
import pandas as pd
import numpy as np
from scipy.stats import spearmanr, pearsonr
from sklearn.metrics import accuracy_score, f1_score
import pandas as pd
from scipy.stats import spearmanr, pearsonr
from sklearn.metrics import accuracy_score, f1_score, mean_squared_error, mean_absolute_error # <-- 新增導入

def show_sample(dataset_name, subset=None, split='validation', num_samples=3):
    print(f"\n{'='*20} 載入資料集: {dataset_name} ({subset}) {'='*20}")
    try:
        # 載入資料集 (自動處理下載與 Parquet 轉換)
        ds = load_dataset(dataset_name, subset, split=split)
        # 顯示欄位資訊
        print(f"資料量: {len(ds)} 筆 | 欄位: {ds.column_names}")
        # 顯示樣本
        for i in range(num_samples):
            item = ds[i]
            # 根據不同資料集結構取出句子與標籤
            if 'sentence1' in item: # STSb, PAWS
                s1, s2 = item['sentence1'], item['sentence2']
            elif 'question1' in item: # Quora
                s1, s2 = item['question1'], item['question2']
            try:
                label = item['label']
            except:
                label = item['score']
            yield s1, s2, label
            
    except Exception as e:
        print(f"載入失敗: {e}")

def evaluate_similarity_results(df: pd.DataFrame, threshold: float, sts_model_name:str, emb_model_name:str):
    """
    載入 STSb 測試結果 CSV 檔案，並計算 Cross-Encoder 和 Bi-Encoder 的評估指標。
    """
    df['true_label_norm'] = df['label']
    # 確保分數欄位是數值類型
    df['sts_score'] = pd.to_numeric(df['sts_score'])
    df['embedding_score'] = pd.to_numeric(df['embedding_score'])
    # -----------------------------------------------------
    # 2. 迴歸指標 (Regression Metrics) - STSb 的標準評估方法
    # -----------------------------------------------------
    # Spearman Rho (斯皮爾曼相關係數) 衡量等級相關性
    sts_spearman, _ = spearmanr(df['true_label_norm'], df['sts_score'])
    emb_spearman, _ = spearmanr(df['true_label_norm'], df['embedding_score'])
    # Pearson R (皮爾遜相關係數) 衡量線性相關性
    sts_pearson, _ = pearsonr(df['true_label_norm'], df['sts_score'])
    emb_pearson, _ = pearsonr(df['true_label_norm'], df['embedding_score'])
    # -----------------------------------------------------
    # 3. 新增 Loss 計算 (Regression Loss)
    # -----------------------------------------------------
    # 均方誤差 (Mean Squared Error, MSE)
    sts_mse = mean_squared_error(df['true_label_norm'], df['sts_score'])
    emb_mse = mean_squared_error(df['true_label_norm'], df['embedding_score'])
    # 平均絕對誤差 (Mean Absolute Error, MAE)
    sts_mae = mean_absolute_error(df['true_label_norm'], df['sts_score'])
    emb_mae = mean_absolute_error(df['true_label_norm'], df['embedding_score'])
    # -----------------------------------------------------
    # 4. 分類指標 (Classification Metrics) - 基於閾值 0.6
    # -----------------------------------------------------
    # 根據閾值對真實標籤和預測分數進行二元化 (True=1, False=0)
    # 注意：這裡應該使用 'true_label_norm'，因為它是 0-1 範圍
    true_binary = (df['true_label_norm'] >= threshold).astype(int)
    sts_pred_binary = (df['sts_score'] >= threshold).astype(int)
    emb_pred_binary = (df['embedding_score'] >= threshold).astype(int)
    # 計算準確率 (Accuracy) 和 F1 Score
    sts_accuracy = accuracy_score(true_binary, sts_pred_binary)
    emb_accuracy = accuracy_score(true_binary, emb_pred_binary)
    # F1 Score 常用於二元分類，平衡準確率和召回率
    sts_f1 = f1_score(true_binary, sts_pred_binary)
    emb_f1 = f1_score(true_binary, emb_pred_binary)
    # -----------------------------------------------------
    # 5. 返回所有結果
    # -----------------------------------------------------
    results = {
        "sts_model_name":[sts_model_name],
        "emb_model_name":[emb_model_name],
        "sts_spearman": [sts_spearman],
        "emb_spearman": [emb_spearman],
        "sts_pearson": [sts_pearson],
        "emb_pearson": [emb_pearson],
        "sts_mse": [sts_mse],
        "emb_mse": [emb_mse],
        "sts_mae": [sts_mae],
        "emb_mae": [emb_mae],
        "sts_accuracy": [sts_accuracy],
        "emb_accuracy": [emb_accuracy],
        "sts_f1": [sts_f1],
        "emb_f1": [emb_f1],
    }
    return pd.DataFrame(results)

# 1. STS Benchmark (STSb): 測試「語意細微程度」 (0~5分)
# 2. Quora Question Pairs (QQP): 測試「意圖重複」 (0=不同, 1=重複)
# 3. PAWS: 測試「關鍵字陷阱」 (0=不同, 1=Paraphrase) 這是專門用來騙模型的資料集（字很像但意思不同）
# show_sample(dataset_name='paws', subset='labeled_final')

sts_model_name = 'cross-encoder/stsb-roberta-large'
sts_model = CrossEncoder(sts_model_name)
embedding_model_name = "BAAI/bge-m3"
embedding_model = SentenceTransformer(embedding_model_name)

SIMILARITY_THRESHOLD = 0.6

print(f"目前使用的sts模型: {sts_model.config._name_or_path}")
print(f"目前使用的embedding模型: {embedding_model_name}")
N = 1500
# --- 1. 初始化設定與模型 ---
vllm_service_url = "http://10.129.128.71:8080/v1"
vllm_model_id = "huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5"
vllm_langchain_general_llm = ChatOpenAI(
        model=vllm_model_id,
        temperature=0,
        max_tokens=1024,
        timeout=None,
        max_retries=2,
        api_key="EMPTY",
        base_url=vllm_service_url)

# --- 2. 檔案處理函數 ---
def get_all_file_absolute_paths(directory_path: str) -> List[str]:
    """遞迴掃描目錄取得所有檔案絕對路徑"""
    file_list = []
    for root, _, files in os.walk(directory_path):
        for file in files:
            full_path = os.path.join(root, file)
            absolute_path = os.path.abspath(full_path)
            file_list.append(absolute_path)
    return file_list

def combine_files_to_dataframe(paths: List[str]) -> pd.DataFrame:
    all_dfs = []
    for path in tqdm.tqdm(paths, desc="Reading and combining files"):
        try:
            df = pd.read_excel(path)[["Audit Finding"]]
            filename = os.path.basename(path)
            df['source_file_path'] = filename
            # 1. 轉字串並去除前後空白 (解決 "Text" vs "Text " 問題)
            df['Audit Finding'] = df['Audit Finding'].astype(str).str.strip()
            # 2. 去除空值
            df = df[df['Audit Finding'] != ""]
            df = df[df['Audit Finding'] != "nan"]
            # 3. 該檔案內部去除重複 (解決重複貼上問題)
            df = df.drop_duplicates(subset=['Audit Finding'])
            all_dfs.append(df)
        except Exception as e:
            print(f"❌ Error reading file {path}: {e}")
    if all_dfs:
        combined_df = pd.concat(all_dfs, ignore_index=True)
        return combined_df
    return pd.DataFrame()

# --- 3. 核心計算函數 (修改後) ---
def calculate_self_similarity_matrix(df: pd.DataFrame, reranker_model) -> pd.DataFrame:
    """
    計算 DataFrame 兩兩相似度，僅使用 Cross-Encoder (Rerank) 分數，並依分數排序。
    """
    # 1. 數據清理：去除空值與空字串
    df_clean = df.copy()
    df_clean["Audit Finding"] = df_clean["Audit Finding"].fillna('').astype(str)
    # 過濾掉內容真的為空的行
    df_clean = df_clean[df_clean["Audit Finding"].str.strip() != ""]
    # 重設索引以確保後續對應正確
    df_clean.reset_index(drop=True, inplace=True)
    texts = df_clean["Audit Finding"].tolist()
    if not texts:
        print("No valid texts to process.")
        return pd.DataFrame()
    N = len(texts)
    records = []
    pairs_for_rerank = [] # 準備給 CrossEncoder 的列表
    
    print(f"Preparing {N} pairs for Cross-Encoder...")
    
    # 3. 建立配對列表
    total_n = N*N
    progree_bar = tqdm.tqdm(total=total_n, desc="Building pairs")
    
    for i in range(N):
        for j in range(N):
            progree_bar.update(1)
            text_i = texts[i]
            text_j = texts[j]
        
            # 將配對加入列表
            pairs_for_rerank.append([text_i, text_j])
            # 記錄 Metadata
            records.append({
                "finding_1": text_i,
                "finding_2": text_j,
                "path_1": df_clean['source_file_path'].iloc[i],
                "path_2": df_clean['source_file_path'].iloc[j],
            })
    result_df = pd.DataFrame(records)
    progree_bar.close()
    if result_df.empty:
        return result_df

    # 4. 計算 Rerank 分數 (Cross-Encoder)
    print("Running Cross-Encoder Reranking (This acts as the primary similarity score)...")
    # batch_size 依據顯存大小調整，通常 32 或 64
    rerank_scores = reranker_model.predict(
        pairs_for_rerank, 
        batch_size=32, 
        show_progress_bar=True,
        convert_to_numpy=True
    )
    result_df["cross_encoder_score"] = rerank_scores
    # 5. 排序結果
    print("Sorting results...")
    result_df.reset_index(drop=True, inplace=True)
    result_df = result_df.sort_values(
        by=["cross_encoder_score"], 
        ascending=[False]
    )
    return result_df


def create_issue_comparison_report():
    """
    Reads 4 input files, performs pairwise sentence comparison, and saves the result to an Excel file.
    The user needs to configure the input directory, filenames, and column names inside this function.
    """
    # --- 1. CONFIGURATION: Please edit these values ---
    try:
        # Define the directory containing your input files.
        input_dir = "pcr_system/pcr_file/待標註原始資料_比對結果401組資料"
        # Automatically scan the directory for files.
        print(f"Scanning for files in '{input_dir}'...")
        filenames = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f))]
        if not filenames:
            print(f"❌ ERROR: No files found in '{input_dir}'. Please check the path.")
            return
        print(f"✅ Found {len(filenames)} files: {filenames}")
        pass
        # Define the exact column names for sequence ID and sentence content.
        id_col = "Item"
        sentence_col = "Audit Finding"
        # Sample file creation is disabled as we are now scanning a live directory.
        output_filename = "pcr_system/pcr_result/IssueComparison.xlsx"
        file_paths = [os.path.join(input_dir, fname) for fname in filenames]
        # --- 2. Generate file pairs ---
        file_pairs = list(itertools.combinations(file_paths, 2))
        print(f"\nGenerated {len(file_pairs)} file pairs for comparison.")
        for path_a, path_b in file_pairs:
            print("*******************************")
            print(path_a)
            print(path_b)
            print("*******************************")
        pass
        # --- 3. Process pairs and generate rows ---
        all_rows = []
        for path_a, path_b in tqdm.tqdm(file_pairs, desc="Comparing file pairs"):
            try:
                df_a = pd.read_excel(path_a)
                df_a.reset_index(inplace=True, drop=True)
                df_b = pd.read_excel(path_b)
                df_b.reset_index(inplace=True, drop=True)
                print(f"df_a: {len(df_a)}")
                print(f"df_b: {len(df_b)}")
                pass
                # Validate columns
            except Exception as e:
                print(f"❌ ERROR: Could not process pair ({os.path.basename(path_a)}, {os.path.basename(path_b)}): {e}")
                pass
            pass
            # Cartesian product of sentences
            for idx_a, row_a in df_a.iterrows():
                for idx_b, row_b in df_b.iterrows():
                    pass
                    try:
                        
                        Sentence_A = row_a['Audit Finding.1']
                    except KeyError as e:
                        Sentence_A = row_a[sentence_col]
                    try:
                        Sentence_B = row_b['Audit Finding.1']
                    except KeyError as e:
                        Sentence_B = row_b[sentence_col]
                    all_rows.append({
                        'FileName_A': os.path.basename(path_a),
                        'FileName_B': os.path.basename(path_b),
                        'SequenceID_A': idx_a+1,
                        'SequenceID_B': idx_b+1,
                        'Sentence_A': Sentence_A,
                        'Sentence_B': Sentence_B,
                        'Label': None,
                        'Category_A': None,
                        'Category_B': None
                    })
            

        if not all_rows:
            print("\nNo comparison data was generated. Please check your input files and configuration.")
            return

        # --- 4. Save to Excel ---
        print("\nSaving results to Excel...")
        output_df = pd.DataFrame(all_rows)
        output_columns = ['FileName_A', 'FileName_B', 'SequenceID_A', 'SequenceID_B', 'Sentence_A', 'Sentence_B', 'Label', 'Category_A', 'Category_B']
        output_df = output_df[output_columns]

        output_df.to_excel(output_filename, index=False)
        print(f"✅ Successfully created comparison file: {output_filename}")

    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        print("Please review the configuration variables at the top of the `create_issue_comparison_report` function.")

if __name__ == "__main__":
    create_issue_comparison_report()