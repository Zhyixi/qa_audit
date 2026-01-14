import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr, Field, computed_field

# 1. 定義環境列舉
class AppEnvironment:
    DEV = "dev"
    TEST = "test"
    PROD = "prod"

# 2. 取得當前環境
APP_ENV = os.getenv("ENV", AppEnvironment.DEV)
pass
class Settings(BaseSettings):
    # --- 系統基礎設定 ---
    app_env: str = APP_ENV
    
    # 這裡設定預設值，如果不給會報錯
    log_path: str = "./logs" 

    # --- API & Backend ---
    BACKEND_IP: str = "127.0.0.1"
    BACKEND_PORT:int =54012
    
    backend_cache_days: int = 7
    backend_version: str = "1.0.0"
    
    # --- Auth ---
    login_enable: bool = True

    # --- Frontend ---
    frontend_show_pic: bool = True
    frontend_cache_days: int = 30

    # --- Database: MySQL ---
    mysql_ip: str
    mysql_port: int = 3306
    mysql_user: str
    mysql_password: SecretStr = Field(...) # 機密
    mysql_name: str

    # 使用 computed_field 動態生成 URL (解決之前的 f-string 問題)
    @computed_field
    @property
    def mysql_url(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password.get_secret_value()}"
            f"@{self.mysql_ip}:{self.mysql_port}/{self.mysql_name}"
        )

    # --- Database: Mongo ---
    mongo_ip: str
    mongo_port: int = 27017
    mongo_user: str
    mongo_password: SecretStr = Field(...)

    @computed_field
    @property
    def mongo_uri(self) -> str:
        return (
            f"mongodb://{self.mongo_user}:{self.mongo_password.get_secret_value()}"
            f"@{self.mongo_ip}:{self.mongo_port}"
        )

    # --- Middleware: RabbitMQ ---
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    queue_name: str = "task_queue"

    # --- Middleware: Redis ---
    redis_ip: str = "localhost"

    # --- Middleware: ElasticSearch ---
    es_ip: str = "localhost"
    es_port: int = 9200

    # --- AI / LLM ---
    ollama_ip: str = "localhost"
    ollama_port: int = 11434
    
    qdrant_ip: str = "localhost"
    qdrant_port: int = 6333
    
    API_KEY: SecretStr = Field(default=SecretStr("sk-xxxx")) # 預設假值或必填
    
    S_URL_OTHERS:str = "xxxxx"
    S_URL_PROD_ERROR:str = "xxxxx"
    
    
    hf_token: SecretStr | None = None
    time_out_second: int = 60

    # --- 設定 Pydantic 行為 ---
    model_config = SettingsConfigDict(
        # 根據 APP_ENV 讀取對應檔案 (.env.dev, .env.prod)
        env_file=f"{APP_ENV}.env",
        env_file_encoding="utf-8",
        # 大小寫不敏感 (程式寫 mysql_ip，環境變數可設 MYSQL_IP)
        case_sensitive=False,
        # 允許 .env 檔中有額外變數而不報錯
        extra="ignore"
    )

# 初始化設定實例
settings = Settings()
pass
# --- URL 產生器 (重構 agent_url 類別) ---
# 既然這些 URL 依賴 settings，建議直接寫成函式或依賴 settings 的屬性，而不是獨立 Class
# 這樣可以確保它拿到最新的 settings 值

class ServiceUrls:
    def __init__(self, settings: Settings):
        base = f"http://{settings.BACKEND_IP}:{settings.BACKEND_PORT}"
        self.check_backend = f"{base}/check_backend"
        self.sim_compare = f"{base}/sim_compare"

# 初始化 URL 物件
urls = ServiceUrls(settings)

# --- 測試與驗證 ---
if __name__ == "__main__":
    print(f"Current Env: {settings.app_env}")
    # 注意：SecretStr 不會直接印出明文，需用 .get_secret_value()
    print(f"DB URL: {settings.mysql_url}") 
    print(f"Chat API: {urls.chat}")