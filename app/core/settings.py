from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # Redis settings
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_db: int = Field(default=0, env="REDIS_DB")

    model_config = {
        "env_file": ".env",  
        "extra": "allow"      
    }

settings = Settings()