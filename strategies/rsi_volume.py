"""
RSI + Volume strategy.
"""
from data.models import OHLCV
from strategies.base import BaseStrategy, Signal


class RSIVolumeStrategy(BaseStrategy):
    name = "rsi_volume"

    MIN_CANDLES = 73

    def __init__(self, rsi_period: int = 14, sma_short: int = 24, sma_long: int = 72,
                 volume_lookback: int = 20, max_consecutive_bear: int = 5,
                 rsi_threshold: float = 35.0, price_range_pct: float = 1.20):
        self.rsi_period = rsi_period
        self.sma_short = sma_short
        self.sma_long = sma_long
        self.volume_lookback = volume_lookback
        self.max_consecutive_bear = max_consecutive_bear
        self.rsi_threshold = rsi_threshold
        self.price_range_pct = price_range_pct

    def analyze(self, candles: list[OHLCV]) -> dict:
        """모든 조건 값을 계산해 dict로 반환. DB 저장·로깅에 활용."""
        if len(candles) < self.MIN_CANDLES:
            return {"signal": Signal.HOLD.value}

        current  = candles[-1]
        prev     = candles[-2]
        closes   = [c.close for c in candles]
        avg_vol  = sum(c.volume for c in candles[-self.volume_lookback - 1:-1]) / self.volume_lookback
        sma24    = sum(closes[-self.sma_short:]) / self.sma_short
        sma72    = sum(closes[-self.sma_long:]) / self.sma_long
        rsi      = self._rsi(candles)

        consecutive_bear = 0
        for c in reversed(candles[:-1]):
            if c.close < c.open:
                consecutive_bear += 1
            else:
                break

        cond_price      = current.close <= prev.low * self.price_range_pct
        cond_rsi        = rsi < self.rsi_threshold
        cond_volume     = current.volume > avg_vol
        cond_prev_bull  = prev.close > prev.open
        cond_sma_trend  = sma24 > sma72
        cond_bear_streak = consecutive_bear < self.max_consecutive_bear

        signal = Signal.BUY if sum([
            cond_price, cond_rsi, cond_volume,
            cond_prev_bull, cond_sma_trend, cond_bear_streak,
        ]) >= 5 else Signal.HOLD

        return {
            "signal":           signal.value,
            "current_price":    current.close,
            "prev_low":         prev.low,
            "rsi":              round(rsi, 2),
            "sma24":            round(sma24, 4),
            "sma72":            round(sma72, 4),
            "current_volume":   current.volume,
            "avg_volume":       round(avg_vol, 4),
            "consecutive_bear": consecutive_bear,
            "prev_candle_bull": cond_prev_bull,
            "cond_price":       cond_price,
            "cond_rsi":         cond_rsi,
            "cond_volume":      cond_volume,
            "cond_prev_bull":   cond_prev_bull,
            "cond_sma_trend":   cond_sma_trend,
            "cond_bear_streak": cond_bear_streak,
        }

    def generate_signal(self, candles: list[OHLCV]) -> Signal:
        return Signal(self.analyze(candles)["signal"])

    def _rsi(self, candles: list[OHLCV]) -> float:
        closes = [c.close for c in candles[-(self.rsi_period + 1):]]
        gains, losses = [], []
        for i in range(1, len(closes)):
            delta = closes[i] - closes[i - 1]
            gains.append(max(delta, 0.0))
            losses.append(max(-delta, 0.0))

        avg_gain = sum(gains) / self.rsi_period
        avg_loss = sum(losses) / self.rsi_period

        # Wilder's smoothing over remaining candles
        full_closes = [c.close for c in candles]
        start_idx = len(full_closes) - self.rsi_period - 1
        for i in range(start_idx + self.rsi_period, len(full_closes) - 1):
            delta = full_closes[i + 1] - full_closes[i]
            gain = max(delta, 0.0)
            loss = max(-delta, 0.0)
            avg_gain = (avg_gain * (self.rsi_period - 1) + gain) / self.rsi_period
            avg_loss = (avg_loss * (self.rsi_period - 1) + loss) / self.rsi_period

        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100.0 - (100.0 / (1.0 + rs))
