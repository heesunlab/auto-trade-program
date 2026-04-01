"""
Main trading engine. Orchestrates the trading loop.
"""
from config.settings import AppConfig
from exchange.base import BaseExchange
from strategies.base import BaseStrategy, Signal
from risk.manager import RiskManager
from data.models import Position
from utils.logger import get_logger

logger = get_logger(__name__)


class Trader:

    def __init__(self, cfg: AppConfig, exchange: BaseExchange, strategy: BaseStrategy):
        self.cfg = cfg
        self.exchange = exchange
        self.strategy = strategy
        self.risk = RiskManager(cfg.risk)
        self.position: Position | None = None
        self.initial_balance: float | None = None

    def run_once(self):
        """Execute one trading cycle."""
        symbol = self.cfg.trading.symbol
        timeframe = self.cfg.trading.timeframe

        # 1. Fetch market data
        candles = self.exchange.fetch_ohlcv(symbol, timeframe)
        ticker = self.exchange.fetch_ticker(symbol)
        current_price = ticker["last"]

        # 2. Check risk on open position
        if self.position:
            if self.risk.should_stop_loss(self.position, current_price):
                self._close_position(symbol, reason="stop_loss")
                return
            if self.risk.should_take_profit(self.position, current_price):
                self._close_position(symbol, reason="take_profit")
                return

        # 3. Generate signal
        signal = self.strategy.generate_signal(candles)
        logger.info(f"[{symbol}] price={current_price:,.0f}  signal={signal.value}")

        # 4. Execute signal
        if signal == Signal.BUY and not self.position:
            self._open_position(symbol, current_price)
        elif signal == Signal.SELL and self.position:
            self._close_position(symbol, reason="signal")

    def _open_position(self, symbol: str, price: float):
        amount = self.cfg.trading.trade_amount_krw
        if self.cfg.trading.dry_run:
            logger.info(f"[DRY RUN] BUY {symbol} | amount={amount:,} KRW @ {price:,.0f}")
            quantity = amount / price
        else:
            order = self.exchange.create_market_buy(symbol, amount)
            quantity = order.filled
            price = order.price or price

        self.position = Position(
            symbol=symbol,
            entry_price=price,
            quantity=quantity,
            stop_loss=self.risk.calculate_stop_loss(price),
            take_profit=self.risk.calculate_take_profit(price),
        )
        logger.info(f"Position opened: {self.position}")

    def _close_position(self, symbol: str, reason: str):
        if not self.position:
            return
        if self.cfg.trading.dry_run:
            logger.info(f"[DRY RUN] SELL {symbol} | qty={self.position.quantity:.6f}  reason={reason}")
        else:
            self.exchange.create_market_sell(symbol, self.position.quantity)

        self.position = None
        logger.info(f"Position closed. reason={reason}")
