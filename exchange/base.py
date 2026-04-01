"""
Abstract base class for exchange integrations.
"""
from abc import ABC, abstractmethod
from typing import Optional
from data.models import OHLCV, Order, Balance


class BaseExchange(ABC):

    @abstractmethod
    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> list[OHLCV]:
        """Fetch candlestick data."""

    @abstractmethod
    def fetch_balance(self) -> Balance:
        """Fetch account balance."""

    @abstractmethod
    def fetch_ticker(self, symbol: str) -> dict:
        """Fetch current ticker price."""

    @abstractmethod
    def create_market_buy(self, symbol: str, amount_krw: float) -> Order:
        """Place a market buy order."""

    @abstractmethod
    def create_market_sell(self, symbol: str, quantity: float) -> Order:
        """Place a market sell order."""

    @abstractmethod
    def fetch_order(self, order_id: str, symbol: str) -> Order:
        """Fetch order status by ID."""
