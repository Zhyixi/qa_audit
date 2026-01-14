import sys
sys.path.extend(['.', '..'])
from fastapi import FastAPI
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from common.log import init_logging
import httpx
import signal, asyncio
import threading
import logging, json
import pandas as pd
import time, os
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
import os
import datetime
from containers import Container
import warnings
warnings.simplefilter("always", ResourceWarning)
pd.set_option('display.max_rows', None)
pd.set_option('display.max_columns', None)
init_logging(f'faca_api')
## Swagger 文件設定
tags_metadata = [
    {
        "name": "pefaca_api",
        "description": "與 PEFACA 相關的查詢與操作 API。",
    }
]

container = Container()
container.wire(modules=["fast_api_service.api.qa_audit.qa_audit"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    # import upload_emp
    # upload_emp.update(table_name = "FACA_Employees", table_manager=container.table_manager_repository())
    logging.info("API initialize...")
    yield
    
app = FastAPI(
    title="FACA RAG",
    summary="FACA RAG system",
    version="1.0.0",
    openapi_tags=tags_metadata,
    lifespan=lifespan
)
app.container = container
# TEST! 正確掛載靜態資源目錄
from fastapi.staticfiles import StaticFiles
# 自訂靜態資源處理
@app.get("/static/{file_path:path}")
async def serve_static(file_path: str, request: Request):
    file_full_path = f"/{file_path}"
    print(file_full_path)
    if os.path.exists(file_full_path):
        logging.info(f"acess file: {file_full_path}")
        return FileResponse(file_full_path)
    else:
        return {"error": "File not found"}


from fast_api_service.api.common_api import common_api
from fast_api_service.api.qa_audit import qa_audit

app.include_router(common_api.router)
app.include_router(qa_audit.router)

# 設置允許的源
origins = ["http://localhost:4200", "http://127.0.0.1:4200", "*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def signal_handler(sig, frame):
    print("Caught signal:", sig)
    print("Cleaning up resources...")
    loop = asyncio.get_event_loop()
    loop.stop()
    sys.exit(0)

# 確保信號處理僅在主線程中設置
if threading.current_thread() is threading.main_thread():
    signal.signal(signal.SIGINT, signal_handler)

# for unit test
async def get_client():
    async with httpx.AsyncClient() as client:
        yield client

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=44000,
        access_log=True,
        log_config=None  # ✅ 關閉內建的 logging 設定
    )
