import os
from flask import Flask, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

from app.database import init_db
from app.routes.auth_routes import auth_bp
from app.routes.tax_routes import tax_bp
from app.routes.news_routes import news_bp

load_dotenv()

app = Flask(__name__, static_folder="../../")
CORS(app)

# Initialize Database
init_db()

# Register Blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(tax_bp)
app.register_blueprint(news_bp)

# --- Serving Frontend Pages ---
@app.route("/")
@app.route("/landing.html")
def index():
    return send_from_directory("../../", "landing.html")

@app.route("/signup.html")
def signup(): return send_from_directory("../../", "signup.html")

@app.route("/individual.html")
def individual(): return send_from_directory("../../", "individual.html")

@app.route("/huf.html")
def huf(): return send_from_directory("../../", "huf.html")

@app.route("/chartedaccount.html")
def chartedaccount(): return send_from_directory("../../", "chartedaccount.html")

@app.route("/company.html")
def company(): return send_from_directory("../../", "company.html")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n🚀 FinTax Backend Live! → http://localhost:{port}/\n")
    app.run(debug=True, port=port)
