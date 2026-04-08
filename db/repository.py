"""
각 테이블에 대한 저장/수정 함수 모음.
모든 함수는 DB 오류 시 None/False를 반환하고 거래 흐름을 중단하지 않는다.
"""
from datetime import date, datetime
from typing import Optional

from db.connection import db_cursor
from utils.logger import get_logger

logger = get_logger(__name__)


# ── orders ────────────────────────────────────────────────────────────────────

def save_order(
    exchange_order_id: str,
    symbol: str,
    side: str,
    price: float,
    quantity: float,
    amount_krw: float,
    fee_krw: float = 0.0,
    reason: str = "",
    position_id: Optional[int] = None,
    executed_at: Optional[datetime] = None,
) -> Optional[int]:
    """주문을 orders 테이블에 저장. 삽입된 id 반환."""
    sql = """
        INSERT INTO orders
            (exchange_order_id, symbol, side, price, quantity, amount_krw,
             fee_krw, reason, position_id, executed_at)
        VALUES
            (%(exchange_order_id)s, %(symbol)s, %(side)s, %(price)s, %(quantity)s,
             %(amount_krw)s, %(fee_krw)s, %(reason)s, %(position_id)s, %(executed_at)s)
        ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)
    """
    with db_cursor() as cur:
        if cur is None:
            return None
        cur.execute(sql, {
            "exchange_order_id": exchange_order_id,
            "symbol": symbol,
            "side": side,
            "price": price,
            "quantity": quantity,
            "amount_krw": amount_krw,
            "fee_krw": fee_krw,
            "reason": reason,
            "position_id": position_id,
            "executed_at": executed_at or datetime.now(),
        })
        row_id = cur.lastrowid
        logger.info(f"[DB] orders 저장 완료 id={row_id} side={side} symbol={symbol}")
        return row_id


# ── positions ─────────────────────────────────────────────────────────────────

def open_position(
    symbol: str,
    entry_price: float,
    quantity: float,
    entry_amount_krw: float,
    stop_loss: float,
    take_profit: float,
    opened_at: Optional[datetime] = None,
) -> Optional[int]:
    """포지션 진입 시 positions 테이블에 삽입. 삽입된 id 반환."""
    sql = """
        INSERT INTO positions
            (symbol, entry_price, quantity, entry_amount_krw,
             stop_loss, take_profit, highest_price, opened_at)
        VALUES
            (%(symbol)s, %(entry_price)s, %(quantity)s, %(entry_amount_krw)s,
             %(stop_loss)s, %(take_profit)s, %(entry_price)s, %(opened_at)s)
    """
    with db_cursor() as cur:
        if cur is None:
            return None
        cur.execute(sql, {
            "symbol": symbol,
            "entry_price": entry_price,
            "quantity": quantity,
            "entry_amount_krw": entry_amount_krw,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "opened_at": opened_at or datetime.now(),
        })
        row_id = cur.lastrowid
        logger.info(f"[DB] positions 진입 저장 id={row_id} symbol={symbol}")
        return row_id


def close_position(
    position_id: int,
    close_price: float,
    close_reason: str,
    pnl_krw: float,
    pnl_pct: float,
    highest_price: float,
    closed_at: Optional[datetime] = None,
) -> bool:
    """포지션 청산 정보를 업데이트."""
    sql = """
        UPDATE positions
        SET close_price   = %(close_price)s,
            close_reason  = %(close_reason)s,
            pnl_krw       = %(pnl_krw)s,
            pnl_pct       = %(pnl_pct)s,
            highest_price = %(highest_price)s,
            closed_at     = %(closed_at)s
        WHERE id = %(id)s
    """
    with db_cursor() as cur:
        if cur is None:
            return False
        cur.execute(sql, {
            "id": position_id,
            "close_price": close_price,
            "close_reason": close_reason,
            "pnl_krw": pnl_krw,
            "pnl_pct": pnl_pct,
            "highest_price": highest_price,
            "closed_at": closed_at or datetime.now(),
        })
        logger.info(f"[DB] positions 청산 업데이트 id={position_id} reason={close_reason} pnl={pnl_pct:.2%}")
        return True


# ── signals ───────────────────────────────────────────────────────────────────

