-- YLPay Database Schema
-- Version: 2.0 (with exchange integration and state machine)
-- Compatible with: SQLite (dev), PostgreSQL (prod)

-- ===================== users =====================
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL DEFAULT '',
    is_active BOOLEAN DEFAULT 1,
    is_verified BOOLEAN DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ===================== cards =====================
CREATE TABLE cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    card_number TEXT NOT NULL,          -- AES-256-GCM encrypted
    card_number_hash TEXT NOT NULL,     -- SHA256 for lookup
    type TEXT NOT NULL CHECK (type IN ('debit','credit')),
    last4 TEXT NOT NULL,
    expiry TEXT NOT NULL,               -- YY/MM
    cardholder_name TEXT,               -- encrypted
    issuing_bank TEXT,
    status BOOLEAN DEFAULT 1,           -- active
    is_default BOOLEAN DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX ix_cards_user_id ON cards(user_id);
CREATE INDEX ix_cards_card_number_hash ON cards(card_number_hash);
CREATE INDEX ix_cards_user_default ON cards(user_id, is_default);

-- ===================== wallets =====================
CREATE TABLE wallets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    provider TEXT NOT NULL CHECK (provider IN ('wechat','alipay','unionpay')),
    provider_user_id TEXT NOT NULL,
    provider_user_id_hash TEXT NOT NULL,
    alias TEXT,
    status BOOLEAN DEFAULT 0,           -- bound
    is_default BOOLEAN DEFAULT 0,
    wallet_metadata TEXT,                      -- JSON
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE(user_id, provider, provider_user_id)
);

CREATE INDEX ix_wallets_user_id ON wallets(user_id);
CREATE INDEX ix_wallets_provider_user_id_hash ON wallets(provider_user_id_hash);
CREATE INDEX ix_wallets_user_default ON wallets(user_id, is_default);

-- ===================== transactions =====================
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    card_id INTEGER,
    wallet_id INTEGER,
    amount REAL NOT NULL,
    currency TEXT DEFAULT 'CNY',
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending','settled','failed','refunded')),
    transaction_type TEXT DEFAULT 'payment' CHECK (transaction_type IN ('payment','refund','withdrawal','deposit')),
    reference_id TEXT,
    description TEXT,
    fee REAL DEFAULT 0.0,
    metadata TEXT,                      -- JSON
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    settled_at DATETIME,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE SET NULL,
    FOREIGN KEY (wallet_id) REFERENCES wallets(id) ON DELETE SET NULL
);

CREATE INDEX ix_transactions_user_id ON transactions(user_id);
CREATE INDEX ix_transactions_card_id ON transactions(card_id);
CREATE INDEX ix_transactions_wallet_id ON transactions(wallet_id);
CREATE INDEX ix_transactions_reference_id ON transactions(reference_id);
CREATE INDEX ix_transactions_status ON transactions(status);
CREATE INDEX ix_transactions_created_at ON transactions(created_at);
CREATE INDEX ix_transactions_settled_at ON transactions(settled_at);

-- ===================== crypto_orders =====================
CREATE TABLE crypto_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,

    -- Order amounts
    usdc_amount REAL NOT NULL,
    usdt_amount REAL NOT NULL,
    total_usdt REAL NOT NULL,           -- usdc_amount + usdt_amount

    -- State machine status
    status TEXT DEFAULT 'created' CHECK (status IN (
        'created',
        'submitting',
        'submitted',
        'pending',
        'partially_filled',
        'filled',
        'withdrawing',
        'withdrawal_pending',
        'withdrawal_completed',
        'completed',
        'cancelled',
        'failed',
        'expired'
    )),

    -- Idempotency key for exactly-once semantics
    idempotency_key TEXT NOT NULL UNIQUE,

    -- Exchange integration
    exchange TEXT DEFAULT 'binance',     -- binance, huobi
    symbol TEXT DEFAULT 'USDCUSDT',      -- Trading pair
    exchange_order_id TEXT,              -- Exchange's order ID
    client_order_id TEXT,                -- Our idempotency key sent to exchange

    -- Order execution details
    side TEXT DEFAULT 'BUY',             -- BUY, SELL
    order_type TEXT DEFAULT 'MARKET',    -- MARKET, LIMIT
    price REAL,                          -- Limit price
    orig_qty REAL,                       -- Original quantity
    executed_qty REAL DEFAULT 0.0,       -- Filled quantity
    cummulative_quote_qty REAL DEFAULT 0.0, -- Total quote spent
    avg_price REAL,                      -- Average fill price

    -- Withdrawal info
    withdrawal_id TEXT,                  -- Exchange withdrawal ID
    withdrawal_address TEXT,             -- Target address
    withdrawal_network TEXT,             -- ERC20, TRC20, BEP20, etc.
    withdrawal_tx_hash TEXT,             -- Withdrawal tx hash
    withdrawal_status TEXT,              -- Exchange withdrawal status

    -- Blockchain
    tx_hash TEXT,                        -- Final on-chain tx hash

    -- Timestamps
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    submitted_at DATETIME,
    filled_at DATETIME,
    withdrawal_initiated_at DATETIME,
    withdrawal_confirmed_at DATETIME,
    completed_at DATETIME,

    -- Error tracking
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX ix_crypto_order_user_id ON crypto_orders(user_id);
CREATE INDEX ix_crypto_order_status ON crypto_orders(status);
CREATE INDEX ix_crypto_order_idempotency_key ON crypto_orders(idempotency_key);
CREATE INDEX ix_crypto_order_exchange_order_id ON crypto_orders(exchange_order_id);
CREATE INDEX ix_crypto_order_client_order_id ON crypto_orders(client_order_id);
CREATE INDEX ix_crypto_order_withdrawal_id ON crypto_orders(withdrawal_id);
CREATE INDEX ix_crypto_order_user_status ON crypto_orders(user_id, status);
CREATE INDEX ix_crypto_order_updated_at ON crypto_orders(updated_at);
CREATE INDEX ix_crypto_order_completed_at ON crypto_orders(completed_at);

