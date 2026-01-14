import requests
import pandas as pd
import os
import re
from datetime import datetime
from requests_ntlm import HttpNtlmAuth
from urllib.parse import unquote

# =================設定區=================
# 🔴 請在此填入您的帳號與密碼
USER = 'COMPAL\\Simpson_Huang'
PASSWORD = 'SH@05170091_8'  # <--- 請填回您的密碼

# API 設定
BASE_URL = "http://tpeqas01/qpaweb/api/report/query"

# 依序處理這些廠區，並建立對應的子資料夾
PLANT_LIST = ["CKS", "CCD", "CTY", "CHV"]

API_PARAMS = {
    "model": "",
    "lineType": "",
    "qpaType": "",
    "beginDate": "2020-01-01",
    "endDate": "2025-12-31"
}

# 存檔主目錄
DOWNLOAD_FOLDER = "pcr_system/pcr_file/downloaded_files"
TARGET_COLUMN = "Improve_Action"  # 目標欄位名稱
FINDING_KEYWORD = "finding"       # 篩選檔名的關鍵字
FINDING_COLUMN = "Audit Finding"  # Excel 內要抓取的欄位
TIME_SORT_COLUMN = "CreateTime"
META_COLUMNS = ["Plant", "VDate", "Site", "LineType", "Model", "QPAType", "Improve_Action", "CreateTime"]
# ========================================

def get_auth():
    """建立 NTLM 驗證物件"""
    return HttpNtlmAuth(USER, PASSWORD)

def clean_filename(filename):
    """移除檔名中的非法字元"""
    return re.sub(r'[\\/*?:"<>|]', "", filename)

def fetch_api_data(url, params, auth):
    """呼叫 API 並將回傳資料轉換為 DataFrame"""
    current_plant = params.get("plant", "Unknown")
    print(f"📡 [{current_plant}] 正在連線 API ...")
    
    try:
        os.environ['http_proxy'] = ""
        os.environ['https_proxy'] = ""
        response = requests.get(url, params=params, timeout=30, auth=auth)
        if response.status_code != 200:
            print(f"❌ [{current_plant}] 請求失敗 (Status: {response.status_code})")
            return None
        try:
            data = response.json()
        except ValueError:
            print(f"❌ [{current_plant}] 回傳資料非 JSON 格式")
            return None

        if isinstance(data, list):
            return pd.DataFrame(data)
        elif isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, list):
                    return pd.DataFrame(value)
            return pd.DataFrame([data])
        else:
            return None

    except Exception as e:
        print(f"❌ [{current_plant}] 連線發生錯誤: {e}")
        return None

