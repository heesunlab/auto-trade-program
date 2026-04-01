"""
Upbit exchange implementation using ccxt.
"""
import ccxt
from data.models import OHLCV, Order, Balance
from exchange.base import BaseExchange
from utils.logger import get_logger

logger = get_logger(__name__)


class UpbitExchange(BaseExchange):

    def __init__(self, api_key: str, secret_key: str):
        self.client = ccxt.upbit({
            "apiKey": api_key,
            "secret": secret_key,
        })

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> list[OHLCV]:
        raw = self.client.fetch_ohlcv(symbol, timeframe, limit=limit)
        return [OHLCV(*row) for row in raw]

    def fetch_balance(self) -> Balance:
        raw = self.client.fetch_balance()
        return Balance(
            krw=raw["KRW"]["free"],
            assets={k: v["free"] for k, v in raw.items() if k != "KRW" and v["free"] > 0},
        )

    def fetch_ticker(self, symbol: str) -> dict:
        return self.client.fetch_ticker(symbol)

    def create_market_buy(self, symbol: str, amount_krw: float) -> Order:
        raw = self.client.create_market_buy_order(symbol, None, {"cost": amount_krw})
        return Order.from_ccxt(raw)

    def create_market_sell(self, symbol: str, quantity: float) -> Order:
        raw = self.client.create_market_sell_order(symbol, quantity)
        return Order.from_ccxt(raw)

    def fetch_order(self, order_id: str, symbol: str) -> Order:
        raw = self.client.fetch_order(order_id, symbol)
        return Order.from_ccxt(raw)
