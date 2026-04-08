"""
FastAPI web dashboard for auto-trader.
"""
import asyncio
import json
import random
import sys
from datetime import datetime, timedelta
from typing import Optional

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from jinja2 import Environment, FileSystemLoader
from fastapi.responses import HTMLResponse

app = FastAPI(title="Auto Trader Dashboard")

BASE_DIR = __import__("pathlib").Path(__file__).parent
sys.path.insert(0, str(BASE_DIR.parent))

from config.settings import config
from exchange.upbit import UpbitExchange
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
_env = Environment(loader=FileSystemLoader(str(BASE_DIR / "templates")), cache_size=0)
templates = Jinja2Templates(env=_env)


# ---------------------------------------------------------------------------
# In-memory state (replace with real Trader integration later)
# ---------------------------------------------------------------------------

UPBIT_MARKETS  = ["KRW-BTC", "KRW-ETH", "KRW-XRP"]
POLL_SYMBOLS   = ["BTC/KRW", "ETH/KRW", "XRP/KRW"]
_market_prices: dict = {}


async def fetch_market_prices() -> dict:
    """Fetch real-time prices from Upbit public API."""
    try:
        markets = ",".join(UPBIT_MARKETS)
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                "https://api.upbit.com/v1/ticker",
                params={"markets": markets},
            )
            r.raise_for_status()
            data = r.json()
        result = {}
        for item in data:
            key = item["market"]  # e.g. "KRW-BTC"
            result[key] = {
                "price": item["trade_price"],
                "change_rate": round(item["signed_change_rate"] * 100, 2),
                "change_price": item["signed_change_price"],
            }
        return result
    except Exception:
        return _market_prices  # return cached on error


def _calc_total_profit(trades: list[dict]) -> float:
    """FIFO 방식으로 매수/매도 페어를 매칭해 총 실현 손익을 계산."""
    buy_queue: list[tuple[float, float]] = []
    total = 0.0
    for t in trades:
        if t["side"] == "buy":
            buy_queue.append((t["price"], t["amount"]))
        elif t["side"] == "sell" and buy_queue:
            buy_price, _ = buy_queue.pop(0)
            total += (t["price"] - buy_price) * t["amount"]
    return round(total)


class TradingState:
    def __init__(self):
        self.is_running = False
        self.dry_run = True
        self.symbol = "BTC/KRW"
        self.strategy = "MA Cross (9/21)"
        self.balance_krw = 1_000_000.0
        self.position: Optional[dict] = None
        self.trades: list[dict] = []
        self.price_history: list[dict] = []
        self.xrp_history: list[dict] = []
        self._base_price = 92_000_000.0
        self.seen_order_ids: set = set()

    def tick(self) -> dict:
        """Simulate a price tick."""
        delta = random.uniform(-0.005, 0.005)
        self._base_price *= (1 + delta)
        now = datetime.now()
        point = {"time": now.strftime("%H:%M:%S"), "price": round(self._base_price)}
        self.price_history.append(point)
        if len(self.price_history) > 60:
            self.price_history.pop(0)
        # XRP 실시간 가격 기록
        if "KRW-XRP" in _market_prices:
            xrp_point = {"time": now.strftime("%H:%M:%S"), "price": _market_prices["KRW-XRP"]["price"]}
            self.xrp_history.append(xrp_point)
            if len(self.xrp_history) > 60:
                self.xrp_history.pop(0)
        return point

    def snapshot(self) -> dict:
        buy_count  = sum(1 for t in self.trades if t["side"] == "buy")
        sell_count = sum(1 for t in self.trades if t["side"] == "sell")
        return {
            "is_running": self.is_running,
            "dry_run": self.dry_run,
            "symbol": self.symbol,
            "strategy": self.strategy,
            "balance_krw": round(self.balance_krw),
            "position": self.position,
            "total_profit": _calc_total_profit(self.trades),
            "buy_count": buy_count,
            "sell_count": sell_count,
            "trades": self.trades[-20:],
            "price_history": self.price_history,
            "xrp_history": self.xrp_history,
            "market_prices": _market_prices,
            "timestamp": datetime.now().isoformat(),
        }


state = TradingState()

# Seed some fake price history
for i in range(50):
    state.tick()



# ---------------------------------------------------------------------------
# WebSocket connection manager
# ---------------------------------------------------------------------------

