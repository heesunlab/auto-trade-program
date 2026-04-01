"""
Global configuration settings.
Loads from environment variables or .env file.
"""
import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class ExchangeConfig:
    name: str = os.getenv("EXCHANGE", "upbit")
    api_key: str = os.getenv("API_KEY", "")
    secret_key: str = os.getenv("SECRET_KEY", "")


@dataclass
class TradingConfig:
    symbol: str = os.getenv("SYMBOL", "BTC/KRW")
    timeframe: str = os.getenv("TIMEFRAME", "1h")
    trade_amount_krw: float = float(os.getenv("TRADE_AMOUNT_KRW", "100000"))
    max_open_trades: int = int(os.getenv("MAX_OPEN_TRADES", "3"))
    dry_run: bool = os.getenv("DRY_RUN", "true").lower() == "true"


@dataclass
class RiskConfig:
    stop_loss_pct: float = float(os.getenv("STOP_LOSS_PCT", "0.02"))   # 2%
    take_profit_pct: float = float(os.getenv("TAKE_PROFIT_PCT", "0.04"))  # 4%
    max_drawdown_pct: float = float(os.getenv("MAX_DRAWDOWN_PCT", "0.10"))  # 10%


@dataclass
class AppConfig:
    exchange: ExchangeConfig = field(default_factory=ExchangeConfig)
    trading: TradingConfig = field(default_factory=TradingConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


config = AppConfig()
