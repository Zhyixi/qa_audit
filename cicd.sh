#!/bin/bash
set -x  # 开启调试模式
docker commit smt_backend_prod smt_backend:latest
docker commit smt_etl_prod smt_etl:latest
docker commit smt_frontend_prod smt_frontend:latest
docker save -o /mnt/hdd/Projects/docker_images/smt_backend.docker smt_backend:latest
docker save -o /mnt/hdd/Projects/docker_images/smt_etl.docker smt_etl:latest
docker save -o /mnt/hdd/Projects/docker_images/smt_frontend.docker smt_frontend:latest


set +x  # 关闭调试模式
