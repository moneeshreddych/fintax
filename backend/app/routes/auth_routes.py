import re
from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from app.database import get_db_connection

auth_bp = Blueprint('auth', __name__)

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")

PAN_TYPE_MAP = {
    "P": "Individual",
    "H": "HUF",
    "C": "Company",
    "F": "Firm",
    "A": "AOP",
    "T": "Trust"
}

def validate_pan_format(pan: str) -> dict:
    pan = pan.strip().upper()
    if len(pan) != 10 or not PAN_REGEX.match(pan):
        return {"is_valid": False, "error": "Invalid PAN format."}
    entity_char = pan[3]
    return {
        "is_valid": True,
        "pan": pan,
        "entity_type": PAN_TYPE_MAP.get(entity_char, "Unknown")
    }

@auth_bp.route('/api/verify-pan', methods=['POST'])
def verify_pan():
    body = request.get_json(silent=True) or {}
    pan = str(body.get('pan', '')).strip().upper()
    name = str(body.get('name', '')).strip()

    v_res = validate_pan_format(pan)
    if not v_res['is_valid']:
        return jsonify({"success": False, "errors": {"pan": v_res['error']}}), 400

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE pan = ?", (pan,))
        user = cursor.fetchone()

        if user:
            # User found
            db_acc = user['account_type']
            page_map = {
                "Individual": "individual.html",
                "HUF": "huf.html",
                "Chartered Accountant": "chartedaccount.html",
                "Company": "company.html"
            }
            redirect_url = page_map.get(db_acc, "individual.html")
            
            return jsonify({
                "success": True,
                "data": {
                    "pan": v_res['pan'],
                    "name": user['name'],
                    "entity_type": v_res['entity_type'],
                    "redirect": redirect_url
                }
            })
        else:
            # User not found -> go to signup
            return jsonify({
                "success": True,
                "message": "PAN not registered.",
                "data": {
                    "pan": v_res['pan'],
                    "name": name,
                    "entity_type": v_res['entity_type'],
                    "redirect": "signup.html"
                }
            })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()

@auth_bp.route('/api/signup', methods=['POST'])
def signup():
    body = request.get_json(silent=True) or {}
    pan = str(body.get("pan", "")).strip().upper()
    name = str(body.get("name", "")).strip()
    mobile = str(body.get("mobile", "")).strip()
    account_type = body.get("account_type", "Individual")
    password = body.get("password", "")
    dob = body.get("dob", "")

    v_res = validate_pan_format(pan)
    if not v_res['is_valid'] or not password:
        return jsonify({"success": False, "message": "Invalid PAN or missing password."}), 400

    hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE pan = ?", (pan,))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "PAN already registered."}), 400

        cursor.execute(
            "INSERT INTO users (pan, name, account_type, dob, mobile, password_hash) VALUES (?, ?, ?, ?, ?, ?)",
            (pan, name, account_type, dob, mobile, hashed_pw)
        )
        conn.commit()

        page_map = {
            "Individual": "individual.html",
            "HUF": "huf.html",
            "Chartered Accountant": "chartedaccount.html",
            "Company": "company.html"
        }
        redirect_url = page_map.get(account_type, "individual.html")
        
        return jsonify({
            "success": True, 
            "message": "Account created successfully!", 
            "data": {"redirect": redirect_url}
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()

@auth_bp.route('/api/login', methods=['POST'])
def login():
    body = request.get_json(silent=True) or {}
    pan = str(body.get("pan", "")).strip().upper()
    password = body.get("password", "")

    if not pan or not password:
        return jsonify({"success": False, "message": "Missing credentials"}), 400

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE pan = ?", (pan,))
        user = cursor.fetchone()

        if user and user['password_hash'] and check_password_hash(user['password_hash'], password):
            page_map = {
                "Individual": "individual.html",
                "HUF": "huf.html",
                "Chartered Accountant": "chartedaccount.html",
                "Company": "company.html"
            }
            redirect_url = page_map.get(user['account_type'], "individual.html")
            
            return jsonify({
                "success": True,
                "data": {
                    "pan": user['pan'],
                    "name": user['name'],
                    "account_type": user['account_type'],
                    "redirect": redirect_url
                }
            })
        else:
            return jsonify({"success": False, "message": "Invalid PAN or password."}), 401
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()
