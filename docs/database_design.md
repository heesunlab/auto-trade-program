# 코인 자동매매 MySQL DB 테이블 설계

## ERD 개요

```
orders ──────────┐
                 ├── positions
signals ─────────┘
                      │
daily_stats ──────────┘
risk_events
```

---

## 테이블 목록

| 테이블 | 설명 |
|--------|------|
| `orders` | 실제 체결된 매수/매도 주문 |
| `positions` | 포지션 진입~청산 전체 이력 |
| `signals` | 매 사이클마다 기록된 전략 시그널 |
| `daily_stats` | 일별 누적 성과 통계 |
| `risk_events` | 거래 중단/재개 이벤트 |

---

## 1. `orders` — 주문 내역

```sql
CREATE TABLE orders (
    id               BIGINT        UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    exchange_order_id VARCHAR(64)  NOT NULL UNIQUE COMMENT '업비트 주문 UUID',
    symbol           VARCHAR(20)  NOT NULL          COMMENT 'BTC/KRW, XRP/KRW ...',
    side             ENUM('buy','sell') NOT NULL,
    price            DECIMAL(20,4) NOT NULL          COMMENT '체결 평균가',
    quantity         DECIMAL(20,8) NOT NULL          COMMENT '체결 수량 (코인)',
    amount_krw       DECIMAL(20,2) NOT NULL          COMMENT '체결 금액 (KRW)',
    fee_krw          DECIMAL(20,4) NOT NULL DEFAULT 0 COMMENT '수수료 (KRW)',
    reason           VARCHAR(30)  NOT NULL DEFAULT '' COMMENT 'signal / manual / take_profit ...',
    position_id      BIGINT UNSIGNED NULL             COMMENT 'FK → positions.id',
    executed_at      DATETIME     NOT NULL           COMMENT '체결 시각',
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_symbol     (symbol),
    INDEX idx_side       (side),
    INDEX idx_executed   (executed_at),
    INDEX idx_position   (position_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='주문 체결 내역';
```

---

## 2. `positions` — 포지션 이력

```sql
CREATE TABLE positions (
    id               BIGINT        UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    symbol           VARCHAR(20)  NOT NULL,
    entry_price      DECIMAL(20,4) NOT NULL,
    quantity         DECIMAL(20,8) NOT NULL,
    entry_amount_krw DECIMAL(20,2) NOT NULL          COMMENT '진입 투자금액',
    stop_loss        DECIMAL(20,4) NOT NULL,
    take_profit      DECIMAL(20,4) NOT NULL,
    highest_price    DECIMAL(20,4) NOT NULL           COMMENT '보유 중 최고가 (트레일링 스탑 기준)',

    -- 청산 정보 (미청산이면 NULL)
    close_price      DECIMAL(20,4) NULL,
    close_reason     ENUM('take_profit','stop_loss','trailing_stop','time_exit','manual','signal') NULL,
    pnl_krw          DECIMAL(20,2) NULL               COMMENT '실현 손익 (KRW)',
    pnl_pct          DECIMAL(10,4) NULL               COMMENT '실현 손익률 (%)',

    opened_at        DATETIME     NOT NULL,
    closed_at        DATETIME     NULL,
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_symbol   (symbol),
    INDEX idx_opened   (opened_at),
    INDEX idx_closed   (closed_at),
    INDEX idx_reason   (close_reason)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='포지션 진입/청산 이력';
```

---

## 3. `signals` — 전략 시그널 기록

```sql
CREATE TABLE signals (
    id                 BIGINT        UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    symbol             VARCHAR(20)  NOT NULL,
    timeframe          VARCHAR(10)  NOT NULL DEFAULT '1h',
    sign             ENUM('buy','sell','hold') NOT NULL,

    -- 시그널 판단 근거 (조건별 값 저장)
    current_price      DECIMAL(20,4) NOT NULL,
    prev_low           DECIMAL(20,4) NOT NULL          COMMENT '직전봉 저가',
    rsi                DECIMAL(6,2)  NOT NULL,
    sma24              DECIMAL(20,4) NOT NULL,
    sma72              DECIMAL(20,4) NOT NULL,
    current_volume     DECIMAL(24,4) NOT NULL,
    avg_volume         DECIMAL(24,4) NOT NULL,
    consecutive_bear   TINYINT      NOT NULL DEFAULT 0  COMMENT '연속 음봉 수',
    prev_candle_bull   TINYINT(1)   NOT NULL DEFAULT 0  COMMENT '직전봉 양봉 여부',

    -- 조건 충족 여부 (디버깅용)
    cond_price         TINYINT(1)   NOT NULL DEFAULT 0,
    cond_rsi           TINYINT(1)   NOT NULL DEFAULT 0,
    cond_volume        TINYINT(1)   NOT NULL DEFAULT 0,
    cond_prev_bull     TINYINT(1)   NOT NULL DEFAULT 0,
    cond_sma_trend     TINYINT(1)   NOT NULL DEFAULT 0,
    cond_bear_streak   TINYINT(1)   NOT NULL DEFAULT 0,

    created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_symbol    (symbol),
    INDEX idx_signal    (sign),
    INDEX idx_created   (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='전략 시그널 판단 이력';
```

