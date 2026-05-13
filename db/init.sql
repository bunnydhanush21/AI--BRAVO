-- AI Bravo PostgreSQL Schema
-- FundingPips MT5 Trading System

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ── Trades ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS trades (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket          BIGINT UNIQUE,
    asset           VARCHAR(20) NOT NULL,
    action          VARCHAR(4)  NOT NULL,   -- BUY | SELL
    entry_price     NUMERIC(18,5),
    sl_price        NUMERIC(18,5),
    tp_price        NUMERIC(18,5),
    close_price     NUMERIC(18,5),
    lots            NUMERIC(10,2),
    sl_pips         NUMERIC(10,2),
    tp_pips         NUMERIC(10,2),
    rr_ratio        NUMERIC(6,3),
    risk_pct        NUMERIC(6,3),
    confidence      INTEGER,
    pnl             NUMERIC(18,2),
    commission      NUMERIC(10,2),
    net_pnl         NUMERIC(18,2),
    status          VARCHAR(20) DEFAULT 'open',   -- open | closed | partial
    signal_source   VARCHAR(50),   -- ATLAS | SignalEngine | Manual
    regime          VARCHAR(30),
    order_block     BOOLEAN DEFAULT FALSE,
    liquidity_grab  BOOLEAN DEFAULT FALSE,
    be_moved        BOOLEAN DEFAULT FALSE,
    partial_taken   BOOLEAN DEFAULT FALSE,
    opened_at       TIMESTAMPTZ DEFAULT NOW(),
    closed_at       TIMESTAMPTZ,
    daily_dd_at_open NUMERIC(6,3),
    total_dd_at_open NUMERIC(6,3)
);

CREATE INDEX idx_trades_asset   ON trades(asset);
CREATE INDEX idx_trades_status  ON trades(status);
CREATE INDEX idx_trades_opened  ON trades(opened_at DESC);

-- ── Risk Events ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS risk_events (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type  VARCHAR(50) NOT NULL,  -- HALT | SAFE_MODE | WARN | RESUME
    reason      VARCHAR(200),
    detail      TEXT,
    daily_dd    NUMERIC(6,3),
    total_dd    NUMERIC(6,3),
    resolved    BOOLEAN DEFAULT FALSE,
    ts          TIMESTAMPTZ DEFAULT NOW()
);

-- ── Daily Summaries ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS daily_summaries (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    date            DATE UNIQUE NOT NULL,
    trades_taken    INTEGER DEFAULT 0,
    wins            INTEGER DEFAULT 0,
    losses          INTEGER DEFAULT 0,
    win_rate        NUMERIC(6,3),
    gross_pnl       NUMERIC(18,2),
    commissions     NUMERIC(10,2),
    net_pnl         NUMERIC(18,2),
    max_daily_dd    NUMERIC(6,3),
    total_dd_eod    NUMERIC(6,3),
    starting_balance NUMERIC(18,2),
    ending_balance   NUMERIC(18,2),
    status          VARCHAR(20),  -- SAFE | CAUTION | DANGER | HALTED
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Signal Log ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS signal_log (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    asset       VARCHAR(20),
    action      VARCHAR(4),
    confidence  INTEGER,
    rr_ratio    NUMERIC(6,3),
    executed    BOOLEAN DEFAULT FALSE,
    reject_reason VARCHAR(200),
    ts          TIMESTAMPTZ DEFAULT NOW()
);

-- ── News Events ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS news_events (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    headline    TEXT,
    currency    VARCHAR(10),
    impact      VARCHAR(20),
    event_time  TIMESTAMPTZ,
    blocked_trades INTEGER DEFAULT 0,
    ts          TIMESTAMPTZ DEFAULT NOW()
);
