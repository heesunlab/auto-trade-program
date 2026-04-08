/* ===== Dashboard JS ===== */

const fmt = {
  krw:  v => v == null ? '-' : '₩' + Number(v).toLocaleString('ko-KR'),
  pct:  v => v == null ? '-' : (v >= 0 ? '+' : '') + v.toFixed(2) + '%',
  coin: v => v == null ? '-' : Number(v).toFixed(6),
  time: v => v ?? '-',
};

// ── XRP 1분 차트 ──────────────────────────────────────────────────────────────
const candleCtx = document.getElementById('candleChart').getContext('2d');
const candleChart = new Chart(candleCtx, {
  type: 'line',
  data: {
    labels: [],
    datasets: [
      {
        label: '종가',
        data: [],
        borderColor: '#6c8fff',
        backgroundColor: 'rgba(108,143,255,0.08)',
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.2,
        fill: true,
      },
      {
        label: '고가',
        data: [],
        borderColor: 'rgba(52,211,153,0.5)',
        borderWidth: 1,
        borderDash: [3, 3],
        pointRadius: 0,
        tension: 0.2,
        fill: false,
      },
      {
        label: '저가',
        data: [],
        borderColor: 'rgba(248,113,113,0.5)',
        borderWidth: 1,
        borderDash: [3, 3],
        pointRadius: 0,
        tension: 0.2,
        fill: false,
      },
    ],
  },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: item => {
            const tag = ['종가','고가','저가'][item.datasetIndex] ?? '';
            return `${tag}: ₩${Number(item.parsed.y).toLocaleString('ko-KR')}`;
          },
        },
      },
    },
    scales: {
      x: { grid: { display: false }, ticks: { color: '#8a95b0', maxTicksLimit: 8 } },
      y: {
        grid: { color: '#e4eaf7' },
        ticks: { color: '#8a95b0', callback: v => '₩' + Number(v).toLocaleString('ko-KR') },
      },
    },
  },
});

async function fetchAndRenderCandles() {
  const res = await fetch('/api/xrp-candles');
  if (!res.ok) return;
  const candles = await res.json();
  if (!candles.length) return;

  candleChart.data.labels              = candles.map(c => c.time);
  candleChart.data.datasets[0].data    = candles.map(c => c.close);
  candleChart.data.datasets[1].data    = candles.map(c => c.high);
  candleChart.data.datasets[2].data    = candles.map(c => c.low);
  candleChart.update('none');

  const el = document.getElementById('candle-updated');
  if (el) el.textContent = 'XRP/KRW · 1m · ' + new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' });
}

fetchAndRenderCandles();
setInterval(fetchAndRenderCandles, 60_000);

// ── Chart setup ──────────────────────────────────────────────────────────────
const ctx = document.getElementById('priceChart').getContext('2d');
const priceChart = new Chart(ctx, {
  type: 'line',
  data: {
    labels: [],
    datasets: [{
      label: 'Price',
      data: [],
      borderColor: '#6c8fff',
      backgroundColor: 'rgba(108,143,255,.08)',
      borderWidth: 2.5,
      pointRadius: 0,
      tension: 0.4,
      fill: true,
    }],
  },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false }, tooltip: {
      callbacks: { label: ctx => '₩' + ctx.parsed.y.toLocaleString('ko-KR') },
    }},
    scales: {
      x: { grid: { display: false }, ticks: { color: '#8a95b0', maxTicksLimit: 8 } },
      y: {
        grid: { color: '#e4eaf7', drawBorder: false },
        ticks: { color: '#8a95b0', callback: v => '₩' + Number(v).toLocaleString('ko-KR') },
      },
    },
  },
});

function updateChart(history) {
  if (!history || !history.length) {
    // XRP 현재가로 단일 포인트라도 표시
    const mp = window._latestMarketPrices && window._latestMarketPrices['KRW-XRP'];
    if (!mp) return;
    priceChart.data.labels = [new Date().toLocaleTimeString('ko-KR')];
    priceChart.data.datasets[0].data = [mp.price];
    priceChart.update('none');
    return;
  }
  priceChart.data.labels   = history.map(p => p.time);
  priceChart.data.datasets[0].data = history.map(p => p.price);
  priceChart.update('none');
}

// ── Render helpers ────────────────────────────────────────────────────────────
function renderStats(d) {
  // Balance (실제 잔고는 /api/balance 폴링으로 별도 갱신)
  if (document.getElementById('balance').textContent === '-') {
    document.getElementById('balance').textContent = fmt.krw(d.balance_krw);
  }

  // 총 수익
  const profitEl = document.getElementById('total-profit');
  if (d.total_profit != null) {
    profitEl.textContent = fmt.krw(d.total_profit);
    profitEl.className = 'card-value ' + (d.total_profit > 0 ? 'stat-up' : d.total_profit < 0 ? 'stat-down' : 'stat-neu');
  }

  // 총 거래수 + 매수/매도 횟수
  document.getElementById('trade-count').textContent = (d.buy_count ?? 0) + (d.sell_count ?? 0);
  document.getElementById('trade-sub').textContent = `매수 ${d.buy_count ?? 0}회 · 매도 ${d.sell_count ?? 0}회`;
}


