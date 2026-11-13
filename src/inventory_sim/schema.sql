PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS products (
    product_id          TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    purchase_cost_cents INTEGER NOT NULL CHECK (purchase_cost_cents > 0),
    selling_price_cents INTEGER NOT NULL CHECK (selling_price_cents > 0),
    initial_stock       INTEGER NOT NULL CHECK (initial_stock >= 0)
);

CREATE TABLE IF NOT EXISTS historical_sales (
    sale_date   TEXT NOT NULL,
    product_id  TEXT NOT NULL REFERENCES products (product_id),
    units_sold  INTEGER NOT NULL CHECK (units_sold >= 0),
    PRIMARY KEY (sale_date, product_id)
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT NOT NULL,
    scenario      TEXT NOT NULL,
    policy_name   TEXT NOT NULL,
    policy_params TEXT NOT NULL,
    run_index     INTEGER NOT NULL DEFAULT 0 CHECK (run_index >= 0),
    seed          INTEGER NOT NULL,
    days          INTEGER NOT NULL CHECK (days > 0),
    config_json   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_results (
    run_id                INTEGER NOT NULL REFERENCES simulation_runs (run_id),
    day                   INTEGER NOT NULL CHECK (day >= 1),
    product_id            TEXT NOT NULL REFERENCES products (product_id),
    opening_stock         INTEGER NOT NULL CHECK (opening_stock >= 0),
    arrivals              INTEGER NOT NULL CHECK (arrivals >= 0),
    demand                INTEGER NOT NULL CHECK (demand >= 0),
    units_sold            INTEGER NOT NULL CHECK (units_sold >= 0),
    lost_sales            INTEGER NOT NULL CHECK (lost_sales >= 0),
    closing_stock         INTEGER NOT NULL CHECK (closing_stock >= 0),
    order_quantity        INTEGER NOT NULL CHECK (order_quantity >= 0),
    revenue_cents         INTEGER NOT NULL,
    cogs_cents            INTEGER NOT NULL,
    holding_cost_cents    REAL    NOT NULL,
    ordering_cost_cents   INTEGER NOT NULL,
    PRIMARY KEY (run_id, day, product_id)
);
