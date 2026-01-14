# TEST! DI 商業邏輯
"""Services module."""
import sys, os
sys.path.extend(['.', '..'])
from repositories.repositories import MongoRepository
from typing import Any, Dict, Optional

class MongoService:
    def __init__(self, mongo_repo: MongoRepository) -> None:
        self._repository: MongoRepository = mongo_repo

    def insert_many(self, insert_data, collection_name:str="PEFACA_Chat_History"):
        return self._repository.insert_many(data=[insert_data], collection_name=collection_name) # 

    def find_df(self, query:dict, collection_name:str="PEFACA_Chat_History"):
        return self._repository.find_df(query=query, collection_name=collection_name)
    
    def find_list(self, session_id:str, collection_name:str="PEFACA_Chat_History"):
        return self._repository.find_list(query={'session_id':session_id}, collection_name=collection_name)
