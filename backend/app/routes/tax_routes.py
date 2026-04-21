import json
from flask import Blueprint, request, jsonify
from app.tax_logic import calculate_individual_tax, calculate_huf_tax, calculate_company_tax, calculate_gst
from app.database import get_db_connection

tax_bp = Blueprint('tax', __name__)

@tax_bp.route('/api/calculate-tax', methods=['POST'])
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
    pan = body.get('pan', None)  # Optional, for DB tracking
    
    result = {}

    try:
        if entity_type == 'Individual' or entity_type == 'Chartered Accountant':
            result = calculate_individual_tax(regime, gti, deductions, is_salaried)
        elif entity_type == 'HUF':
            result = calculate_huf_tax(regime, gti, deductions)
        elif entity_type == 'Company':
            # Use gti as profit, deductions total as deductions
            total_ded_company = float(deductions.get('total', 0)) if isinstance(deductions, dict) else float(deductions)
            result = calculate_company_tax(company_rate, gti, disallowed, total_ded_company)
        else:
            return jsonify({"success": False, "message": "Unsupported entity type"}), 400

        # Optional: Save history to database if pan is provided (implies logged in)
        if pan:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM users WHERE pan = ?", (pan,))
            user = cursor.fetchone()
            if user:
                user_id = user['id']
                cursor.execute(
                    "INSERT INTO tax_records (user_id, income, deductions, tax_result, regime) VALUES (?, ?, ?, ?, ?)",
                    (user_id, gti, sum(deductions.values()) if isinstance(deductions, dict) else deductions, json.dumps(result), regime)
                )
                conn.commit()
            conn.close()

        return jsonify({
            "success": True,
            "data": result
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@tax_bp.route('/api/calculate-gst', methods=['POST'])
def calc_gst_route():
    body = request.get_json(silent=True) or {}
    amount = float(body.get('amount', 0))
    rate = float(body.get('rate', 18))
    gst_type = body.get('type', 'intra')  # 'intra' (CGST/SGST) or 'inter' (IGST)
    
    is_inter = (gst_type == 'inter')
    
    try:
        result = calculate_gst(amount, rate, is_inter)
        return jsonify({
            "success": True,
            "data": result
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