-- ===================== crypto_order_audit_log =====================
CREATE TABLE crypto_order_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    event TEXT NOT NULL,
    audit_metadata TEXT,                      -- JSON
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES crypto_orders(id) ON DELETE CASCADE
);

CREATE INDEX ix_audit_log_order_id ON crypto_order_audit_log(order_id);
CREATE INDEX ix_audit_log_created_at ON crypto_order_audit_log(created_at);

-- ===================== config =====================
CREATE TABLE config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    description TEXT,
    is_sensitive BOOLEAN DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Default configs
INSERT OR IGNORE INTO config (key, value, description) VALUES
('auto_scheduler', 'OFF', 'Auto scheduler for order processing'),
('receive_address', '0x0000000000000000000000000000000000000000', 'Default crypto receive address'),
('default_exchange', 'binance', 'Default exchange (binance/huobi)'),
('default_symbol', 'USDCUSDT', 'Default trading symbol'),
('default_network', 'ERC20', 'Default withdrawal network'),
('order_timeout_minutes', '30', 'Order fill timeout in minutes'),
('withdrawal_timeout_minutes', '60', 'Withdrawal confirmation timeout in minutes'),
('max_retry_attempts', '3', 'Max retry attempts for exchange operations');

-- ===================== Triggers for updated_at =====================
-- SQLite triggers to auto-update updated_at timestamp

CREATE TRIGGER trigger_users_updated_at
AFTER UPDATE ON users
FOR EACH ROW
BEGIN
    UPDATE users SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trigger_cards_updated_at
AFTER UPDATE ON cards
FOR EACH ROW
BEGIN
    UPDATE cards SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trigger_wallets_updated_at
AFTER UPDATE ON wallets
FOR EACH ROW
BEGIN
    UPDATE wallets SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trigger_transactions_updated_at
AFTER UPDATE ON transactions
FOR EACH ROW
BEGIN
    UPDATE transactions SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trigger_crypto_orders_updated_at
AFTER UPDATE ON crypto_orders
FOR EACH ROW
BEGIN
    UPDATE crypto_orders SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trigger_config_updated_at
AFTER UPDATE ON config
FOR EACH ROW
BEGIN
    UPDATE config SET updated_at = CURRENT_TIMESTAMP WHERE key = NEW.key;
END;

-- ===================== Helper Views =====================

-- Active crypto orders view
CREATE VIEW active_crypto_orders AS
SELECT * FROM crypto_orders
WHERE status IN (
    'created', 'submitting', 'submitted', 'pending',
    'partially_filled', 'filled', 'withdrawing',
    'withdrawal_pending', 'withdrawal_completed'
);

-- Completed orders with full details
CREATE VIEW completed_crypto_orders AS
SELECT
    co.*,
    u.username,
    u.email
FROM crypto_orders co
JOIN users u ON co.user_id = u.id
WHERE co.status = 'completed';

-- User order summary
CREATE VIEW user_order_summary AS
SELECT
    u.id as user_id,
    u.username,
    COUNT(co.id) as total_orders,
    SUM(CASE WHEN co.status = 'completed' THEN 1 ELSE 0 END) as completed_orders,
    SUM(CASE WHEN co.status = 'failed' THEN 1 ELSE 0 END) as failed_orders,
    SUM(CASE WHEN co.status IN ('created','submitting','submitted','pending','partially_filled','filled','withdrawing','withdrawal_pending','withdrawal_completed') THEN 1 ELSE 0 END) as active_orders,
    SUM(CASE WHEN co.status = 'completed' THEN co.total_usdt ELSE 0 END) as total_volume_usdt
FROM users u
LEFT JOIN crypto_orders co ON u.id = co.user_id
GROUP BY u.id, u.username;