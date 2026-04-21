CREATE DATABASE IF NOT EXISTS fintax;
USE fintax;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pan VARCHAR(10) UNIQUE NOT NULL,
    account_type VARCHAR(50) NOT NULL,
    dob DATE,
    mobile VARCHAR(15),
    password_hash VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tax_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    financial_year VARCHAR(10) NOT NULL,
    gross_income DECIMAL(15,2) DEFAULT 0.00,
    deductions DECIMAL(15,2) DEFAULT 0.00,
    net_taxable DECIMAL(15,2) DEFAULT 0.00,
    total_tax DECIMAL(15,2) DEFAULT 0.00,
    regime ENUM('NEW', 'OLD') DEFAULT 'NEW',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Indexing for performance
CREATE INDEX idx_user_pan ON users(pan);
CREATE INDEX idx_tax_user ON tax_records(user_id);