let _lastTradeId = null;

function renderTrades(trades) {
  const tbody = document.getElementById('trade-body');
  if (!trades.length) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--muted);padding:24px">거래 내역 없음</td></tr>`;
    _lastTradeId = null;
    return;
  }
  const sorted = [...trades].reverse();
  const latestId = sorted[0]?.id ?? null;
  const hasNew = latestId !== _lastTradeId && _lastTradeId !== null;
  _lastTradeId = latestId;

  tbody.innerHTML = sorted.map((t, i) => `
    <tr class="${hasNew && i === 0 ? 'row-new' : ''}">
      <td>${fmt.time(t.time)}</td>
      <td class="${t.side === 'buy' ? 'side-buy' : 'side-sell'}">${t.side === 'buy' ? '▲ 매수' : '▼ 매도'}</td>
      <td>${fmt.krw(t.price)}</td>
      <td>${fmt.coin(t.amount)}</td>
      <td><span class="reason-tag">${t.reason}</span></td>
    </tr>
  `).join('');
}

function renderStatus(d) {
  // Running dot
  const dot = document.getElementById('run-dot');
  dot.className = 'pulse-dot ' + (d.is_running ? 'pulse-green' : 'pulse-grey');

  // Buttons
  document.getElementById('btn-start').style.display = d.is_running ? 'none' : 'flex';
  document.getElementById('btn-stop').style.display  = d.is_running ? 'flex'  : 'none';

  // Dry run badge + toggle
  const dryBadge = document.getElementById('dry-badge');
  dryBadge.textContent = d.dry_run ? '🧪 DRY RUN' : '🔴 LIVE';
  dryBadge.className   = 'badge ' + (d.dry_run ? 'badge-dry' : 'badge-live');

  const toggle = document.getElementById('dry-toggle');
  toggle.checked = !d.dry_run;

  // Status badge
  const statusBadge = document.getElementById('status-badge');
  statusBadge.textContent = d.is_running ? '● 실행 중' : '○ 정지';
  statusBadge.className   = 'badge ' + (d.is_running ? 'badge-run' : 'badge-stop');
}

const MARKET_MAP = {
  'KRW-BTC': { priceId: 'mp-btc-price', changeId: 'mp-btc-change' },
  'KRW-ETH': { priceId: 'mp-eth-price', changeId: 'mp-eth-change' },
  'KRW-XRP': { priceId: 'mp-xrp-price', changeId: 'mp-xrp-change' },
};

function renderMarketPrices(prices) {
  if (!prices || !Object.keys(prices).length) return;
  window._latestMarketPrices = prices;
  for (const [market, ids] of Object.entries(MARKET_MAP)) {
    const info = prices[market];
    const priceEl  = document.getElementById(ids.priceId);
    const changeEl = document.getElementById(ids.changeId);
    if (!info || !priceEl || !changeEl) continue;
    priceEl.textContent = fmt.krw(info.price);
    const up = info.change_rate >= 0;
    changeEl.textContent = (up ? '+' : '') + info.change_rate.toFixed(2) + '%';
    changeEl.className   = 'change-pill ' + (up ? 'pill-up' : 'pill-down');
  }
}

async function fetchAndRenderPrices() {
  try {
    const res = await fetch('/api/prices');
    if (!res.ok) return;
    const prices = await res.json();
    renderMarketPrices(prices);
  } catch (_) {}
}

// Fetch immediately and then every 3 seconds
fetchAndRenderPrices();
setInterval(fetchAndRenderPrices, 3000);

async function fetchAndRenderBalance() {
  try {
    const res = await fetch('/api/balance');
    if (!res.ok) return;
    const data = await res.json();
    if (data.error) return;
    document.getElementById('balance').textContent = fmt.krw(data.krw);
  } catch (_) {}
}

fetchAndRenderBalance();
setInterval(fetchAndRenderBalance, 3000);

function render(d) {
  renderStats(d);
  renderTrades(d.trades);
  renderStatus(d);
  updateChart(d.xrp_history);
}

// ── WebSocket ─────────────────────────────────────────────────────────────────
let ws;
function connect() {
  ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onmessage = e => {
    const msg = JSON.parse(e.data);
    if (msg.type === 'init' || msg.type === 'tick' || msg.type === 'update') {
      render(msg.data);
    }
  };
  ws.onclose = () => setTimeout(connect, 2000);
}
connect();

// ── Controls ──────────────────────────────────────────────────────────────────
function send(action) { ws && ws.readyState === 1 && ws.send(JSON.stringify({ action })); }

document.getElementById('btn-start').onclick  = () => send('start');
document.getElementById('btn-stop').onclick   = () => send('stop');
document.getElementById('btn-buy').onclick    = () => send('manual_buy');
document.getElementById('btn-sell').onclick   = () => send('manual_sell');
document.getElementById('dry-toggle').onchange = () => send('toggle_dry_run');
