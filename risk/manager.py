"""
Risk management: stop-loss, take-profit, drawdown guard.
"""
from data.models import Position
from config.settings import RiskConfig
from utils.logger import get_logger

logger = get_logger(__name__)


class RiskManager:

    def __init__(self, cfg: RiskConfig):
        self.cfg = cfg

    def calculate_stop_loss(self, entry_price: float) -> float:
        return entry_price * (1 - self.cfg.stop_loss_pct)

    def calculate_take_profit(self, entry_price: float) -> float:
        return entry_price * (1 + self.cfg.take_profit_pct)

    def should_stop_loss(self, position: Position, current_price: float) -> bool:
        triggered = current_price <= position.stop_loss
        if triggered:
            logger.warning(f"Stop-loss triggered for {position.symbol} at {current_price}")
        return triggered

    def should_take_profit(self, position: Position, current_price: float) -> bool:
        triggered = current_price >= position.take_profit
        if triggered:
            logger.info(f"Take-profit triggered for {position.symbol} at {current_price}")
        return triggered

    def check_drawdown(self, initial_balance: float, current_balance: float) -> bool:
        """Returns True if max drawdown exceeded (trading should halt)."""
        drawdown = (initial_balance - current_balance) / initial_balance
        if drawdown >= self.cfg.max_drawdown_pct:
            logger.error(f"Max drawdown reached: {drawdown:.1%}. Halting.")
            return True
        return False
