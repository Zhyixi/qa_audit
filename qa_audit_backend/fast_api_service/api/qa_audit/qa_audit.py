import re, os, sys
sys.path.extend(['.', '..'])
from services.qa_audit import QAService
import pandas as pd
import numpy as np
from fast_api_service.response import setErrorResponse
from fastapi import APIRouter, HTTPException, status
import datetime
import traceback
import logging
from common.utils import get_url_path, send_py_error_msg_to_slack
import datetime
from common.utils import replace_invalid_values, custom_jsonable_encoder
from fast_api_service.api.qa_audit.schemas import CompareSchema
from configs.config import settings, urls
from fastapi import APIRouter, Depends
from dependency_injector.wiring import inject, Provide
from containers import Container
from common.utils import get_url_path, list_all_files, send_py_error_msg_to_slack
logger = logging.getLogger(__name__)  # __name__ = "services.db"

router = APIRouter(prefix="/api/v1/qa_audit", tags=["qa_audit"])


route = get_url_path(url=urls.qpa_compare)
@router.post(route, tags=["qa_audit"], status_code=status.HTTP_200_OK)
@inject
async def qpa_compare(input_para:CompareSchema, qa_service: QAService = Depends(Provide[Container.qa_service])):
    try:
        params = input_para.model_dump()
        response = await qa_service.compare(params)
        return response
    except Exception as e:
        endpoint = route
        traceback_msg = traceback.format_exc()
        send_py_error_msg_to_slack(py_name=endpoint, error_msg=f'{traceback_msg}  \n Input_para = AAAAA')
        responseData = setErrorResponse(500, f'Internal Server Error - {traceback_msg}')
        logger.error(f'error information {responseData}')
        raise HTTPException(status_code=500, detail=responseData)