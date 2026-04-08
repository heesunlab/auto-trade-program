"""
Core data models.
"""
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class OHLCV:
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def dt(self) -> datetime:
        return datetime.fromtimestamp(self.timestamp / 1000)


@dataclass
class Balance:
    krw: float
    assets: dict[str, float] = field(default_factory=dict)


@dataclass
class Order:
    id: str
    symbol: str
    side: str          # "buy" | "sell"
    status: str        # "open" | "closed" | "canceled"
    price: Optional[float]
    amount: float
    filled: float
    timestamp: int

    @classmethod
    def from_ccxt(cls, raw: dict) -> "Order":
        return cls(
            id=raw["id"],
            symbol=raw["symbol"],
            side=raw["side"],
            status=raw["status"],
            price=raw.get("price"),
            amount=raw["amount"],
            filled=raw["filled"],
            timestamp=raw["timestamp"],
        )


@dataclass
class Position:
    symbol: str
    entry_price: float
    quantity: float
    stop_loss: float
    take_profit: float
    opened_at: datetime = field(default_factory=datetime.now)
    highest_price: float = 0.0

    def __post_init__(self):
        if self.highest_price == 0.0:
            self.highest_price = self.entry_price
