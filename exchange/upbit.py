"""
Upbit exchange implementation using ccxt.

Upbit 특이사항:
- 시장가 매수: 수량(qty)이 아닌 금액(KRW cost)으로 주문
- 심볼 형식: ccxt 표준 "BTC/KRW" 사용 (내부에서 "KRW-BTC" 변환)
- 타임프레임: 1m, 3m, 5m, 15m, 30m, 1h, 4h, 1d, 1w, 1M
"""
import ccxt
from data.models import OHLCV, Order, Balance
from exchange.base import BaseExchange
from utils.logger import get_logger

logger = get_logger(__name__)


class UpbitExchange(BaseExchange):

    def __init__(self, access_key: str, secret_key: str):
        self.client = ccxt.upbit({
            "apiKey": access_key,
            "secret": secret_key,
            "enableRateLimit": True,   # Upbit API 호출 제한 자동 준수
        })

    # ── Public endpoints (API 키 불필요) ──────────────────────────────────────

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> list[OHLCV]:
        raw = self.client.fetch_ohlcv(symbol, timeframe, limit=limit)
        return [OHLCV(*row) for row in raw]

    def fetch_ticker(self, symbol: str) -> dict:
        return self.client.fetch_ticker(symbol)

    # ── Private endpoints (API 키 필요) ───────────────────────────────────────

    def fetch_balance(self) -> Balance:
        raw = self.client.fetch_balance()
        return Balance(
            krw=raw.get("KRW", {}).get("free", 0.0),
            assets={
                k: v["free"]
                for k, v in raw.items()
                if k not in ("KRW", "info", "free", "used", "total", "timestamp", "datetime")
                and isinstance(v, dict)
                and v.get("free", 0) > 0
            },
        )

    def create_market_buy(self, symbol: str, amount_krw: float) -> Order:
        """Upbit 시장가 매수는 KRW 금액으로 주문."""
        raw = self.client.create_market_buy_order(
            symbol,
            amount=None,
            params={"cost": amount_krw},
        )
        logger.info(f"매수 주문 완료: {symbol} | {amount_krw:,} KRW | id={raw['id']}")
        return Order.from_ccxt(raw)

    def create_market_sell(self, symbol: str, quantity: float) -> Order:
        """Upbit 시장가 매도는 코인 수량으로 주문."""
        raw = self.client.create_market_sell_order(symbol, quantity)
        logger.info(f"매도 주문 완료: {symbol} | qty={quantity} | id={raw['id']}")
        return Order.from_ccxt(raw)

    def fetch_order(self, order_id: str, symbol: str) -> Order:
        raw = self.client.fetch_order(order_id, symbol)
        return Order.from_ccxt(raw)
