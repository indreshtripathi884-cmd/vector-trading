-- Production schema - 7-day candle retention, predictions, flash, skills
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Market instruments
CREATE TABLE IF NOT EXISTS instruments (
  symbol TEXT PRIMARY KEY,
  display_name TEXT NOT NULL,
  pip_size REAL NOT NULL,
  is_active BOOLEAN DEFAULT true
);

-- Historical candles - 7-day rolling
CREATE TABLE IF NOT EXISTS candles (
  symbol TEXT NOT NULL,
  interval TEXT NOT NULL, -- 10s, 1m, 5m, 15m, 30m, 1h, 4h
  open REAL NOT NULL CHECK (open > 0),
  high REAL NOT NULL CHECK (high > 0),
  low REAL NOT NULL CHECK (low > 0),
  close REAL NOT NULL CHECK (close > 0),
  volume REAL,
  candle_time TIMESTAMPTZ NOT NULL,
  source TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  PRIMARY KEY (symbol, interval, candle_time)
);
CREATE INDEX IF NOT EXISTS idx_candles_time ON candles (symbol, interval, candle_time DESC);
-- 7-day retention job: DELETE FROM candles WHERE candle_time < NOW() - INTERVAL '7 days'

-- Active predictions (countdown)
CREATE TABLE IF NOT EXISTS predictions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  symbol TEXT NOT NULL REFERENCES instruments(symbol),
  type TEXT NOT NULL CHECK (type IN ('AI','FLASH')),
  direction TEXT NOT NULL CHECK (direction IN ('BUY','SELL','ABOVE','BELOW')),
  entry_price REAL NOT NULL,
  entry_time TIMESTAMPTZ NOT NULL,
  duration_minutes REAL NOT NULL CHECK (duration_minutes IN (0.5,1,3,5,15,30)),
  expiry_time TIMESTAMPTZ NOT NULL,
  confidence REAL NOT NULL CHECK (confidence >=0 AND confidence <=100),
  skill_ids INTEGER[] NOT NULL,
  evidence JSONB NOT NULL,
  model_version TEXT NOT NULL,
  source TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','SETTLED','CANCELLED','PENDING','UNVERIFIED')),
  created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_predictions_symbol ON predictions (symbol, status, entry_time DESC);

-- Completed predictions (immutable after settlement)
CREATE TABLE IF NOT EXISTS prediction_results (
  prediction_id UUID PRIMARY KEY REFERENCES predictions(id),
  expiry_price REAL,
  outcome TEXT CHECK (outcome IN ('WIN','LOSS','FLAT','PENDING','UNVERIFIED')),
  settled_at TIMESTAMPTZ,
  verified BOOLEAN DEFAULT false,
  reason TEXT
);

-- Flash history (separate, 10 latest)
CREATE TABLE IF NOT EXISTS flash_predictions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  symbol TEXT NOT NULL,
  direction TEXT NOT NULL,
  entry_price REAL NOT NULL,
  entry_time TIMESTAMPTZ NOT NULL,
  duration_minutes REAL NOT NULL CHECK (duration_minutes >=1 AND duration_minutes <=30),
  expiry_time TIMESTAMPTZ NOT NULL,
  expiry_price REAL,
  votes INTEGER NOT NULL CHECK (votes >=0 AND votes <=20),
  agreement REAL NOT NULL,
  outcome TEXT,
  evidence JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Skill performance (1-33 + 39)
CREATE TABLE IF NOT EXISTS skill_performance (
  skill_id INTEGER NOT NULL CHECK (skill_id BETWEEN 1 AND 39),
  symbol TEXT NOT NULL,
  formation_hash TEXT NOT NULL,
  interval TEXT NOT NULL,
  wins INTEGER DEFAULT 0,
  losses INTEGER DEFAULT 0,
  flats INTEGER DEFAULT 0,
  weight REAL DEFAULT 1.0 CHECK (weight >0 AND weight <=2),
  fails INTEGER DEFAULT 0,
  last_update TIMESTAMPTZ DEFAULT NOW(),
  PRIMARY KEY (skill_id, symbol, formation_hash)
);

-- Skill 39 learning log (Rule 4)
CREATE TABLE IF NOT EXISTS skill_learning_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  skill_id INTEGER NOT NULL,
  symbol TEXT NOT NULL,
  formation_hash TEXT NOT NULL,
  adjustment TEXT NOT NULL, -- e.g., "weight 1.0 -> 0.92"
  reason TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Market connection status
CREATE TABLE IF NOT EXISTS market_status (
  symbol TEXT PRIMARY KEY,
  is_connected BOOLEAN NOT NULL,
  last_candle_time TIMESTAMPTZ,
  last_price REAL,
  stale BOOLEAN DEFAULT false,
  error TEXT,
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Notifications (genuine events only)
CREATE TABLE IF NOT EXISTS notifications (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  type TEXT NOT NULL CHECK (type IN ('PREDICTION_GENERATED','PREDICTION_COMPLETED','FLASH_DETECTED','MARKET_CLOSED','MARKET_REOPENED','CONNECTION_LOST','CONNECTION_RESTORED','INSUFFICIENT_DATA','ANALYSIS_FAILED')),
  symbol TEXT,
  message TEXT NOT NULL,
  is_read BOOLEAN DEFAULT false,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- User preferences (profile)
CREATE TABLE IF NOT EXISTS user_prefs (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Seed instruments
INSERT INTO instruments (symbol, display_name, pip_size) VALUES
('EUR/USD','Euro / US Dollar',0.00001),
('GBP/USD','British Pound / US Dollar',0.00001),
('USD/JPY','US Dollar / Japanese Yen',0.001),
('AUD/USD','Australian Dollar / US Dollar',0.00001),
('USD/CAD','US Dollar / Canadian Dollar',0.00001),
('EUR/GBP','Euro / British Pound',0.00001),
('GBP/JPY','British Pound / Japanese Yen',0.001),
('CHF/JPY','Swiss Franc / Japanese Yen',0.001),
('EUR/CAD','Euro / Canadian Dollar',0.00001),
('GBP/CHF','British Pound / Swiss Franc',0.00001),
('GBP/NZD','British Pound / New Zealand Dollar',0.00001),
('NZD/USD','New Zealand Dollar / US Dollar',0.00001),
('BTC/USD','Bitcoin / US Dollar',0.01)
ON CONFLICT (symbol) DO NOTHING;
