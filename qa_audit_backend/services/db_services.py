"""Services module."""
import datetime
import os, sys, re
sys.path.extend(['.', '..'])
from repositories.repositories import TableManagerRepository
import logging
from aws_agent.utils import make_arrow_compatible



class DBService():
    def __init__(self, table_repo:TableManagerRepository):
        super().__init__()
        self.table_repo = table_repo
    
    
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
            df = make_arrow_compatible(df)
        except Exception as e:
            raise e
        # 回傳查詢結果
        return df




