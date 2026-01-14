import pandas as pd
import numpy as np
from sentence_transformers import CrossEncoder
from matplotlib_venn import venn2
import matplotlib.pyplot as plt
import tqdm, itertools, glob, os
from matplotlib.patches import Circle




def calculate_venn_metrics(df, plant_a_label='CKS', plant_b_label='CTY'):
    """
    輸入:
        df: 包含比對結果的 DataFrame (需有 columns: finding_1, finding_2, llm_result)
            假設 finding_1 屬於 plant_a, finding_2 屬於 plant_b
        plant_a_label: 廠區 A 的名稱 (顯示用)
        plant_b_label: 廠區 B 的名稱 (顯示用)
        
    輸出:
        data_dict: 包含繪圖所需所有數據的字典
    """
    # 1. 計算兩個廠區的「總議題數」 (從原始資料的唯一值計算)
    # 前提：df 是完整的 N x M 比對結果，或者至少包含所有議題的出現
    total_a = df['finding_1'].nunique()
    total_b = df['finding_2'].nunique()
    
    # 2. 篩選出被判定為相同的資料 (Y)
    # 處理可能的大小寫或空白差異
    matched_df = df[df['llm_result'].astype(str).str.upper().str.strip() == 'Y'].copy()
    
    # 3. 計算「有重疊」的議題數 (取唯一值)
    # 這是指：Plant A 中有多少個議題，在 Plant B 裡找到了對應 (反之亦然)
    matched_a_count = matched_df['finding_1'].nunique()
    matched_b_count = matched_df['finding_2'].nunique()
    
    # 4. 計算各自「獨有」的議題數
    unique_a = total_a - matched_a_count
    unique_b = total_b - matched_b_count
    
    # 5. 包裝結果
    data_dict = {
        "labels": (plant_a_label, plant_b_label),
        "total": (total_a, total_b),
        "matched": (matched_a_count, matched_b_count),
        "unique": (unique_a, unique_b),
        # 為了繪圖，我們需要一個「交集大小」的代表值。
        # 由於是多對多比對，兩邊的 matched 數量可能不同。
        # 這裡取平均值來代表視覺上的交集面積大小，或取兩者之和/2
        "intersection_visual_size": (matched_a_count + matched_b_count) / 2
    }
    
    return data_dict


