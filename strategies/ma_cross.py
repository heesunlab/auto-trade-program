"""
Simple Moving Average Crossover strategy.
BUY  when short MA crosses above long MA.
SELL when short MA crosses below long MA.
"""
from data.models import OHLCV
from strategies.base import BaseStrategy, Signal


class MACrossStrategy(BaseStrategy):
    name = "ma_cross"

    def __init__(self, short_period: int = 9, long_period: int = 21):
        self.short_period = short_period
        self.long_period = long_period

    def _sma(self, closes: list[float], period: int) -> float:
        return sum(closes[-period:]) / period

    def generate_signal(self, candles: list[OHLCV]) -> Signal:
        if len(candles) < self.long_period + 1:
            return Signal.HOLD

        closes = [c.close for c in candles]

        short_prev = self._sma(closes[:-1], self.short_period)
        long_prev  = self._sma(closes[:-1], self.long_period)
        short_curr = self._sma(closes, self.short_period)
        long_curr  = self._sma(closes, self.long_period)

        if short_prev <= long_prev and short_curr > long_curr:
            return Signal.BUY
        if short_prev >= long_prev and short_curr < long_curr:
            return Signal.SELL
        return Signal.HOLD
