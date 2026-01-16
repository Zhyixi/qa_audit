
# 執行方式

export ENV=pro && cd fast_api_service && uvicorn main:app --host 0.0.0.0 --port 44000 --reload


# 文檔
Swagger UI（互動式 API 文檔）: http://127.0.0.1:44000/docs
ReDoc（另一種文檔格式）: http://127.0.0.1:44000/redoc
# 資料庫測試
mysql -h 172.17.0.1 -P 3306 -u root -p123456 CompalGenie
telnet 172.17.0.1 3307
# 環境
python -m pip install -r python_env/requirements.txt
python -m pip freeze > python_env/requirements.txt
#  
docker compose up -d
docker exec -it cg_api_env bash
docker logs cg_api_env -f