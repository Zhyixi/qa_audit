"""Containers module."""
import sys
sys.path.extend(['.','..'])
from services.db_services import DBService
from services.services import  MongoService
from database.database import Database
from repositories.repositories import TableManagerRepository, MongoRepository, ElasticsearchManagerRepository
from pymongo import MongoClient
from urllib.parse import quote_plus
from dependency_injector import containers, providers
from vllm_client import vllm_general_model
import requests, logging
from langchain_ollama import ChatOllama
from configs.config import settings
from elasticsearch import AsyncElasticsearch
from langchain_openai import ChatOpenAI
from services.qa_audit import QAService
class Container(containers.DeclarativeContainer): # 定義宣告式容器
    # 註冊需要注入依賴的模組
    wiring_config = containers.WiringConfiguration(modules=[])
    
    ollama_gpt_oss_llm = providers.Singleton(ChatOllama,
        model='gpt-oss:120b',
        temperature=0,
        num_ctx=8192,                # 擴大上下文窗口 (預設 2048 通常不夠用)
        num_predict=-1,              # -1 代表無限生成，避免回答被截斷
        keep_alive="5m",             # 模型在記憶體保留 5 分鐘，避免頻繁載入
        validate_model_on_init=True, # 初始化時檢查模型是否存在，避免 Runtime 錯誤
        top_k=40,                    # 標準採樣設定
        top_p=0.1,
        reasoning=True,
        base_url='http://10.110.209.15:11434')
    
    vllm_sql_llm = providers.Singleton(vllm_general_model,
                                       api_key = "not-needed",
                                        base_url = "http://10.129.128.71:8080/v1",
                                        model_id="huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5")
    
    vllm_general_llm = providers.Singleton(vllm_general_model,
                                       api_key = "not-needed",
                                        base_url = "http://10.129.128.71:8080/v1",
                                        model_id="huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5")
    
    vllm_langchain_general_llm = providers.Singleton(ChatOpenAI,
        model="huggingface/hub/models--Qwen--Qwen3-8B/snapshots/9c925d64d72725edaf899c6cb9c377fd0709d9c5",
        temperature=0,
        max_tokens=512,
        timeout=None,
        max_retries=2,
        api_key="EMPTY",
        base_url="http://10.129.128.71:8080/v1")
    pass
    
    pass
    es_client = providers.Singleton(AsyncElasticsearch,
                                    hosts=[f"http://{settings.es_ip}:{settings.es_port}"],
                                    basic_auth=("elastic", "123456789"))
    es_manager_repository = providers.Singleton(
        ElasticsearchManagerRepository,
        es_client=es_client)
    
    qa_service = providers.Factory(QAService, es_manager_repository)