#!/bin/bash
if [ "$ENV" == "prod" ]; then
    echo "生產環境..."
    cd fast_api_service
    uvicorn main:app --host 0.0.0.0 --port 44000 --reload --reload-exclude "unsloth_compiled_cache/*"
    cd ..
    # sleep infinity
    wait
elif [ "$ENV" == "dev" ]; then
    set -e  # 若任何指令出錯則中止
    echo "🚀 啟動開發環境..."
    # 啟動 Langflow
    echo "📓 啟動 Jupyter Notebook..."
    jupyter lab --allow-root \
        --ip=0.0.0.0 \
        --port=8888 \
        --no-browser \
        --allow-root \
        > .logs/_jupyter_lab.log 2>&1 &

    echo "✅ 所有服務已啟動 (Jupyter:8860)"
    # wait
    sleep infinity
else
    echo "未知環境: $ENV"
fi

echo "All processes are done. Exiting."