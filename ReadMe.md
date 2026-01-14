# Frontend
streamlit run main.py
# Backend
cd fast_api_service && uvicorn main:app --host 0.0.0.0 --port 44000 --reload
#### 網路測試
netstat -tulnp | grep 44000
#### 關閉服務
kill <pid>
#### docker  
docker save -o redis.docker redis:7.0.9 
docker load -i redis.docker

#### 測試redis
redis-cli -h cg_api_redis -p 6379 -a 123456 ping
# 顯示以下資訊代表可用
PONG
#### pip-tools
pip-compile python_env/requirements.in
python -m pip freeze > python_env/requirements.txt
python -m pip install -r python_env/requirements.txt

### tag container to image
docker commit llm_backend_dev llm_backend:dev
docker commit llm_frontend_dev llm_frontend:dev
docker commit llm_etl_dev llm_etl:dev
### save image to be a local file
docker save -o docker_images/redis.docker redis:7.0.9 
docker save -o docker_images/mysql.docker mysql:latest
docker save -o docker_images/llm_backend.docker llm_backend:latest
docker save -o docker_images/llm_backend.docker llm_backend:125
docker save -o docker_images/llm_backend125.docker llm_backend:125
docker save -o docker_images/llm_frontend.docker llm_frontend:latest
docker save -o docker_images/llm_etl.docker llm_etl:latest
### load image file 
docker load -i docker_images/redis.docker
docker load -i docker_images/mysql.docker
docker load -i docker_images/llm_backend123.docker
docker load -i docker_images/llm_backend125.docker
docker load -i docker_images/llm_frontend.docker
docker load -i docker_images/llm_etl.docker
# 容器間服務測試
curl http://llm_backend_prod:44000/v1/rag/chat/get_node_info

# docker 網路
docker network ls
# 如何刪除網路
docker network rm <id or name>
# 正式區
1. 啟動
   docker compose --env-file prod.env up -d
   docker compose --env-file dev.env up -d
2. 關閉
   docker compose --env-file prod.env down
   docker compose --env-file dev.env down
3. 重啟
   docker compose --env-file prod.env down && docker compose --env-file prod.env up -d 
4. monitor
   docker compose --env-file prod.env logs -f
5. 將container 建立成 images
   docker commit llm_backend_dev llm_backend:latest
   docker commit smt_frontend_dev llm_frontend:latest
# 測試區




