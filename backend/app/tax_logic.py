import math

def calculate_individual_tax(regime, gti, deductions, is_salaried):
    std_ded = 0
    total_ded = 0
    
    # deductions comes as a dict/list of values, typically: {"c": 80c_amt, "d": 80d_amt}
    ded_c = float(deductions.get('c', 0))
    ded_d = float(deductions.get('d', 0))
    
    if regime == 'NEW':
        std_ded = 75000 if is_salaried else 0  # FY 24-25 Budget Change
        total_ded = 0  # No 80C/80D
    else:
        std_ded = 50000 if is_salaried else 0
        total_ded = min(ded_c, 150000) + min(ded_d, 50000)  # Caps

    net_taxable = max(0, gti - std_ded - total_ded)
    
    # Round to nearest 10
    net_taxable = round(net_taxable / 10) * 10

    tax = 0
    rebate = 0

    if regime == 'NEW':
        # New Slabs FY 24-25
        if net_taxable > 1500000: tax += (net_taxable - 1500000) * 0.30
        if net_taxable > 1200000: tax += (min(net_taxable, 1500000) - 1200000) * 0.20
        if net_taxable > 1000000: tax += (min(net_taxable, 1200000) - 1000000) * 0.15
        if net_taxable > 700000:  tax += (min(net_taxable, 1000000) - 700000) * 0.10
        if net_taxable > 300000:  tax += (min(net_taxable, 700000) - 300000) * 0.05

        # Rebate 87A: Up to 7L, max 25k
        if net_taxable <= 700000:
            rebate = min(tax, 25000)
    else:
        # Old Slabs (<60 yrs)
        if net_taxable > 1000000: tax += (net_taxable - 1000000) * 0.30
        if net_taxable > 500000:  tax += (min(net_taxable, 1000000) - 500000) * 0.20
        if net_taxable > 250000:  tax += (min(net_taxable, 500000) - 250000) * 0.05

        # Rebate 87A: Up to 5L, max 12.5k
        if net_taxable <= 500000:
            rebate = min(tax, 12500)

    tax_after_rebate = max(0, tax - rebate)
    cess = tax_after_rebate * 0.04
    total_tax = tax_after_rebate + cess

    return {
        "gti": gti,
        "std_ded": std_ded,
        "total_ded": total_ded,
        "net_taxable": net_taxable,
        "tax_raw": tax,
        "rebate": rebate,
        "cess": cess,
        "total_tax": total_tax
    }


def calculate_huf_tax(regime, gti, deductions):
    # HUF is same as Individual but never salaried, hence no standard deduction
    return calculate_individual_tax(regime, gti, deductions, is_salaried=False)


def calculate_company_tax(rate_percent, profit, disallowed, deductions):
    taxable = max(0, profit + disallowed - deductions)
    base_tax = taxable * (float(rate_percent) / 100.0)

    # Surcharge logic for Domestic Company
    surcharge = 0
    surcharge_rate = 0
    if taxable > 100000000:
        surcharge_rate = 0.12  # >10Cr
    elif taxable > 10000000:
        surcharge_rate = 0.07  # >1Cr
        
    surcharge = base_tax * surcharge_rate

    cess = (base_tax + surcharge) * 0.04
    total_tax = base_tax + surcharge + cess

    return {
        "profit": profit,
        "disallowed": disallowed,
        "deductions": deductions,
        "net_taxable": taxable,
        "base_tax": base_tax,
        "surcharge": surcharge,
        "cess": cess,
        "total_tax": total_tax
    }

def calculate_gst(amount, rate, is_inter_state):
    """
    Amount can be treated as base amount before GST, or total invoice amount (we assume base amount).
    """
    gst_decimal = float(rate) / 100.0
    gst_amount = float(amount) * gst_decimal
    total_invoice = float(amount) + gst_amount
    
    breakdown = {}
    if is_inter_state:
        # IGST
        breakdown = {
            "igst_rate": float(rate),
            "igst_amount": gst_amount,
            "cgst_amount": 0,
            "sgst_amount": 0
        }
    else:
        # CGST / SGST split
        half_rate = float(rate) / 2.0
        half_amt = gst_amount / 2.0
        breakdown = {
            "igst_amount": 0,
            "cgst_rate": half_rate,
            "cgst_amount": half_amt,
            "sgst_rate": half_rate,
            "sgst_amount": half_amt
        }

    return {
        "base_amount": float(amount),
        "gst_amount": gst_amount,
        "total_invoice": total_invoice,
        "breakdown": breakdown
    }