def download_file(file_url, save_folder, auth):
    """下載單一檔案"""
    try:
        file_url = file_url.strip()
        raw_filename = unquote(file_url.split('/')[-1])
        filename = clean_filename(raw_filename) 
        
        save_path = os.path.join(save_folder, filename)

        # 顯示下載進度
        print(f"   ⬇️ 下載中: {filename} ...", end="\r")

        with requests.get(file_url, auth=auth, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        
        print(f"   ✅ 下載完成: {filename}" + " " * 10) 
        return True

    except Exception as e:
        print(f"   ❌ 下載失敗 ({filename}): {e}")
        return False
def extract_finding_content(file_path, original_row_data):
    """
    讀取下載的 Excel (支援 xls/xlsx 及多 Sheet)，
    抓取 'Audit Finding' 欄位，並將 API 欄位合併進去。
    """
    extracted_frames = [] # 用來存這一個檔案中所有 Sheet 抓到的資料
    filename = os.path.basename(file_path)

    try:
        # ====================================================
        # 🆕 修改點：sheet_name=None 代表讀取所有 Sheets
        # Pandas 會自動根據副檔名選擇引擎 (.xls -> xlrd, .xlsx -> openpyxl)
        # ====================================================
        all_sheets_dict = pd.read_excel(file_path, sheet_name=None)
        
        # 遍歷每一個 Sheet
        for sheet_name, df_sheet in all_sheets_dict.items():
            
            # 檢查目標欄位是否存在於該 Sheet
            if FINDING_COLUMN in df_sheet.columns:
                
                # 只取需要的欄位，並去除空值
                subset = df_sheet[[FINDING_COLUMN]].dropna().copy()
                
                if not subset.empty:
                    # 1. 填入 API 原始資料
                    for col in META_COLUMNS:
                        subset[col] = original_row_data.get(col, "")
                    
                    # 2. 填入檔案資訊
                    subset["Source_File"] = filename
                    subset["Sheet_Name"] = sheet_name # 🆕 紀錄資料來自哪一個 Sheet
                    
                    extracted_frames.append(subset)
        
        # 如果這個檔案裡的任何 Sheet 有抓到資料，就合併回傳
        if extracted_frames:
            return pd.concat(extracted_frames, ignore_index=True)
        else:
            return None

    except ImportError as e:
        print(f"   ❌ 缺少套件無法讀取 {filename}: {e} (請安裝 xlrd 或 openpyxl)")
        return None
    except Exception as e:
        # 印出錯誤但不中斷程式
        # print(f"   ⚠️ 讀取失敗 ({filename}): {e}") 
        return None

def main():
    if not os.path.exists(DOWNLOAD_FOLDER):
        os.makedirs(DOWNLOAD_FOLDER)

    auth = get_auth()
    all_findings_collection = []

    print(f"🏭 準備處理廠區清單: {PLANT_LIST}\n")

    for plant in PLANT_LIST:
        print(f"=== 正在處理廠區: {plant} ===")
        plant_subfolder = os.path.join(DOWNLOAD_FOLDER, plant)
        if not os.path.exists(plant_subfolder):
            os.makedirs(plant_subfolder)

        current_params = API_PARAMS.copy()
        current_params["plant"] = plant
        df = fetch_api_data(BASE_URL, current_params, auth)

        if df is None or df.empty:
            print(f"   ⚠️ 此廠區無資料，跳過。")
            print("-" * 30)
            continue
        
        # ====================================================
        # 🆕 邏輯修改：過濾出時間最新的檔案
        # ====================================================
        print(f"   🔍 正在篩選最新版本檔案 (依據 {TIME_SORT_COLUMN})...")

        # 1. 產生暫時的檔名欄位 (用來識別是否為同一個檔案)
        #    利用 unquote 和 split 解析出 URL 最後一段作為檔名
        df['Temp_Filename'] = df[TARGET_COLUMN].apply(lambda x: unquote(str(x).split('/')[-1]))

        # 2. 轉換時間欄位格式 (確保是 datetime 物件才能正確排序)
        if TIME_SORT_COLUMN in df.columns:
            df[TIME_SORT_COLUMN] = pd.to_datetime(df[TIME_SORT_COLUMN], errors='coerce')
            
            # 3. 排序：時間由新到舊 (Descending)
            df = df.sort_values(by=TIME_SORT_COLUMN, ascending=False)
        else:
            print(f"   ⚠️ 警告：找不到時間欄位 '{TIME_SORT_COLUMN}'，無法依照時間篩選，將保留第一筆出現的資料。")

        # 4. 去重複：針對 'Temp_Filename'，只保留第一筆 (因為已經排序過，第一筆就是最新的)
        initial_count = len(df)
        df = df.drop_duplicates(subset=['Temp_Filename'], keep='first')
        final_count = len(df)

        if initial_count > final_count:
            print(f"   ✂️ 已移除 {initial_count - final_count} 筆舊版重複檔案，只保留最新版。")
        else:
            print(f"   ✅ 無重複檔名。")

        # ====================================================

        files_processed_count = 0
        
        for index, row in df.iterrows():
            download_link = str(row.get(TARGET_COLUMN, ""))
            
            if download_link.startswith("http"):
                raw_filename = unquote(download_link.split('/')[-1])
                filename = clean_filename(raw_filename)
                file_path = os.path.join(plant_subfolder, filename)
                
                download_file(download_link, plant_subfolder, auth)
                
                if os.path.exists(file_path) and (FINDING_KEYWORD in filename.lower()):
                    merged_df = extract_finding_content(file_path, row)
                    
                    if merged_df is not None:
                        all_findings_collection.append(merged_df)
                        files_processed_count += 1
                        print(f"   📖 已解析併入: {filename}", end="\r")

        print(f"\n   📊 {plant} 處理完成，共解析 {files_processed_count} 個檔案。")
        print("-" * 30)

    print("\n💾 正在彙整所有結果...")
    
    if all_findings_collection:
        final_report = pd.concat(all_findings_collection, ignore_index=True)
        
        cols = META_COLUMNS + ["Source_File", "Sheet_Name", FINDING_COLUMN]
        existing_cols = [c for c in cols if c in final_report.columns]
        final_report = final_report[existing_cols]

        output_path = "pcr_system/pcr_file/Consolidated_Findings_Report.xlsx"
        final_report.rename(columns={"Audit Finding": "finding"}, inplace=True)
        final_report.to_excel(output_path, index=False)
        print(f"🎉 成功！已產出總表: {output_path}")
        print(f"📝 總筆數: {len(final_report)}")
        print(final_report.head())
    else:
        print("⚠️ 沒有抓取到任何資料。")

if __name__ == "__main__":
    main()