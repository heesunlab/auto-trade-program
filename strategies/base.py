"""
Abstract base class for trading strategies.
"""
from abc import ABC, abstractmethod
from enum import Enum
from data.models import OHLCV


class Signal(Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


class BaseStrategy(ABC):
    name: str = "base"

    @abstractmethod
    def generate_signal(self, candles: list[OHLCV]) -> Signal:
        """Analyze candles and return a trading signal."""
