"""
Main trading engine. Orchestrates the trading loop.
- 전체 KRW 마켓 스캔 (거래량 상위 필터링 후 OHLCV 분석)
- 동시 최대 MAX_OPEN_TRADES 포지션 관리
"""
import time
from datetime import datetime
from config.settings import AppConfig
from exchange.base import BaseExchange
from strategies.base import BaseStrategy, Signal
from strategies.rsi_volume import RSIVolumeStrategy
from risk.manager import RiskManager
from data.models import Position
from db import repository as db
from utils.logger import get_logger

logger = get_logger(__name__)

# 전체 스캔 시 거래량 기준 상위 N개 코인만 분석 (속도 vs 커버리지)
VOLUME_TOP_N  = 80
OHLCV_LIMIT   = 100
API_SLEEP     = 0.12   # 업비트 rate limit 대응 (초)


class Trader:

    def __init__(self, cfg: AppConfig, exchange: BaseExchange, strategy: BaseStrategy):
        self.cfg      = cfg
        self.exchange = exchange
        self.strategy = strategy
        self.risk     = RiskManager()

        # symbol → (Position, positions.id)
        self.positions: dict[str, tuple[Position, int | None]] = {}

    # ── 메인 루프 ──────────────────────────────────────────────────────────────

    def run_once(self):
        self.risk.reset_daily_if_needed()

        if self.risk.is_halted:
            logger.warning("Trading halted. Skipping cycle.")
            return

        # 1. 열린 포지션 청산 체크
        for symbol in list(self.positions.keys()):
            self._check_exit(symbol)

        # 2. 포지션 여유 있으면 매수 스캔
        if len(self.positions) < self.cfg.trading.max_open_trades:
            self._scan_and_buy()

    # ── 보유 포지션 현재가 로그 ───────────────────────────────────────────────

    def log_positions(self):
        """보유 중인 포지션의 현재가와 수익률을 로그에 출력."""
        if not self.positions:
            return

        now = datetime.now().strftime("%H:%M:%S")
        lines = [f"\n{'─'*55}", f"  [{now}] 보유 포지션 현황"]

        for symbol, (position, _) in self.positions.items():
            try:
                ticker        = self.exchange.fetch_ticker(symbol)
                current_price = ticker["last"]
            except Exception:
                current_price = position.entry_price

            pnl_pct = (current_price - position.entry_price) / position.entry_price
            pnl_krw = (current_price - position.entry_price) * position.quantity
            sign    = "▲" if pnl_pct >= 0 else "▼"
            lines.append(
                f"  {sign} {symbol:<12}  현재가={current_price:>12,.2f}  "
                f"매수가={position.entry_price:>12,.2f}  "
                f"수익률={pnl_pct:>+7.2%}  ({pnl_krw:>+,.0f} KRW)"
            )

        lines.append(f"{'─'*55}")
        logger.info("\n".join(lines))

    # ── 청산 체크 ──────────────────────────────────────────────────────────────

    def _check_exit(self, symbol: str):
        position, db_id = self.positions[symbol]
        try:
            ticker        = self.exchange.fetch_ticker(symbol)
            current_price = ticker["last"]
        except Exception as e:
            logger.error(f"[{symbol}] ticker 조회 실패: {e}")
            return

        should_exit, reason = self.risk.check_exit(position, current_price)
        if should_exit:
            self._close_position(symbol, reason, current_price, db_id)

    # ── 전체 코인 스캔 ─────────────────────────────────────────────────────────

    def _scan_and_buy(self):
        already_holding = set(self.positions.keys())
        candidates      = self._get_top_symbols_by_volume(VOLUME_TOP_N)

        buy_candidates = []   # 매수 조건 충족 코인
        near_miss      = []   # 4개 조건 충족 (아깝게 탈락)

        for symbol in candidates:
            if symbol in already_holding:
                continue

            try:
                candles = self.exchange.fetch_ohlcv(symbol, self.cfg.trading.timeframe,
                                                    limit=OHLCV_LIMIT)
                if isinstance(self.strategy, RSIVolumeStrategy):
                    analysis = self.strategy.analyze(candles)
                    signal   = Signal(analysis["signal"])
                    db.save_signal(symbol, self.cfg.trading.timeframe, analysis)

                    cond_count = sum([
                        analysis.get("cond_price", False),
                        analysis.get("cond_rsi", False),
                        analysis.get("cond_volume", False),
                        analysis.get("cond_prev_bull", False),
                        analysis.get("cond_sma_trend", False),
                        analysis.get("cond_bear_streak", False),
                    ])

                    if signal == Signal.BUY:
                        buy_candidates.append((symbol, cond_count, analysis))
                    elif cond_count >= 4:
                        near_miss.append((symbol, cond_count, analysis))
                else:
                    signal = self.strategy.generate_signal(candles)
                    if signal == Signal.BUY:
                        buy_candidates.append((symbol, 0, {}))

                time.sleep(API_SLEEP)
            except Exception as e:
                logger.debug(f"[{symbol}] 스캔 오류: {e}")
                time.sleep(API_SLEEP)

        # ── 스캔 결과 요약 로그 ──────────────────────────────────────────────
        now = datetime.now().strftime("%H:%M:%S")
        lines = [f"\n{'─'*55}", f"  [{now}] 스캔 완료  ({len(candidates)}개 코인 분석)"]

        if buy_candidates:
            lines.append(f"  매수 신호 ({len(buy_candidates)}개):")
            for sym, cnt, a in buy_candidates:
                lines.append(
                    f"    ✔ {sym:<12}  조건 {cnt}/6  "
                    f"RSI={a.get('rsi','?'):>5}  현재가={a.get('current_price',0):>12,.2f}"
                )
        else:
            lines.append("  매수 신호 없음")

        if near_miss:
            lines.append(f"  근접 신호 ({len(near_miss)}개, 4/6 이상):")
            for sym, cnt, a in near_miss:
                conds = "".join([
                    "가" if a.get("cond_price")      else "·",
                    "R" if a.get("cond_rsi")         else "·",
                    "V" if a.get("cond_volume")      else "·",
                    "전" if a.get("cond_prev_bull")  else "·",
                    "추" if a.get("cond_sma_trend")  else "·",
                    "연" if a.get("cond_bear_streak") else "·",
                ])
                lines.append(
                    f"    △ {sym:<12}  조건 {cnt}/6  [{conds}]  "
                    f"RSI={a.get('rsi','?'):>5}"
                )

        lines.append(f"{'─'*55}")
        logger.info("\n".join(lines))

        # ── 매수 실행 ───────────────────────────────────────────────────────
        for symbol, _, _ in buy_candidates:
            if len(self.positions) >= self.cfg.trading.max_open_trades:
                break
            if symbol in self.positions:
                continue
            ticker = self.exchange.fetch_ticker(symbol)
            self._open_position(symbol, ticker["last"])

    def _get_top_symbols_by_volume(self, n: int) -> list[str]:
        """24h 거래대금 기준 상위 N개 KRW 심볼 반환."""
        try:
            tickers = self.exchange.client.fetch_tickers()
            krw = [
                (sym, t.get("quoteVolume") or 0)
                for sym, t in tickers.items()
                if sym.endswith("/KRW")
            ]
            krw.sort(key=lambda x: x[1], reverse=True)
            return [sym for sym, _ in krw[:n]]
        except Exception as e:
            logger.error(f"ticker 목록 조회 실패: {e}")
            return []

    # ── 매수 ───────────────────────────────────────────────────────────────────

    def _open_position(self, symbol: str, price: float):
        amount = self.cfg.trading.trade_amount_krw

        if self.cfg.trading.dry_run:
            quantity          = amount / price
            exchange_order_id = f"dryrun-buy-{int(datetime.now().timestamp())}"
        else:
            order             = self.exchange.create_market_buy(symbol, amount)
            quantity          = order.filled
            price             = order.price or price
            exchange_order_id = order.id

        position = Position(
            symbol=symbol,
            entry_price=price,
            quantity=quantity,
            stop_loss=0,
            take_profit=0,
        )

        position_db_id = db.open_position(
            symbol=symbol,
            entry_price=price,
            quantity=quantity,
            entry_amount_krw=amount,
            stop_loss=0,
            take_profit=0,
            opened_at=position.opened_at,
        )

        db.save_order(
            exchange_order_id=exchange_order_id,
            symbol=symbol,
            side="buy",
            price=price,
            quantity=quantity,
            amount_krw=amount,
            fee_krw=round(amount * 0.0005, 2),
            reason="signal",
            position_id=position_db_id,
            executed_at=position.opened_at,
        )

        self.positions[symbol] = (position, position_db_id)
        dry = "[DRY RUN] " if self.cfg.trading.dry_run else ""
        logger.info(
            f"\n{'='*55}\n"
            f"  {dry}>>> 매수 체결 <<<\n"
            f"  코인   : {symbol}\n"
            f"  체결가 : {price:>15,.2f} KRW\n"
            f"  수량   : {quantity:>15.6f}\n"
            f"  금액   : {amount:>15,.0f} KRW\n"
            f"  보유중 : {len(self.positions)}/{self.cfg.trading.max_open_trades} 포지션\n"
            f"{'='*55}"
        )

    # ── 매도 ───────────────────────────────────────────────────────────────────

    def _close_position(self, symbol: str, reason: str,
                        current_price: float, db_id: int | None):
        position, _ = self.positions[symbol]
        quantity    = position.quantity

        if self.cfg.trading.dry_run:
            exchange_order_id = f"dryrun-sell-{int(datetime.now().timestamp())}"
        else:
            order             = self.exchange.create_market_sell(symbol, quantity)
            current_price     = order.price or current_price
            exchange_order_id = order.id

        pnl_pct    = (current_price - position.entry_price) / position.entry_price
        pnl_krw    = (current_price - position.entry_price) * quantity
        amount_krw = current_price * quantity

        if db_id:
            db.close_position(
                position_id=db_id,
                close_price=current_price,
                close_reason=reason,
                pnl_krw=round(pnl_krw, 2),
                pnl_pct=round(pnl_pct * 100, 4),
                highest_price=position.highest_price,
            )

        db.save_order(
            exchange_order_id=exchange_order_id,
            symbol=symbol,
            side="sell",
            price=current_price,
            quantity=quantity,
            amount_krw=round(amount_krw, 2),
            fee_krw=round(amount_krw * 0.0005, 2),
            reason=reason,
            position_id=db_id,
        )

        self.risk.record_exit(reason, pnl_pct)

        db.upsert_daily_stats(
            stat_date=datetime.now().date(),
            symbol=symbol,
            close_reason=reason,
            pnl_krw=round(pnl_krw, 2),
            is_halted=self.risk.is_halted,
            halt_reason=(
                "daily_stop_limit"  if self.risk.daily_stop_count >= 3 else
                "daily_loss_limit"  if self.risk.daily_loss_pct   <= -0.05 else ""
            ),
        )

        if self.risk.is_halted:
            db.save_risk_event(
                event_type="halt",
                symbol=symbol,
                reason="daily_stop_limit" if self.risk.daily_stop_count >= 3 else "daily_loss_limit",
                daily_stop_count=self.risk.daily_stop_count,
                daily_loss_pct=self.risk.daily_loss_pct,
            )
            logger.error("Trading halted.")

        del self.positions[symbol]

        reason_label = {
            "take_profit":   "익절 (Take Profit)",
            "stop_loss":     "손절 (Stop Loss)",
            "trailing_stop": "트레일링 스탑",
            "time_exit":     "시간 초과 청산",
        }.get(reason, reason)
        pnl_sign = "+" if pnl_krw >= 0 else ""
        dry = "[DRY RUN] " if self.cfg.trading.dry_run else ""
        logger.info(
            f"\n{'='*55}\n"
            f"  {dry}<<< 매도 체결 >>>\n"
            f"  코인   : {symbol}\n"
            f"  사유   : {reason_label}\n"
            f"  매수가 : {position.entry_price:>15,.2f} KRW\n"
            f"  매도가 : {current_price:>15,.2f} KRW\n"
            f"  수익률 : {pnl_pct:>+14.2%}\n"
            f"  수익금 : {pnl_sign}{pnl_krw:>14,.0f} KRW\n"
            f"{'='*55}"
        )
