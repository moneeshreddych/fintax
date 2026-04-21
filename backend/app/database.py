import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'fintax.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create Users Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pan TEXT UNIQUE NOT NULL,
                name TEXT,
                account_type TEXT NOT NULL,
                dob TEXT,
                mobile TEXT,
                password_hash TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create Tax Records/Returns Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tax_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                income REAL DEFAULT 0.00,
                deductions REAL DEFAULT 0.00,
                tax_result TEXT, -- JSON breakdown of tax calculation
                regime TEXT DEFAULT 'NEW',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        # Insert dummy data if empty so the user can test the 'user exists' flow securely
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            dummy_users = [
                ("ABCDE1234F", "Dummy User", "Individual"),
                ("CXYPH9876G", "Dummy HUF", "HUF"),
                ("BXQPA1234F", "Dummy CA", "Chartered Accountant"),
                ("AABCT1234E", "Dummy Corp", "Company")
            ]
            cursor.executemany("INSERT INTO users (pan, name, account_type) VALUES (?, ?, ?)", dummy_users)
            print("Database initialized and populated with test PANs.")
            
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"DB Init Error: {e}")

if __name__ == "__main__":
    init_db()