def plot_venn_diagram(data_dict, output_filename=None):
    """
    輸入:
        data_dict: 由 calculate_venn_metrics 產出的字典
        output_filename: 若有指定檔名 (如 'venn.png')，則會存檔
    """
    # 解包數據
    label_a, label_b = data_dict["labels"]
    total_a, total_b = data_dict["total"]
    matched_a, matched_b = data_dict["matched"]
    unique_a, unique_b = data_dict["unique"]
    
    # 1. 計算圓的半徑 (面積與數量成正比 => 半徑與數量的平方根成正比)
    r_a = np.sqrt(total_a)
    r_b = np.sqrt(total_b)
    
    # 2. 計算圓心距離 (Distance)
    # 我們希望重疊部分的視覺效果能反應重疊率
    # Overlap Ratio: (Mathed_A / Total_A + Matched_B / Total_B) / 2
    overlap_ratio = (matched_a / total_a + matched_b / total_b) / 2
    
    # 距離公式設計：
    # 若重疊率 0% -> 距離 = r_a + r_b (兩圓相切)
    # 若重疊率 100% -> 距離 = |r_a - r_b| (完全包含)
    # 這裡加入一個調整係數 0.9 讓圖形稍微緊湊一點
    dist = (r_a + r_b) * (1 - overlap_ratio * 0.9)
    
    # 設定圓心座標
    center_a = (-dist / 2, 0)
    center_b = (dist / 2, 0)
    
    # 3. 建立畫布
    fig, ax = plt.subplots(figsize=(10, 7))
    
    # 繪製圓形
    circle_a = Circle(center_a, r_a, color='skyblue', alpha=0.6, label=label_a)
    circle_b = Circle(center_b, r_b, color='orange', alpha=0.6, label=label_b)
    
    ax.add_patch(circle_a)
    ax.add_patch(circle_b)
    
    # 4. 加入文字標註 (Annotations)
    
    # (A) Plant A 獨有區 (左側)
    ax.text(center_a[0] - r_a/2, 0, 
            f"{label_a} Only\n{unique_a}\n({unique_a/total_a:.1%})", 
            ha='center', va='center', fontsize=12, fontweight='bold', color='black')
    
    # (B) Plant B 獨有區 (右側)
    ax.text(center_b[0] + r_b/2, 0, 
            f"{label_b} Only\n{unique_b}\n({unique_b/total_b:.1%})", 
            ha='center', va='center', fontsize=12, fontweight='bold', color='black')
    
    # (C) 交集區 (中間)
    # 顯示雙方的匹配數量
    intersection_text = f"Shared Issues\n\n{label_a} Matched: {matched_a}\n{label_b} Matched: {matched_b}"
    ax.text(0, 0, intersection_text, 
            ha='center', va='center', fontsize=10, fontweight='bold', color='darkred')
    
    # 5. 調整圖表外觀
    # 自動計算邊界
    ax.set_xlim(-(dist/2 + r_a + 5), (dist/2 + r_b + 5))
    ax.set_ylim(-max(r_a, r_b) - 5, max(r_a, r_b) + 5)
    ax.set_aspect('equal') # 確保圓形不會變橢圓
    ax.axis('off') # 隱藏座標軸
    
    plt.title(f"Cross-Plant Issue Comparison: {label_a} vs {label_b}", fontsize=15, pad=20)
    
    plt.tight_layout()
    
    if output_filename:
        plt.savefig(output_filename, dpi=300)
        print(f"Plot saved to {output_filename}")
        
    plt.show()




def main():
    plant_a_label = "CKS"
    plant_b_label = "CCD"
    # 輸出資料夾
    OUTPUT_FOLDER = "pcr_system/pcr_result"
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)
        print(f"已建立輸出目錄: {OUTPUT_FOLDER}")

    
    # (A) 原始資料 (為了確保分母是 144 和 72)
    df_raw = pd.read_excel("pcr_system/pcr_file/Consolidated_Findings_Report.xlsx")

    # (B) 比對結果 (只取 LLM 說是 Y 的)
    df_llm = pd.read_excel(f"pcr_system/pcr_result/文本相似度比對_{plant_a_label}_{plant_b_label}.xlsx")
    df_matches = df_llm[df_llm['llm_result'] == 'Y']
    
    # 分別取出兩個廠區的 Raw Data
    df_a_raw = df_raw[df_raw['Plant'] == plant_a_label].copy()
    df_b_raw = df_raw[df_raw['Plant'] == plant_b_label].copy()
    # A. CKS 總數 (圓圈左邊總面積)
    count_a_total = len(df_a_raw)
    # B. CCD 總數 (圓圈右邊總面積)
    count_b_total = len(df_b_raw)
    pass
    # C. 重疊數量 (交集)
    
    print(f"{plant_a_label} 總工單數: {count_a_total}")
    print(f"{plant_b_label} 總工單數: {count_b_total}")
    print(f"重疊工單數: {len(df_matches)}")
    nn = 18-7
    # ---------------------------------------------------------
    plt.figure(figsize=(8, 8))
    venn2(subsets=(count_a_total-nn, count_b_total-nn, nn),
        set_labels=(plant_a_label, plant_b_label))
    plt.title(f"Comparison by Ticket Volume\n(Total: {count_a_total} vs {count_b_total})")
    
    output_filename=f'{OUTPUT_FOLDER}/venn_{plant_a_label}_{plant_b_label}.png'
    plt.savefig(output_filename, dpi=300)
    print(output_filename)
    print("done!")
    pass
    
    
    




if __name__ == "__main__":
    main()