def save_signal(
    symbol: str,
    timeframe: str,
    analysis: dict,
) -> Optional[int]:
    """전략 시그널 분석 결과를 signals 테이블에 저장."""
    sql = """
        INSERT INTO signals
            (symbol, timeframe, sign, current_price, prev_low,
             rsi, sma24, sma72, current_volume, avg_volume,
             consecutive_bear, prev_candle_bull,
             cond_price, cond_rsi, cond_volume,
             cond_prev_bull, cond_sma_trend, cond_bear_streak)
        VALUES
            (%(symbol)s, %(timeframe)s, %(sign)s, %(current_price)s, %(prev_low)s,
             %(rsi)s, %(sma24)s, %(sma72)s, %(current_volume)s, %(avg_volume)s,
             %(consecutive_bear)s, %(prev_candle_bull)s,
             %(cond_price)s, %(cond_rsi)s, %(cond_volume)s,
             %(cond_prev_bull)s, %(cond_sma_trend)s, %(cond_bear_streak)s)
    """
    with db_cursor() as cur:
        if cur is None:
            return None
        cur.execute(sql, {
            "symbol":           symbol,
            "timeframe":        timeframe,
            "sign":             analysis["signal"],
            "current_price":    analysis["current_price"],
            "prev_low":         analysis["prev_low"],
            "rsi":              analysis["rsi"],
            "sma24":            analysis["sma24"],
            "sma72":            analysis["sma72"],
            "current_volume":   analysis["current_volume"],
            "avg_volume":       analysis["avg_volume"],
            "consecutive_bear": analysis["consecutive_bear"],
            "prev_candle_bull": int(analysis["prev_candle_bull"]),
            "cond_price":       int(analysis["cond_price"]),
            "cond_rsi":         int(analysis["cond_rsi"]),
            "cond_volume":      int(analysis["cond_volume"]),
            "cond_prev_bull":   int(analysis["cond_prev_bull"]),
            "cond_sma_trend":   int(analysis["cond_sma_trend"]),
            "cond_bear_streak": int(analysis["cond_bear_streak"]),
        })
        return cur.lastrowid


# ── daily_stats ───────────────────────────────────────────────────────────────

def upsert_daily_stats(
    stat_date: date,
    symbol: str,
    close_reason: str,
    pnl_krw: float,
    is_halted: bool = False,
    halt_reason: str = "",
) -> bool:
    """청산 발생 시 daily_stats를 upsert."""
    is_win    = int(pnl_krw > 0)
    is_loss   = int(pnl_krw <= 0)
    tp_cnt    = int(close_reason == "take_profit")
    sl_cnt    = int(close_reason == "stop_loss")
    trail_cnt = int(close_reason == "trailing_stop")
    time_cnt  = int(close_reason == "time_exit")

    sql = """
        INSERT INTO daily_stats
            (stat_date, symbol,
             total_trades, buy_count, sell_count,
             win_count, loss_count, win_rate,
             total_pnl_krw, total_pnl_pct,
             max_pnl_krw, min_pnl_krw,
             stop_loss_count, trailing_stop_count,
             time_exit_count, take_profit_count,
             is_halted, halt_reason)
        VALUES
            (%(stat_date)s, %(symbol)s,
             1, 1, 1,
             %(is_win)s, %(is_loss)s,
             IF(%(is_win)s, 100.0, 0.0),
             %(pnl_krw)s, 0,
             %(pnl_krw)s, %(pnl_krw)s,
             %(sl_cnt)s, %(trail_cnt)s,
             %(time_cnt)s, %(tp_cnt)s,
             %(is_halted)s, %(halt_reason)s)
        ON DUPLICATE KEY UPDATE
            total_trades        = total_trades + 1,
            sell_count          = sell_count + 1,
            win_count           = win_count + VALUES(win_count),
            loss_count          = loss_count + VALUES(loss_count),
            win_rate            = ROUND(win_count / total_trades * 100, 2),
            total_pnl_krw       = total_pnl_krw + %(pnl_krw)s,
            max_pnl_krw         = GREATEST(max_pnl_krw, %(pnl_krw)s),
            min_pnl_krw         = LEAST(min_pnl_krw, %(pnl_krw)s),
            stop_loss_count     = stop_loss_count + %(sl_cnt)s,
            trailing_stop_count = trailing_stop_count + %(trail_cnt)s,
            time_exit_count     = time_exit_count + %(time_cnt)s,
            take_profit_count   = take_profit_count + %(tp_cnt)s,
            is_halted           = %(is_halted)s,
            halt_reason         = IF(%(is_halted)s, %(halt_reason)s, halt_reason)
    """
    with db_cursor() as cur:
        if cur is None:
            return False
        cur.execute(sql, {
            "stat_date":    stat_date,
            "symbol":       symbol,
            "pnl_krw":      pnl_krw,
            "is_win":       is_win,
            "is_loss":      is_loss,
            "tp_cnt":       tp_cnt,
            "sl_cnt":       sl_cnt,
            "trail_cnt":    trail_cnt,
            "time_cnt":     time_cnt,
            "is_halted":    int(is_halted),
            "halt_reason":  halt_reason,
        })
        return True


# ── risk_events ───────────────────────────────────────────────────────────────

def save_risk_event(
    event_type: str,
    reason: str,
    symbol: Optional[str] = None,
    daily_stop_count: int = 0,
    daily_loss_pct: float = 0.0,
) -> Optional[int]:
    """거래 중단/재개 이벤트를 risk_events 테이블에 저장."""
    sql = """
        INSERT INTO risk_events
            (event_type, symbol, reason, daily_stop_count, daily_loss_pct)
        VALUES
            (%(event_type)s, %(symbol)s, %(reason)s, %(daily_stop_count)s, %(daily_loss_pct)s)
    """
    with db_cursor() as cur:
        if cur is None:
            return None
        cur.execute(sql, {
            "event_type":       event_type,
            "symbol":           symbol,
            "reason":           reason,
            "daily_stop_count": daily_stop_count,
            "daily_loss_pct":   daily_loss_pct,
        })
        row_id = cur.lastrowid
        logger.info(f"[DB] risk_events 저장 type={event_type} reason={reason}")
        return row_id