class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        self.active.remove(ws)

    async def broadcast(self, data: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.remove(ws)


manager = ConnectionManager()


# ---------------------------------------------------------------------------
# Background price broadcaster
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def start_broadcaster():
    asyncio.create_task(_broadcast_loop())
    asyncio.create_task(_price_fetcher_loop())
    asyncio.create_task(_upbit_order_poller())


async def _price_fetcher_loop():
    global _market_prices
    while True:
        _market_prices = await fetch_market_prices()
        await asyncio.sleep(3)


async def _upbit_order_poller():
    """업비트 체결 내역을 5초마다 폴링해서 새 주문을 state.trades에 추가."""
    if not config.exchange.access_key or not config.exchange.secret_key:
        return

    exchange = UpbitExchange(config.exchange.access_key, config.exchange.secret_key)
    loop = asyncio.get_event_loop()

    def _fetch_closed(symbol: str, limit: int = 10) -> list:
        try:
            return exchange.client.fetch_closed_orders(symbol, limit=limit)
        except Exception:
            return []

    # 시작 시 기존 주문 ID를 기준선으로 등록 (과거 내역이 중복 추가되지 않도록)
    def _init_baseline():
        for sym in POLL_SYMBOLS:
            for o in _fetch_closed(sym, limit=20):
                state.seen_order_ids.add(o["id"])

    await loop.run_in_executor(None, _init_baseline)

    while True:
        await asyncio.sleep(5)

        def _poll():
            new_trades = []
            for sym in POLL_SYMBOLS:
                for o in _fetch_closed(sym, limit=10):
                    if o["id"] in state.seen_order_ids:
                        continue
                    if not o.get("filled") or o["filled"] == 0:
                        continue
                    state.seen_order_ids.add(o["id"])
                    dt = (o.get("datetime") or "")[:19]
                    time_str = dt[11:16] if len(dt) >= 16 else "-"
                    price = o.get("average") or o.get("price") or 0
                    new_trades.append({
                        "id": o["id"],
                        "side": o["side"],
                        "price": round(price),
                        "amount": o["filled"],
                        "time": time_str,
                        "reason": "upbit",
                        "symbol": sym,
                    })
            return new_trades

        new_trades = await loop.run_in_executor(None, _poll)
        if new_trades:
            state.trades.extend(new_trades)
            await manager.broadcast({"type": "update", "data": state.snapshot()})


async def _broadcast_loop():
    while True:
        await asyncio.sleep(1)
        if manager.active:
            state.tick()
            await manager.broadcast({"type": "tick", "data": state.snapshot()})


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html", {
        "initial": state.snapshot(),
    })


@app.get("/api/prices")
async def api_prices():
    prices = await fetch_market_prices()
    return prices


@app.get("/api/xrp-candles")
async def api_xrp_candles():
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                "https://api.upbit.com/v1/candles/minutes/1",
                params={"market": "KRW-XRP", "count": "60"},
            )
            r.raise_for_status()
            data = r.json()
        data.reverse()  # 최신이 마지막으로
        return [
            {
                "time": item["candle_date_time_kst"][11:16],
                "open":  item["opening_price"],
                "high":  item["high_price"],
                "low":   item["low_price"],
                "close": item["trade_price"],
            }
            for item in data
        ]
    except Exception:
        return []


@app.get("/api/balance")
async def api_balance():
    if not config.exchange.access_key or not config.exchange.secret_key:
        return {"error": "API 키 미설정"}

    loop = asyncio.get_event_loop()
    exchange = UpbitExchange(config.exchange.access_key, config.exchange.secret_key)
    balance = await loop.run_in_executor(None, exchange.fetch_balance)
    return {"krw": balance.krw, "assets": balance.assets}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    await ws.send_json({"type": "init", "data": state.snapshot()})
    try:
        while True:
            msg = await ws.receive_json()
            action = msg.get("action")

            if action == "start":
                state.is_running = True
            elif action == "stop":
                state.is_running = False
            elif action == "toggle_dry_run":
                state.dry_run = not state.dry_run
            elif action == "manual_buy":
                price = state._base_price
                qty = round(100_000 / price, 6)
                now = datetime.now().strftime("%H:%M:%S")
                state.position = {
                    "entry_price": round(price),
                    "quantity": qty,
                    "stop_loss": round(price * 0.98),
                    "take_profit": round(price * 1.04),
                    "opened_at": now,
                }
                state.trades.append({
                    "id": len(state.trades) + 1,
                    "side": "buy",
                    "price": round(price),
                    "amount": qty,
                    "time": now,
                    "reason": "manual",
                })
            elif action == "manual_sell":
                if state.position:
                    state.trades.append({
                        "id": len(state.trades) + 1,
                        "side": "sell",
                        "price": round(state._base_price),
                        "amount": state.position["quantity"],
                        "time": datetime.now().strftime("%H:%M:%S"),
                        "reason": "manual",
                    })
                    state.position = None

            await manager.broadcast({"type": "update", "data": state.snapshot()})

    except WebSocketDisconnect:
        manager.disconnect(ws)
