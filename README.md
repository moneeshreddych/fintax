# FinTax - Intelligent Tax Portal

FinTax is a premium, AI-powered tax filing, real-time refund tracking, and compliance platform. Built with a stunning 3D user-interface running on Vanilla UI patterns and a robust Python backend, it integrates deeply with Indian Tax computation rules.

## Architecture 

### Frontend
- **Languages:** HTML5, CSS3 (Vanilla, Modern Browser Grid/Flex)
- **Aesthetics:** Deep Dark Mode, Glassmorphism `(--bg-card)`, GSAP driven ScrollTrigger interactions, VanillaTilt.js 3D depth, Chart.js Visualizations.
- **Dashboards:** Separate tailored dashboards for `individual.html`, `company.html`, `huf.html`, `chartedaccount.html` featuring seamless SPA-style tab routing.

### Backend
- **Framework:** Python Flask backend (`app.py`).
- **Database:** MySQL relational engine (`mysql-connector-python`).
- **API Flow:** Landing Page makes real-time PAN verifications (`/api/verify-pan`) before directing users gracefully into their specific sub-dashboards.

## Database Schema 
The backend utilizes two core relational tables:
1. `users`: Stores core demographic, encrypted login credentials, and the fundamental PAN token logic.
2. `tax_records`: Stores individual state-snapshots of tax inputs (incomes, deductions, slabs regime toggle) mapped by `financial_year` directly tying to the `users` relation.
See `schema.sql` for structure details.

## Setup & Running Locally

1. **Install Virtual Environment:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

2. **Install Python Packages:**
   ```bash
   pip install flask mysql-connector-python python-dotenv
   ```

3. **Configure MySQL:**
   - Run the included `schema.sql` in your local MySQL instance.
   - Configure your `.env` file credentials.

4. **Launch Application:**
   ```bash
   python app.py
   ```
   Navigate to `http://127.0.0.1:5000/landing.html` to enter the portal securely.
