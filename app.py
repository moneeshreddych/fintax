"""
FinTax – Flask Backend
Handles PAN verification, DOB validation, and serves the landing/login pages.
"""

import re
import os
import mysql.connector
from mysql.connector import Error
from datetime import date, datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
import hashlib
import json
from backend.app.tax_logic import calculate_individual_tax, calculate_huf_tax, calculate_company_tax, calculate_gst

load_dotenv()

app = Flask(__name__, static_folder=".")
CORS(app)  # allow the HTML pages (served locally) to call the API

# ---------------------------------------------------------------------------
# Database Initialization
# ---------------------------------------------------------------------------

def init_db():
    db_host = os.getenv("DB_HOST", "localhost")
    db_user = os.getenv("DB_USER", "root")
    db_pass = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "fintax")
    try:
        conn = mysql.connector.connect(host=db_host, user=db_user, password=db_pass)
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
        cursor.execute(f"USE {db_name}")
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                pan VARCHAR(10) UNIQUE NOT NULL,
                account_type VARCHAR(50) NOT NULL,
                dob VARCHAR(20),
                mobile VARCHAR(15),
                password_hash VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Patch existing table if it was created before the schema update
        try: cursor.execute("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)")
        except: pass
        
        try: cursor.execute("ALTER TABLE users ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
        except: pass
        
        cursor.execute("""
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
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INT PRIMARY KEY,
                full_name VARCHAR(255),
                default_regime ENUM('NEW', 'OLD') DEFAULT 'NEW',
                financial_year VARCHAR(10) DEFAULT '2024-25',
                residential_status VARCHAR(50) DEFAULT 'Resident',
                age_category VARCHAR(50) DEFAULT 'Normal',
                auto_recommend BOOLEAN DEFAULT TRUE,
                income_salary BOOLEAN DEFAULT TRUE,
                income_business BOOLEAN DEFAULT FALSE,
                income_capital_gains BOOLEAN DEFAULT FALSE,
                apply_std_deduction BOOLEAN DEFAULT TRUE,
                smart_suggestions BOOLEAN DEFAULT TRUE,
                two_factor BOOLEAN DEFAULT FALSE,
                mask_sensitive_data BOOLEAN DEFAULT FALSE,
                notif_email BOOLEAN DEFAULT TRUE,
                notif_sms BOOLEAN DEFAULT TRUE,
                notif_deadline BOOLEAN DEFAULT TRUE,
                notif_refund BOOLEAN DEFAULT TRUE,
                auto_fetch_ais BOOLEAN DEFAULT FALSE,
                data_retention_years INT DEFAULT 7,
                theme VARCHAR(20) DEFAULT 'dark',
                currency_format VARCHAR(10) DEFAULT 'INR',
                number_format VARCHAR(20) DEFAULT 'Lakh',
                animations_enabled BOOLEAN DEFAULT TRUE,
                ai_autofill BOOLEAN DEFAULT TRUE,
                ai_optimization BOOLEAN DEFAULT TRUE,
                ai_risk_alerts BOOLEAN DEFAULT TRUE,
                default_itr VARCHAR(10) DEFAULT 'ITR-1',
                filing_mode VARCHAR(20) DEFAULT 'Self',
                subscription_plan VARCHAR(20) DEFAULT 'Free',
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        # Insert dummy data if empty so the user can test the 'user exists' flow securely
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            dummy_users = [
                ("ABCDE1234F", "Individual"),
                ("CXYPH9876G", "HUF"),
                ("BXQPA1234F", "Chartered Accountant"),
                ("AABCT1234E", "Company")
            ]
            cursor.executemany("INSERT INTO users (pan, account_type) VALUES (%s, %s)", dummy_users)
            conn.commit()
            print("Database initialized and populated with test PANs.")
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"DB Init Error: {e}")

init_db()

def get_db_connection():
    try:
        return mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "fintax")
        )
    except Error:
        return None

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")
MIN_AGE = 18  # years

# PAN type lookup  (4th character encodes the entity type)
PAN_TYPE_MAP = {
    "P": "Individual",
    "H": "Hindu Undivided Family (HUF)",
    "C": "Company",
    "F": "Firm / LLP",
    "A": "Association of Persons (AOP)",
    "T": "Trust",
    "B": "Body of Individuals (BOI)",
    "L": "Local Authority",
    "J": "Artificial Juridical Person",
    "G": "Government Entity",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def validate_pan_format(pan: str) -> dict:
    """Return a dict with is_valid, entity_type, error."""
    pan = pan.strip().upper()
    if not pan:
        return {"is_valid": False, "error": "PAN number is required."}
    if len(pan) != 10:
        return {"is_valid": False, "error": f"PAN must be exactly 10 characters (got {len(pan)})."}
    if not PAN_REGEX.match(pan):
        return {
            "is_valid": False,
            "error": "Invalid PAN format. Expected format: ABCDE1234F",
        }
    entity_char = pan[3]
    entity_type = PAN_TYPE_MAP.get(entity_char, "Unknown")
    return {
        "is_valid": True,
        "pan": pan,
        "entity_type": entity_type,
        "holder_initial": pan[4],  # 5th char = first letter of holder surname
    }

def hash_pwd(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def validate_dob(day: str, month: str, year: str) -> dict:
    """Validate DOB and enforce minimum age of 18 years."""
    try:
        dob = date(int(year), int(month), int(day))
    except (ValueError, TypeError):
        return {"is_valid": False, "error": "Invalid date of birth."}

    today = date.today()
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    if dob > today:
        return {"is_valid": False, "error": "Date of birth cannot be in the future."}
    if age < MIN_AGE:
        return {
            "is_valid": False,
            "error": f"You must be at least {MIN_AGE} years old to use FinTax.",
        }
    if age > 120:
        return {"is_valid": False, "error": "Please enter a valid date of birth."}

    return {"is_valid": True, "age": age, "dob_formatted": dob.strftime("%d %B %Y")}


def validate_mobile(mobile: str) -> dict:
    mobile = re.sub(r"\s+", "", mobile)
    if not mobile:
        return {"is_valid": False, "error": "Mobile number is required."}
    if not re.match(r"^[6-9]\d{9}$", mobile):
        return {
            "is_valid": False,
            "error": "Enter a valid 10-digit Indian mobile number (starting with 6–9).",
        }
    return {"is_valid": True, "mobile": mobile}


# ---------------------------------------------------------------------------
# Routes – Static Pages
# ---------------------------------------------------------------------------

@app.route("/")
@app.route("/landing.html")
def index():
    return send_from_directory(".", "landing.html")

@app.route("/login")
@app.route("/login.html")
def login(): return send_from_directory(".", "login.html")

@app.route("/signup.html")
def signup(): return send_from_directory(".", "signup.html")

@app.route("/individual.html")
def individual(): return send_from_directory(".", "individual.html")

@app.route("/huf.html")
def huf(): return send_from_directory(".", "huf.html")

@app.route("/chartedaccount.html")
def chartedaccount(): return send_from_directory(".", "chartedaccount.html")

@app.route("/company.html")
def company(): return send_from_directory(".", "company.html")


# ---------------------------------------------------------------------------
# API Routes
# ---------------------------------------------------------------------------

@app.route("/api/verify-pan", methods=["POST"])
def verify_pan():
    """
    POST /api/verify-pan
    Body (JSON):
      {
        "pan":    "ABCDE1234F",
        "day":    "15",
        "month":  "8",
        "year":   "1995",
        "mobile": "9876543210",
        "name":   "Rahul Sharma"       (optional)
      }

    Response (JSON):
      {
        "success": true/false,
        "message": "...",
        "data": { ... }          # only on success
        "errors": { ... }        # only on failure
      }
    """
    body = request.get_json(silent=True) or {}

    pan    = str(body.get("pan", "")).strip().upper()
    day    = body.get("day", "")
    month  = body.get("month", "")
    year   = body.get("year", "")
    mobile = str(body.get("mobile", "")).strip()
    name   = str(body.get("name", "")).strip()

    errors = {}

    # --- PAN ---
    pan_result = validate_pan_format(pan)
    if not pan_result["is_valid"]:
        errors["pan"] = pan_result["error"]


    # --- Name (optional but must not be empty if provided) ---
    if name and len(name) < 3:
        errors["name"] = "Please enter your full name."

    if errors:
        return jsonify({"success": False, "message": "Validation failed.", "errors": errors}), 400

    # If all basic validations pass, check the database!
    conn = get_db_connection()
    if conn is None:
        return jsonify({"success": False, "message": "Database Offline. Install/Start MySQL on localhost."}), 500
        
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE pan = %s", (pan_result["pan"],))
        user = cursor.fetchone()
        
        if user:
            # User exists in DB! Route to specific portal based on DB or form account type
            db_acc = user.get("account_type") or name
            page_map = {
                "Individual": "individual.html",
                "HUF": "huf.html",
                "Chartered Accountant": "chartedaccount.html",
                "Company": "company.html"
            }
            redirect_url = page_map.get(db_acc, "individual.html")
            msg = f"User found! Redirecting to {db_acc} portal..."
        else:
            # User does NOT exist in DB
            redirect_url = "signup.html"
            msg = "PAN not registered. Redirecting to Signup..."
            
    except Error as e:
        return jsonify({"success": False, "message": "Database query error", "errors": {"db": str(e)}}), 500
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

    return jsonify({
        "success": True,
        "message": msg,
        "data": {
            "pan":         pan_result["pan"],
            "entity_type": pan_result["entity_type"],
            "name":        name or None,
            "redirect":    redirect_url,
        },
    }), 200

@app.route("/api/signup", methods=["POST"])
def api_signup():
    body = request.get_json(silent=True) or {}
    pan = str(body.get("pan", "")).strip().upper()
    name = str(body.get("name", "")).strip()
    mobile = str(body.get("mobile", "")).strip()
    day = str(body.get("day", "")).zfill(2)
    month = str(body.get("month", "")).zfill(2)
    year = str(body.get("year", ""))
    account_type = body.get("account_type", "Individual")
    password = body.get("password", "")
    
    if len(pan) != 10 or not password:
        return jsonify({"success": False, "message": "Invalid PAN or missing password."}), 400
        
    dob_str = f"{year}-{month}-{day}" if year and month and day else None
    
    conn = get_db_connection()
    if conn is None:
        return jsonify({"success": False, "message": "Database Offline."}), 500
        
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE pan = %s", (pan,))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "PAN already registered. Please login instead."}), 400
            
        query = "INSERT INTO users (pan, account_type, dob, mobile, password_hash) VALUES (%s, %s, %s, %s, %s)"
        cursor.execute(query, (pan, account_type, dob_str, mobile, hash_pwd(password)))
        conn.commit()
        
        page_map = {
            "Individual": "individual.html",
            "HUF": "huf.html",
            "Chartered Accountant": "chartedaccount.html",
            "Company": "company.html"
        }
        redirect_url = page_map.get(account_type, "individual.html")
        
        return jsonify({"success": True, "message": "Account created successfully!", "data": {"redirect": redirect_url}}), 200
    except Error as e:
        return jsonify({"success": False, "message": f"Server error: {str(e)}"}), 500
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

@app.route("/api/pan-info", methods=["GET"])
def pan_info():
    """
    GET /api/pan-info?pan=ABCDE1234F
    Quick PAN format check & entity type lookup (no DOB required).
    """
    pan = request.args.get("pan", "").strip().upper()
    result = validate_pan_format(pan)
    if not result["is_valid"]:
        return jsonify({"success": False, "error": result["error"]}), 400
    return jsonify({
        "success":     True,
        "pan":         result["pan"],
        "entity_type": result["entity_type"],
    }), 200


@app.route("/api/calculate-tax", methods=["POST"])
def calculate_tax():
    body = request.get_json(silent=True) or {}
    entity_type = body.get('entity_type', 'Individual')
    regime = body.get('regime', 'NEW')
    
    # Common inputs
    gti = float(body.get('income', 0))
    deductions = body.get('deductions', {})
    
    # Entity specific
    is_salaried = bool(body.get('is_salaried', False))
    company_rate = body.get('company_rate', 25)
    disallowed = float(body.get('disallowed', 0))
    pan = body.get('pan', None)
    
    result = {}
    try:
        if entity_type == 'Individual' or entity_type == 'Chartered Accountant':
            result = calculate_individual_tax(regime, gti, deductions, is_salaried)
        elif entity_type == 'HUF':
            result = calculate_huf_tax(regime, gti, deductions)
        elif entity_type == 'Company':
            total_ded_company = float(deductions.get('total', 0)) if isinstance(deductions, dict) else float(deductions)
            result = calculate_company_tax(company_rate, gti, disallowed, total_ded_company)
        else:
            return jsonify({"success": False, "message": "Unsupported entity type"}), 400

        # Save to DB if PAN is provided
        if pan:
            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("SELECT id FROM users WHERE pan = %s", (pan,))
                    user = cursor.fetchone()
                    if user:
                        user_id = user['id']
                        fy = "2024-25" 
                        total_ded_all = result.get('std_ded', 0) + result.get('total_ded', 0)
                        cursor.execute(
                            "INSERT INTO tax_records (user_id, financial_year, gross_income, deductions, net_taxable, total_tax, regime) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                            (user_id, fy, gti, total_ded_all, result.get('net_taxable', 0), result.get('total_tax', 0), regime)
                        )
                        conn.commit()
                except Error as e:
                    print(f"Tax record save error: {e}")
                finally:
                    conn.close()

        return jsonify({"success": True, "data": result})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@app.route("/api/calculate-gst", methods=["POST"])
def calc_gst_route():
    body = request.get_json(silent=True) or {}
    amount = float(body.get('amount', 0))
    rate = float(body.get('rate', 18))
    gst_type = body.get('type', 'intra') 
    
    is_inter = (gst_type == 'inter')
    
    try:
        result = calculate_gst(amount, rate, is_inter)
        return jsonify({
            "success": True,
            "data": result
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@app.route("/api/tax-history", methods=["GET"])
def get_tax_history():
    pan = request.args.get("pan", "").strip().upper()
    if not pan:
        return jsonify({"success": False, "message": "PAN is required"}), 400
    
    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "message": "Database offline"}), 500
        
    try:
        cursor = conn.cursor(dictionary=True)
        # Fetch user ID first
        cursor.execute("SELECT id FROM users WHERE pan = %s", (pan,))
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": True, "data": []}) # No user, no history
            
        user_id = user['id']
        cursor.execute(
            "SELECT financial_year, gross_income, deductions, net_taxable, total_tax, regime, created_at FROM tax_records WHERE user_id = %s ORDER BY created_at DESC",
            (user_id,)
        )
        records = cursor.fetchall()
        
        # Convert datetime to string for JSON serialization
        for r in records:
            if r['created_at']:
                r['created_at'] = r['created_at'].strftime("%Y-%m-%d %H:%M:%S")

        return jsonify({"success": True, "data": records})
    except Error as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

@app.route("/api/settings", methods=["GET"])
def get_settings():
    pan = request.args.get("pan", "").strip().upper()
    if not pan:
        return jsonify({"success": False, "message": "PAN is required"}), 400
    
    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "message": "Database offline"}), 500
        
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE pan = %s", (pan,))
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404
            
        user_id = user['id']
        cursor.execute("SELECT * FROM user_settings WHERE user_id = %s", (user_id,))
        settings = cursor.fetchone()
        
        if not settings:
            # Create default settings if not exists
            cursor.execute("INSERT INTO user_settings (user_id) VALUES (%s)", (user_id,))
            conn.commit()
            cursor.execute("SELECT * FROM user_settings WHERE user_id = %s", (user_id,))
            settings = cursor.fetchone()
            
        return jsonify({"success": True, "data": settings})
    except Error as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

@app.route("/api/settings/update", methods=["POST"])
def update_settings():
    body = request.get_json(silent=True) or {}
    pan = body.get("pan", "").strip().upper()
    settings_data = body.get("settings", {})
    
    if not pan:
        return jsonify({"success": False, "message": "PAN is required"}), 400
        
    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "message": "Database offline"}), 500
        
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE pan = %s", (pan,))
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404
            
        user_id = user['id']
        
        # Prepare dynamic update query
        set_clause = []
        params = []
        valid_columns = [
            'full_name', 'default_regime', 'financial_year', 'residential_status', 
            'age_category', 'auto_recommend', 'income_salary', 'income_business', 
            'income_capital_gains', 'apply_std_deduction', 'smart_suggestions', 
            'two_factor', 'mask_sensitive_data', 'notif_email', 'notif_sms', 
            'notif_deadline', 'notif_refund', 'auto_fetch_ais', 'data_retention_years', 
            'theme', 'currency_format', 'number_format', 'animations_enabled', 
            'ai_autofill', 'ai_optimization', 'ai_risk_alerts', 'default_itr', 
            'filing_mode', 'subscription_plan'
        ]
        
        for key, value in settings_data.items():
            if key in valid_columns:
                set_clause.append(f"{key} = %s")
                params.append(value)
            
        if not set_clause:
            return jsonify({"success": True, "message": "Nothing to update"})
            
        params.append(user_id)
        query = f"UPDATE user_settings SET {', '.join(set_clause)} WHERE user_id = %s"
        cursor.execute(query, tuple(params))
        conn.commit()
        
        return jsonify({"success": True, "message": "Settings updated successfully"})
    except Exception as e:
        print(f"Settings Update Error: {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  FinTax running at  http://localhost:{port}/\n")
    app.run(debug=True, port=port)
    
