CREATE TABLE IF NOT EXISTS entries (
    id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    log_date DATE NOT NULL,
    created_at_utc DATETIME(6) NOT NULL,
    entry VARCHAR(1000) NOT NULL,
    calories DECIMAL(13, 4) UNSIGNED NOT NULL,
    source ENUM('manual', 'preset', 'estimate') NOT NULL,
    INDEX entries_log_date (log_date)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4;
