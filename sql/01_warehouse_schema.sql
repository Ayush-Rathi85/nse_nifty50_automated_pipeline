CREATE TABLE raw_prices (
    ticker TEXT NOT NULL,
    sector TEXT,
    trade_date TEXT NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    adj_close REAL,
    volume INTEGER
);

CREATE TABLE stg_prices (
    ticker TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    adj_close REAL NOT NULL,
    volume INTEGER NOT NULL,
    PRIMARY KEY (ticker, trade_date)
);

CREATE TABLE dim_stock (
    ticker TEXT PRIMARY KEY,
    sector TEXT NOT NULL,
    is_index INTEGER NOT NULL
);

CREATE TABLE dim_date (
    trade_date TEXT PRIMARY KEY,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL
);

CREATE TABLE fact_daily_price (
    ticker TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    adj_close REAL NOT NULL,
    volume INTEGER NOT NULL,
    PRIMARY KEY (ticker, trade_date),
    FOREIGN KEY (ticker) REFERENCES dim_stock(ticker),
    FOREIGN KEY (trade_date) REFERENCES dim_date(trade_date)
);

CREATE TABLE dq_log (
    run_ts TEXT NOT NULL,
    check_name TEXT NOT NULL,
    status TEXT NOT NULL,
    rows_checked INTEGER NOT NULL,
    failed_rows INTEGER NOT NULL,
    notes TEXT
);

CREATE INDEX idx_fact_ticker_date ON fact_daily_price(ticker, trade_date);
CREATE INDEX idx_fact_date ON fact_daily_price(trade_date);
