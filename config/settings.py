"""
Global configuration settings.
Loads from .env file (never committed) or shell environment variables.
"""
import os
import sys
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()  # .env → os.environ (no-op if file absent)


@dataclass
class ExchangeConfig:
    access_key: str = field(default_factory=lambda: os.getenv("UPBIT_ACCESS_KEY", ""))
    secret_key: str  = field(default_factory=lambda: os.getenv("UPBIT_SECRET_KEY", ""))


@dataclass
class TradingConfig:
    symbol: str            = field(default_factory=lambda: os.getenv("SYMBOL", "BTC/KRW"))
    timeframe: str         = field(default_factory=lambda: os.getenv("TIMEFRAME", "1h"))
    trade_amount_krw: float = field(default_factory=lambda: float(os.getenv("TRADE_AMOUNT_KRW", "100000")))
    max_open_trades: int   = field(default_factory=lambda: int(os.getenv("MAX_OPEN_TRADES", "3")))
    dry_run: bool          = field(default_factory=lambda: os.getenv("DRY_RUN", "true").lower() == "true")


@dataclass
class RiskConfig:
    stop_loss_pct: float   = field(default_factory=lambda: float(os.getenv("STOP_LOSS_PCT", "0.02")))
    take_profit_pct: float = field(default_factory=lambda: float(os.getenv("TAKE_PROFIT_PCT", "0.04")))
    max_drawdown_pct: float = field(default_factory=lambda: float(os.getenv("MAX_DRAWDOWN_PCT", "0.10")))


@dataclass
class DatabaseConfig:
    host:     str = field(default_factory=lambda: os.getenv("DB_HOST", "localhost"))
    port:     int = field(default_factory=lambda: int(os.getenv("DB_PORT", "3306")))
    user:     str = field(default_factory=lambda: os.getenv("DB_USER", "root"))
    password: str = field(default_factory=lambda: os.getenv("DB_PASSWORD", ""))
    name:     str = field(default_factory=lambda: os.getenv("DB_NAME", "auto_trader"))

    @property
    def enabled(self) -> bool:
        return bool(self.host and self.name)


@dataclass
class AppConfig:
    exchange: ExchangeConfig  = field(default_factory=ExchangeConfig)
    trading:  TradingConfig   = field(default_factory=TradingConfig)
    risk:     RiskConfig      = field(default_factory=RiskConfig)
    database: DatabaseConfig  = field(default_factory=DatabaseConfig)
    log_level: str            = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    def validate(self) -> None:
        """
        실거래 모드일 때 API 키가 없으면 즉시 종료.
        DRY RUN 모드에서는 키 없이도 실행 가능.
        """
        if not self.trading.dry_run:
            missing = []
            if not self.exchange.access_key:
                missing.append("UPBIT_ACCESS_KEY")
            if not self.exchange.secret_key:
                missing.append("UPBIT_SECRET_KEY")
            if missing:
                print(
                    f"[ERROR] 실거래 모드에서 API 키가 설정되지 않았습니다: {', '.join(missing)}\n"
                    "  1. .env 파일에 키를 입력하거나\n"
                    "  2. DRY_RUN=true 로 설정하여 시뮬레이션 모드로 실행하세요.",
                    file=sys.stderr,
                )
                sys.exit(1)


config = AppConfig()
