import os, sys
sys.path.extend(['.', '..'])
from typing import List
from common.utils import get_url_path
from fastapi import APIRouter, Depends, HTTPException, status
import traceback  # 導入 traceback 模組，用於捕獲和格式化異常堆棧信息
import logging  # 導入 logging 模組，用於記錄日誌
from configs.config import settings, urls

router = APIRouter(prefix="/api/v1/common",tags=["common"])

route = get_url_path(url=urls.check_backend)
@router.get(route, status_code=status.HTTP_200_OK)
async def check_backend():
    endpoint = route
    try:
        return {"status": "Backend is ready to accept requests", "code": 200}
    except Exception as e:
        traceback_msg = traceback.format_exc()
        response_data = {"code": 500, "message": f"Internal Server Error - {traceback_msg}"}
        logging.error(f'Error in {endpoint}: {response_data}')
        raise HTTPException(status_code=500, detail=response_data)
