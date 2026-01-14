# coding: utf-8
"""
Created on Wed Apr 19 16:13:14 2023

@author: Sean Chang
"""
import os
import sys
from typing import List, Dict
import pandas as pd
from pymongo import MongoClient

sys.path.extend(['.', '..'])


class MongoDBClient:
    def __init__(self, connection_string: str, default_database: str = "LLM"):
        """
        初始化 MongoDB 客戶端
        """
        self.client = MongoClient(connection_string)  # 初始化連線池
        self.default_database = default_database  # 預設資料庫名稱

    def get_collection(self, collection_name: str, database_name: str=None):
        """
        動態選擇資料庫和集合
        """
        database_name = database_name or self.default_database  # 使用默認資料庫
        database = self.client[database_name]
        collection = database[collection_name]
        return collection

    def find_list(self, collection_name: str, query: Dict, database_name: str = None):
        """
        查詢集合中的數據，返回列表
        """
        collection = self.get_collection(collection_name, database_name)
        return list(collection.find(query))

    def find_df(self, collection_name: str, query: Dict, database_name: str = None):
        """
        查詢集合中的數據，返回 DataFrame
        """
        collection = self.get_collection(collection_name, database_name)
        result = list(collection.find(query))
        df = pd.DataFrame(result)
        return df

    def insert_one(self, collection_name: str, document: Dict, database_name: str = None):
        """
        向集合中插入單條數據
        """
        collection = self.get_collection(collection_name, database_name)
        return collection.insert_one(document)

    def insert_many(self, collection_name: str, data: List[Dict], database_name: str = None):
        """
        向集合中插入多條數據
        """
        collection = self.get_collection(collection_name, database_name)
        return collection.insert_many(data)

    def insert_df(self, collection_name: str, df: pd.DataFrame, database_name: str = None):
        """
        插入 DataFrame 到集合
        """
        try:
            data = df.to_dict('records')  # 將 DataFrame 轉為字典列表
            self.insert_many(collection_name, data, database_name)
            return True
        except Exception as e:
            print(f"插入 DataFrame 時發生錯誤: {e}")
            return False

    def delete_many(self, collection_name: str, query: Dict, database_name: str = None):
        """
        刪除集合中的多條數據
        """
        collection = self.get_collection(collection_name, database_name)
        return collection.delete_many(query)
