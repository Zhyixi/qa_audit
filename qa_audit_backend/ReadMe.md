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
#### pip
python -m pip freeze > python_env/requirements.txt
python -m pip install -r python_env/requirements.txt

### tag container to image
docker commit llm_backend_dev llm_backend:dev
docker commit llm_frontend_dev llm_frontend:dev
docker commit llm_etl_dev llm_etl:dev
### save image to be a local file
docker save -o docker_images/redis.docker redis:7.0.9 
### load image file 
docker load -i docker_images/redis.docker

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
   docker compose --env-file prod.env --tail 1000 logs -f

5. 將container 建立成 images
   docker commit llm_backend_dev llm_backend:latest
   docker commit smt_frontend_dev llm_frontend:latest
# 測試區

#### pip-tools
pip-compile python_env/requirements.in
pip-compile --cache-dir=/app/pip_cache python_env/requirements.in

# rsync
sudo rsync -azxvP mongo_express.docker faca@10.109.35.10:/mnt/hdd/Projects/LLMProjects/docker_images/




apt-get update && apt-get install -y pkg-config libdbus-1-dev
apt-get update --fix-missing && \
apt-get install -y \
    libglib2.0-dev \
    libdbus-1-dev \
    pkg-config \
    build-essential \
    python3-dev
pip uninstall xformers -y
pip install xformers==0.0.25


10028005,Alvinyc_Chen@compal.com,陳永承,"P3,CD,CVC,CTY"
10034016,Ianhy_Chen@compal.com,陳宏義,"P3,CD,CVC,CTY"