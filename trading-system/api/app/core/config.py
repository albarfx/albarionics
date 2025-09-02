"""
Configuration settings for the MT5 Trading System API.
Based on Pydantic Settings for environment variable management.
"""

from pydantic_settings import BaseSettings
from typing import List, Optional
import os
from pathlib import Path


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Application
    APP_NAME: str = "MT5 Trading System"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    
    # API Configuration
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8080"
    ]
    
    # Database Configuration
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 25
    DATABASE_MAX_OVERFLOW: int = 50
    DATABASE_POOL_TIMEOUT: int = 20
    DATABASE_POOL_RECYCLE: int = 1800  # 30 minutes
    DATABASE_ECHO: bool = False
    DATABASE_CONNECT_TIMEOUT: int = 10
    DATABASE_COMMAND_TIMEOUT: int = 30
    DATABASE_READ_REPLICAS: Optional[List[str]] = None
    
    # High Availability Configuration
    HA_ENABLED: bool = True
    LOAD_BALANCER_ENABLED: bool = True
    CIRCUIT_BREAKER_ENABLED: bool = True
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_RECOVERY_TIMEOUT: int = 60
    
    # Redis Configuration
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_POOL_SIZE: int = 10
    REDIS_SOCKET_TIMEOUT: int = 5
    REDIS_SOCKET_CONNECT_TIMEOUT: int = 5
    
    # Security Configuration
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Password hashing
    PWD_CONTEXT_SCHEMES: List[str] = ["bcrypt"]
    PWD_CONTEXT_DEPRECATED: str = "auto"
    
    # Trading Configuration
    MAX_POSITION_SIZE: float = 10.0
    MAX_DAILY_LOSS: float = 1000.0
    MAX_DRAWDOWN_PERCENT: float = 5.0
    RISK_CHECK_INTERVAL: int = 5  # seconds
    
    # MT5 Integration
    MT5_TIMEOUT: int = 5000  # milliseconds
    MT5_MAX_RETRIES: int = 3
    MT5_HEARTBEAT_INTERVAL: int = 30  # seconds
    MT5_API_RATE_LIMIT: int = 100  # requests per minute
    
    # Monitoring and Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    LOG_FILE: Optional[str] = None
    
    # Prometheus metrics
    PROMETHEUS_PORT: int = 8001
    METRICS_ENABLED: bool = True
    
    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    # Security Configuration
    ALLOWED_ORIGINS: Optional[str] = None  # Comma-separated list for production
    SECURITY_HEADERS_ENABLED: bool = True
    INPUT_VALIDATION_ENABLED: bool = True
    REQUEST_LOGGING_ENABLED: bool = True
    
    # Session Configuration
    SESSION_EXPIRE_MINUTES: int = 60
    SESSION_CLEANUP_INTERVAL: int = 300  # 5 minutes
    
    # API Key Configuration
    API_KEY_EXPIRE_DAYS: int = 30
    API_KEY_LENGTH: int = 32
    
    # Account Security
    MAX_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 30
    PASSWORD_HISTORY_COUNT: int = 5
    
    # Two-Factor Authentication
    TOTP_ISSUER: str = "MT5 Trading System"
    TOTP_BACKUP_CODES_COUNT: int = 10
    
    # WebSocket Configuration
    WEBSOCKET_HEARTBEAT_INTERVAL: int = 30
    WEBSOCKET_MAX_CONNECTIONS: int = 1000
    
    # File Upload Configuration
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_UPLOAD_EXTENSIONS: List[str] = [".csv", ".json", ".txt"]
    
    # Email Configuration (for notifications)
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True
    
    # Timezone
    TIMEZONE: str = "UTC"
    
    # Testing
    TESTING: bool = False
    TEST_DATABASE_URL: Optional[str] = None
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        
    def get_database_url(self) -> str:
        """Get the appropriate database URL based on environment."""
        if self.TESTING and self.TEST_DATABASE_URL:
            return self.TEST_DATABASE_URL
        return self.DATABASE_URL
    
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.ENVIRONMENT.lower() in ("development", "dev", "local")
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.ENVIRONMENT.lower() in ("production", "prod")
    
    @property
    def is_testing(self) -> bool:
        """Check if running in testing mode."""
        return self.TESTING or self.ENVIRONMENT.lower() in ("testing", "test")


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings


# Environment-specific configurations
def get_cors_origins() -> List[str]:
    """Get CORS origins based on environment."""
    if settings.is_production:
        # In production, only allow specific domains
        return [
            "https://trading.yourdomain.com",
            "https://api.yourdomain.com"
        ]
    else:
        # In development, allow localhost variants
        return settings.CORS_ORIGINS


def get_log_config() -> dict:
    """Get logging configuration based on environment."""
    log_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "format": settings.LOG_FORMAT,
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
            "detailed": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(pathname)s:%(lineno)d - %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": {
            "default": {
                "formatter": "default",
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
            },
        },
        "root": {
            "level": settings.LOG_LEVEL,
            "handlers": ["default"],
        },
        "loggers": {
            "uvicorn": {
                "level": "INFO",
                "handlers": ["default"],
                "propagate": False,
            },
            "uvicorn.error": {
                "level": "INFO",
                "handlers": ["default"],
                "propagate": False,
            },
            "uvicorn.access": {
                "level": "INFO",
                "handlers": ["default"],
                "propagate": False,
            },
            "sqlalchemy.engine": {
                "level": "WARNING" if not settings.DEBUG else "INFO",
                "handlers": ["default"],
                "propagate": False,
            },
        },
    }
    
    # Add file handler if log file is specified
    if settings.LOG_FILE:
        log_config["handlers"]["file"] = {
            "formatter": "detailed",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": settings.LOG_FILE,
            "maxBytes": 10485760,  # 10MB
            "backupCount": 5,
        }
        log_config["root"]["handlers"].append("file")
    
    return log_config
