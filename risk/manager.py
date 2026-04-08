"""
Risk management: exit conditions, trailing stop, daily risk limits.
"""
from datetime import datetime, date
from data.models import Position
from utils.logger import get_logger

logger = get_logger(__name__)

TAKE_PROFIT_PCT = 0.015
STOP_LOSS_PCT = -0.015
TRAILING_STOP_PCT = 0.99
TIME_EXIT_MINUTES = 30
TIME_EXIT_MIN_PNL = 0.005
DAILY_STOP_LIMIT = 3
DAILY_LOSS_LIMIT = -0.05


class RiskManager:

    def __init__(self):
        self.daily_stop_count: int = 0
        self.daily_loss_pct: float = 0.0
        self._last_reset_date: date = datetime.now().date()

    def reset_daily_if_needed(self):
        today = datetime.now().date()
        if today != self._last_reset_date:
            self.daily_stop_count = 0
            self.daily_loss_pct = 0.0
            self._last_reset_date = today
            logger.info("Daily risk counters reset.")

    @property
    def is_halted(self) -> bool:
        return self.daily_stop_count >= DAILY_STOP_LIMIT or self.daily_loss_pct <= DAILY_LOSS_LIMIT

    def check_exit(self, position: Position, current_price: float) -> tuple[bool, str]:
        # Update highest price
        if current_price > position.highest_price:
            position.highest_price = current_price

        pnl_pct = (current_price - position.entry_price) / position.entry_price

        # 1. Take profit
        if pnl_pct >= TAKE_PROFIT_PCT:
            logger.info(f"Take-profit triggered for {position.symbol}: pnl={pnl_pct:.2%}")
            return True, "take_profit"

        # 2. Stop loss
        if pnl_pct <= STOP_LOSS_PCT:
            logger.warning(f"Stop-loss triggered for {position.symbol}: pnl={pnl_pct:.2%}")
            return True, "stop_loss"

        # 3. Trailing stop
        if current_price <= position.highest_price * TRAILING_STOP_PCT:
            logger.warning(
                f"Trailing-stop triggered for {position.symbol}: "
                f"price={current_price} highest={position.highest_price}"
            )
            return True, "trailing_stop"

        # 4. Time exit
        elapsed_minutes = (datetime.now() - position.opened_at).total_seconds() / 60
        if elapsed_minutes >= TIME_EXIT_MINUTES and pnl_pct < TIME_EXIT_MIN_PNL:
            logger.info(
                f"Time-exit triggered for {position.symbol}: "
                f"elapsed={elapsed_minutes:.1f}m pnl={pnl_pct:.2%}"
            )
            return True, "time_exit"

        return False, ""

    def record_exit(self, reason: str, pnl_pct: float):
        if reason in ("stop_loss", "trailing_stop"):
            self.daily_stop_count += 1
        self.daily_loss_pct += pnl_pct
        logger.info(
            f"Exit recorded: reason={reason} pnl={pnl_pct:.2%} "
            f"daily_stops={self.daily_stop_count} daily_loss={self.daily_loss_pct:.2%}"
        )
        if self.is_halted:
            logger.error(
                f"Trading halted: daily_stops={self.daily_stop_count} "
                f"daily_loss={self.daily_loss_pct:.2%}"
            )
