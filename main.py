"""
Entry point. Runs the trading loop on a schedule.
"""
import time
import schedule
from config.settings import config
from exchange.upbit import UpbitExchange
from strategies.rsi_volume import RSIVolumeStrategy
from core.trader import Trader
from utils.logger import get_logger

logger = get_logger(__name__)


def build_trader() -> Trader:
    exchange = UpbitExchange(
        access_key=config.exchange.access_key,
        secret_key=config.exchange.secret_key,
    )
    strategy = RSIVolumeStrategy()
    return Trader(config, exchange, strategy)


def main():
    config.validate()  # 실거래 모드 시 API 키 누락 체크
    logger.info("=== Auto Trader Starting ===")
    logger.info(f"Symbol: {config.trading.symbol}  Timeframe: {config.trading.timeframe}")
    logger.info(f"Dry run: {config.trading.dry_run}")

    trader = build_trader()

    # Run once immediately, then on schedule
    trader.run_once()
    schedule.every(1).minutes.do(trader.run_once)
    schedule.every(30).seconds.do(trader.log_positions)

    while True:
        schedule.run_pending()
        time.sleep(5)


if __name__ == "__main__":
    main()
