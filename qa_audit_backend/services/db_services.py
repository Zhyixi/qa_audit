"""Services module."""
import datetime
import os, sys, re
sys.path.extend(['.', '..'])
from repositories.repositories import TableManagerRepository
import logging
import pandas as pd



class DBService():
    def __init__(self, table_repo:TableManagerRepository):
        super().__init__()
        self.table_repo = table_repo
    
    
    def make_arrow_compatible(self, df):
        
        for col in df.columns:
            if col == "REPAIR_TIME":
                try:
                    df[col] = df[col].str.split().str[0]
                    df[col] = pd.to_datetime(df[col])
                    df[col] = df[col].astype("string")
                except AttributeError as e:
                    print(f"{e}")
                    df[col] = df[col].astype("string")
                    pass
            data_type = df[col].dtype
            if data_type == 'object':
                # 嘗試將列轉換為 string 類型
                try:
                    df[col] = df[col].astype('string')
                except Exception as e:
                    print(f"Failed to convert column {col} to string: {e}")
            elif data_type == 'float64':
                try:
                    df[col] = df[col].astype('float')
                except Exception as e:
                    print(f"Failed to convert column {col} to float32: {e}")
            elif df[col].dtype == 'int64':
                # 嘗試將列轉換為 int32 類型
                pass
        return df

    
    def get_repair_data(self):
        """
        查詢資料庫中所有表格的名稱、描述、欄位資料型別與前五筆資料。

        返回: str 格式的文字描述，如果發生錯誤則返回 False。
        """
        try:
            # 查詢所有表格的名稱與描述
            result = "[前五筆維修資料]\n"
            # 查詢前五筆資料
            try:
                preview_data = self.table_repo.execute_raw_sql(f"""
                    SELECT * FROM `repair_data` LIMIT 5;
                """)
                result += "[前五筆資料]\n"
                if preview_data.empty:
                    result += "（無資料）\n"
                else:
                    result += preview_data.to_string(index=False)
                    result += "\n"
            except Exception as inner_e:
                result += f"[讀取資料錯誤]：{inner_e}\n"
        except Exception as e:
            logging.info(e)
            return False
        return result
    
    def get_db_schema(self):
        """
        查詢資料庫中所有表格的名稱、描述、欄位資料型別與前五筆資料。

        返回: str 格式的文字描述，如果發生錯誤則返回 False。
        """
        try:
            # 查詢所有表格的名稱與描述
            table_info = self.table_repo.execute_raw_sql("""
                SELECT TABLE_NAME, TABLE_COMMENT
                FROM INFORMATION_SCHEMA.TABLES
                WHERE TABLE_SCHEMA = DATABASE();
            """)

            result = "[數據庫表格與結構]\n"
            for idx, row in table_info.iterrows():
                table_name = row["TABLE_NAME"]
                table_comment = row.get("TABLE_COMMENT", "")
                result += f"\n---\n[表格名稱] {table_name}\n[描述] {table_comment}\n"

                # 查詢欄位名稱與型別
                column_info = self.table_repo.execute_raw_sql(f"""
                    SELECT COLUMN_NAME, DATA_TYPE
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_NAME = '{table_name}' AND TABLE_SCHEMA = DATABASE();
                """)
                result += "[欄位結構]\n"
                for _, col in column_info.iterrows():
                    result += f" - {col['COLUMN_NAME']} ({col['DATA_TYPE']})\n"

                # 查詢前五筆資料
                try:
                    preview_data = self.table_repo.execute_raw_sql(f"""
                        SELECT * FROM `{table_name}` LIMIT 5;
                    """)
                    result += "[前五筆資料]\n"
                    if preview_data.empty:
                        result += "（無資料）\n"
                    else:
                        result += preview_data.to_string(index=False)
                        result += "\n"
                except Exception as inner_e:
                    result += f"[讀取資料錯誤]：{inner_e}\n"

        except Exception as e:
            logging.info(e)
            return False

        return result


    def query_db(self, query_str):
        """
            執行傳入的 SQL 查詢語句，並將結果轉換為與 Arrow 相容的格式（例如可供 Arrow Table 使用）。

            參數:
            --------
            query_str : str
                要執行的 SQL 查詢字串，例如 "SELECT * FROM repair_data"

            回傳:
            --------
            pandas.DataFrame 或 False
                - 查詢成功時回傳處理過的 DataFrame
                - 發生例外時回傳 False，並記錄錯誤訊息到 log
        """
        try:
            # 執行原始 SQL 查詢，並取得結果為 DataFrame
            df = self.table_repo.execute_raw_sql(query_str)
            # 將 DataFrame 轉換為 Arrow 相容格式（通常是型別轉換）
            df = self.make_arrow_compatible(df)
        except Exception as e:
            raise e
        # 回傳查詢結果
        return df