---

## 4. `daily_stats` — 일별 성과 통계

```sql
CREATE TABLE daily_stats (
    id                  BIGINT        UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    stat_date           DATE         NOT NULL,
    symbol              VARCHAR(20)  NOT NULL,

    total_trades        INT          NOT NULL DEFAULT 0  COMMENT '총 거래 수',
    buy_count           INT          NOT NULL DEFAULT 0,
    sell_count          INT          NOT NULL DEFAULT 0,
    win_count           INT          NOT NULL DEFAULT 0  COMMENT '수익 청산 수',
    loss_count          INT          NOT NULL DEFAULT 0  COMMENT '손실 청산 수',
    win_rate            DECIMAL(5,2) NULL                COMMENT '승률 (%)',

    total_pnl_krw       DECIMAL(20,2) NOT NULL DEFAULT 0,
    total_pnl_pct       DECIMAL(10,4) NOT NULL DEFAULT 0,
    max_pnl_krw         DECIMAL(20,2) NULL               COMMENT '일 최대 수익',
    min_pnl_krw         DECIMAL(20,2) NULL               COMMENT '일 최대 손실',

    stop_loss_count     INT          NOT NULL DEFAULT 0,
    trailing_stop_count INT          NOT NULL DEFAULT 0,
    time_exit_count     INT          NOT NULL DEFAULT 0,
    take_profit_count   INT          NOT NULL DEFAULT 0,

    is_halted           TINYINT(1)   NOT NULL DEFAULT 0  COMMENT '당일 거래 중단 여부',
    halt_reason         VARCHAR(50)  NULL,

    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uq_date_symbol (stat_date, symbol),
    INDEX idx_date (stat_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='일별 거래 성과 통계';
```

---

## 5. `risk_events` — 리스크 이벤트

```sql
CREATE TABLE risk_events (
    id                  BIGINT        UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    event_type          ENUM('halt','resume') NOT NULL,
    symbol              VARCHAR(20)  NULL                COMMENT 'NULL이면 전체 중단',
    reason              VARCHAR(100) NOT NULL,
    daily_stop_count    INT          NOT NULL DEFAULT 0,
    daily_loss_pct      DECIMAL(8,4) NOT NULL DEFAULT 0  COMMENT '당일 누적 손실률',
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_event_type (event_type),
    INDEX idx_created    (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='거래 중단/재개 이벤트';
```

---

## 관계 다이어그램

```
orders (N) ──── position_id ────> (1) positions
signals    (독립, 매 사이클 기록)
daily_stats (날짜별 집계)
risk_events (독립 이벤트 로그)
```

---

## 인덱스 전략

| 테이블 | 주요 쿼리 패턴 | 인덱스 |
|--------|--------------|--------|
| `orders` | 심볼별 최근 거래 조회 | `(symbol, executed_at DESC)` |
| `positions` | 미청산 포지션 조회 | `(symbol, closed_at)` |
| `signals` | 심볼별 최근 시그널 | `(symbol, created_at DESC)` |
| `daily_stats` | 특정 날짜 통계 | `(stat_date, symbol)` UNIQUE |
| `risk_events` | 최근 이벤트 조회 | `(created_at DESC)` |

---

## 참고 — 초기 데이터 타입 선택 이유

| 컬럼 | 타입 | 이유 |
|------|------|------|
| 가격 | `DECIMAL(20,4)` | 부동소수점 오차 없이 정확한 금액 저장 |
| 수량 (코인) | `DECIMAL(20,8)` | BTC 등 소수점 8자리까지 |
| 거래량 | `DECIMAL(24,4)` | 리플 등 대량 거래 시 overflow 방지 |
| 손익률 | `DECIMAL(10,4)` | `-100.0000 ~ 999.9999 %` |
| 주문 ID | `VARCHAR(64)` | 업비트 UUID 형식 (36자) |
