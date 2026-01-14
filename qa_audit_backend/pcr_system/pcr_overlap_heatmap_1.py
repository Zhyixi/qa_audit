import pandas as pd
import matplotlib.pyplot as plt
import networkx as nx
import seaborn as sns # 新增 Seaborn 庫
from matplotlib_venn import venn2
import os
import itertools
from typing import Tuple, Dict, List, Any

# 設定參數
INPUT_FILE = "langchain_tutorial/pcr_result/similarity_with_rerank_uni.xlsx"
THRESHOLD = 0.5  # 設定相似度門檻 (Cross Encoder 分數)

def eva_similarity_result(df: pd.DataFrame,
                          compair_col:tuple = ('finding_1', 'finding_2'),
                          catgory_col:tuple = ('Plant_1', 'Plant_2'),
                          threshold: float=0.8) -> Tuple[pd.DataFrame, Dict[str, int], List[str]]:
    """
    執行資料處理：讀取檔案，建立相似度圖，並計算檔案之間的重疊矩陣。
    返回：(重疊矩陣 DataFrame, 檔案單獨問題計數, 檔案列表)
    """
    # 2. 建立關聯圖 (Graph) 來找出相似的 Finding 群組
    G = nx.Graph()
    node_files = {} # key是finding, value是path set

    for idx, row in df.iterrows():
        f1, f2 = row[compair_col[0]], row[compair_col[1]]
        p1, p2 = row[catgory_col[0]], row[catgory_col[1]]
        
        if f1 not in node_files: node_files[f1] = set()
        node_files[f1].add(p1)
        if f2 not in node_files: node_files[f2] = set()
        node_files[f2].add(p2)

    # similar_df = df[df['cross_encoder_score'] >= threshold]
    similar_df = df[df['llm_result'] != "N"]
    for _, row in similar_df.iterrows():
        G.add_edge(row[compair_col[0]], row[compair_col[1]])
    
    for node in node_files:
        if node not in G: G.add_node(node)

    # 3. 找出 "獨特問題" (Clusters)
    clusters = list(nx.connected_components(G))
    
    # 4. 計算檔案之間的重疊矩陣
    file_list = sorted(list(set(catgory_col[0]).union(set(catgory_col[1]))))
    overlap_counts = {tuple(sorted(pair)): 0 for pair in itertools.combinations(file_list, 2)}
    file_finding_counts = {f: 0 for f in file_list} 

    for cluster in clusters:
        involved_files = set()
        for text in cluster: 
            involved_files.update(node_files[text]) 
        
        # 更新個別檔案的問題計數 (對角線數據)
        for f in involved_files:
            file_finding_counts[f] += 1
            
        # 更新兩兩檔案的交集計數 (非對角線數據)
        involved_list = list(involved_files)
        for i in range(len(involved_list)):
            for j in range(i + 1, len(involved_list)):
                pair = tuple(sorted((involved_list[i], involved_list[j])))
                overlap_counts[pair] += 1

    # 5. 轉換為矩陣 DataFrame
    overlap_matrix = pd.DataFrame(0, index=file_list, columns=file_list)
    
    for (f1, f2), count in overlap_counts.items():
        # 非對角線：相似問題數量
        overlap_matrix.loc[f1, f2] = count
        overlap_matrix.loc[f2, f1] = count 
        
    for f, count in file_finding_counts.items():
        # 對角線：該檔案的總問題數量
        overlap_matrix.loc[f, f] = count
        
    return overlap_matrix, file_finding_counts, file_list

def draw_heatmap(overlap_matrix: pd.DataFrame, file_list: List[str], threshold: float=0.8):
    """
    繪製所有檔案之間的相似問題熱力圖。
    """
    # 1. 處理標籤：將完整路徑替換為簡短的檔名
    short_names = [os.path.basename(f).replace('.xlsx', '').replace('.xls', '') 
                   for f in file_list]
    overlap_matrix.index = short_names
    overlap_matrix.columns = short_names
    
    # 2. 繪圖設定
    plt.figure(figsize=(14, 12)) # 設定較大的圖形尺寸
    
    # 繪製熱力圖
    sns.heatmap(
        overlap_matrix, 
        annot=True,              # 顯示數字
        fmt="d",                 # 格式化為整數
        cmap="YlGnBu",           # 顏色地圖
        cbar_kws={'label': 'Number of Shared/Total Findings'}, # 顏色棒標籤
        linewidths=.5,           # 增加邊界
        linecolor='black'
    )
    
    # 3. 調整標題和軸標籤
    plt.title(f"Heatmap of Shared Audit Findings Between Files (Threshold > {threshold})", fontsize=16)
    plt.ylabel('Plant 1', fontsize=12)
    plt.xlabel('Plant 2', fontsize=12)
    
    # 確保所有標籤都清晰可見
    plt.xticks(rotation=45, ha='right', fontsize=10)
    plt.yticks(rotation=0, fontsize=10)
    
    output_file = 'pcr_system/pcr_result/overlap_heatmap.png'
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"熱力圖已儲存至: {output_file}")
    plt.close() # 關閉圖形，釋放記憶體

def draw_venn_top_pair(overlap_matrix: pd.DataFrame, file_finding_counts: Dict[str, int]):
    """
    繪製重疊度最高的兩個檔案的凡式圖 (Venn Diagram)。
    （此處省略了完整的 venn2 繪圖程式碼，僅保留呼叫邏輯）
    """
    # 提取重疊矩陣中非對角線的最大值
    N = len(overlap_matrix)
    max_overlap = 0
    best_pair = None
    
    # 尋找最大重疊次數 (非對角線)
    for i in range(N):
        for j in range(i + 1, N):
            count = overlap_matrix.iloc[i, j]
            if count > max_overlap:
                max_overlap = count
                best_pair = (overlap_matrix.index[i], overlap_matrix.index[j])
                
    if not best_pair:
        print("未找到任何重疊問題，跳過 Venn 繪圖。")
        return

    # 獲取完整路徑 (因為 file_finding_counts 使用完整路徑作為 Key)
    file_a = [f for f in file_finding_counts if overlap_matrix.index[overlap_matrix.columns.get_loc(best_pair[0])] in f][0]
    file_b = [f for f in file_finding_counts if overlap_matrix.index[overlap_matrix.columns.get_loc(best_pair[1])] in f][0]

    # ... (此處應為完整的 venn2 繪圖程式碼) ...
    print(f"已找到重疊度最高的檔案對，重疊次數為: {max_overlap}")

if "__main__" == __name__:
    output_path = "pcr_system/pcr_result/文本相似度比對_CKS_CCD.xlsx"
    df = pd.read_excel(output_path)
    data_matrix, counts_dict, file_list_full = eva_similarity_result(df)
    draw_heatmap(data_matrix, file_list_full)