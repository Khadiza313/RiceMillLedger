"""Rice Mill Ledger backend (Flask + SQLite).
Run:  python app.py   then open  http://127.0.0.1:5000
"""
import os, re, secrets, sqlite3
from contextlib import closing
from datetime import date
from functools import wraps
from flask import Flask, request, jsonify, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "ricemill.db")
KEY_FILE = os.path.join(BASE, "secret.key")
BUY_ITEMS = ("Paddy", "Rice")
STOCK_ITEMS = ("Paddy", "Rice", "Broken Rice", "Bran", "Husk")

if not os.path.exists(KEY_FILE):
    with open(KEY_FILE, "w") as f:
        f.write(secrets.token_hex(32))
app = Flask(__name__, static_folder=os.path.join(BASE, "..", "Frontend"), static_url_path="")
with open(KEY_FILE) as f:
    app.secret_key = f.read()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ---------------------------------------------------------------- database
def db():
    con = sqlite3.connect(DB, isolation_level=None)
    con.row_factory = sqlite3.Row
    return con


def q(sql, args=()):
    with closing(db()) as con:
        return [dict(r) for r in con.execute(sql, args)]


def stock(con):
    s = dict.fromkeys(STOCK_ITEMS, 0.0)
    for r in con.execute("SELECT item, SUM(kg) k FROM purchases GROUP BY item"):
        s[r["item"]] += r["k"]
    for r in con.execute("SELECT item, SUM(kg) k FROM sales GROUP BY item"):
        s[r["item"]] -= r["k"]
    m = con.execute("""SELECT COALESCE(SUM(paddy_kg),0) p, COALESCE(SUM(rice_kg),0) r,
        COALESCE(SUM(broken_kg),0) b, COALESCE(SUM(bran_kg),0) n, COALESCE(SUM(husk_kg),0) h
        FROM millings""").fetchone()
    s["Paddy"] -= m["p"]; s["Rice"] += m["r"]; s["Broken Rice"] += m["b"]
    s["Bran"] += m["n"]; s["Husk"] += m["h"]
    return {k: round(v, 2) for k, v in s.items()}


def change(sql, args=()):
    """Run a change; undo it if stock would go below zero. Returns error text or None."""
    con = db()
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute(sql, args)
        if any(v < 0 for v in stock(con).values()):
            con.execute("ROLLBACK")
            return "Not enough stock for this change"
        con.execute("COMMIT")
        return None
    except sqlite3.Error:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS suppliers (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
    phone TEXT NOT NULL, address TEXT);
CREATE TABLE IF NOT EXISTS purchases (id INTEGER PRIMARY KEY, date TEXT NOT NULL,
    supplier_id INTEGER NOT NULL, item TEXT NOT NULL, kg REAL NOT NULL, rate REAL NOT NULL,
    paid REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS millings (id INTEGER PRIMARY KEY, date TEXT NOT NULL,
    paddy_kg REAL NOT NULL, rice_kg REAL NOT NULL, broken_kg REAL NOT NULL DEFAULT 0,
    bran_kg REAL NOT NULL DEFAULT 0, husk_kg REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY, date TEXT NOT NULL,
    customer_name TEXT NOT NULL, item TEXT NOT NULL, kg REAL NOT NULL, rate REAL NOT NULL,
    paid REAL NOT NULL DEFAULT 0);
"""
with closing(db()) as _c:
    cols = [r["name"] for r in _c.execute("PRAGMA table_info(sales)")]
    if cols and "customer_name" not in cols:      # old layout from an earlier version
        _c.execute("DROP TABLE sales")
    _c.executescript(SCHEMA)


# ---------------------------------------------------------------- helpers
def err(msg, code=400):
    return jsonify(error=msg), code


def body():
    return request.get_json(silent=True) or {}


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if "user" not in session:
            return err("Please login", 401)
        return f(*a, **k)
    return w


def num(d, key):
    try:
        v = float(d.get(key) if d.get(key) not in (None, "") else 0)
    except (TypeError, ValueError):
        raise ValueError("Please enter numbers correctly")
    if not 0 <= v < 1e12:
        raise ValueError("Please enter numbers correctly")
    return v


def day(d):
    try:
        return date.fromisoformat(str(d.get("date", ""))).isoformat()
    except ValueError:
        raise ValueError("Enter a valid date")


def trade(d, items):
    """Read and check kg / rate / paid / item / date."""
    t = dict(date=day(d), kg=num(d, "kg"), rate=num(d, "rate"), paid=num(d, "paid"), item=d.get("item"))
    if t["item"] not in items:
        raise ValueError("Choose a valid item")
    if t["kg"] <= 0 or t["rate"] <= 0:
        raise ValueError("Weight and rate must be more than zero")
    if t["paid"] > round(t["kg"] * t["rate"], 2):
        raise ValueError("Paid amount cannot be more than the total")
    return t


def add_payment(table, i):
    """Pay (purchases) or receive (sales) part of the remaining due of one row."""
    try:
        amount = num(body(), "amount")
    except ValueError as e:
        return err(str(e))
    row = q(f"SELECT kg, rate, paid FROM {table} WHERE id=?", (i,))
    if not row:
        return err("Not found", 404)
    due = round(row[0]["kg"] * row[0]["rate"] - row[0]["paid"], 2)
    if amount <= 0 or amount > due:
        return err(f"Enter an amount between 0 and {due}")
    q(f"UPDATE {table} SET paid = paid + ? WHERE id=?", (amount, i))
    return jsonify(message="Saved")


@app.route("/")
def index():
    return redirect("/Login/login.html")


# ---------------------------------------------------------------- auth
@app.route("/api/register", methods=["POST"])
def register():
    d = body()
    name = str(d.get("name", "")).strip()
    email = str(d.get("email", "")).strip().lower()
    password = str(d.get("password", ""))
    if not name:
        return err("Name is required")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return err("Enter a valid email")
    if len(password) < 8:
        return err("Password must be at least 8 characters")
    if password != str(d.get("confirmPassword", "")):
        return err("Passwords do not match")
    if not d.get("terms"):
        return err("Please accept the terms and conditions")
    try:
        q("INSERT INTO accounts (name, email, password) VALUES (?,?,?)",
          (name, email, generate_password_hash(password)))
    except sqlite3.IntegrityError:
        return err("This email is already registered", 409)
    return jsonify(message="Registration successful"), 201


@app.route("/api/login", methods=["POST"])
def login():
    d = body()
    rows = q("SELECT name, password FROM accounts WHERE email=?", (str(d.get("email", "")).strip().lower(),))
    if not rows or not check_password_hash(rows[0]["password"], str(d.get("password", ""))):
        return err("Wrong email or password", 401)
    session["user"] = rows[0]["name"]
    return jsonify(message="Login successful")


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(message="Logged out")


# ---------------------------------------------------------------- home & stock
@app.route("/api/home")
@login_required
def home():
    today = date.today().isoformat()
    total = lambda t: q(f"SELECT COALESCE(SUM(ROUND(kg*rate,2)),0) v FROM {t} WHERE date=?", (today,))[0]["v"]
    return jsonify(user=session["user"], purchase=total("purchases"), sales=total("sales"))


@app.route("/api/stock")
@login_required
def get_stock():
    with closing(db()) as con:
        return jsonify(stock(con))


# ---------------------------------------------------------------- suppliers
@app.route("/api/suppliers", methods=["GET"])
@login_required
def list_suppliers():
    return jsonify(q("""SELECT s.*, COALESCE((SELECT SUM(ROUND(p.kg*p.rate,2) - p.paid)
        FROM purchases p WHERE p.supplier_id = s.id), 0) AS due FROM suppliers s ORDER BY s.id DESC"""))


@app.route("/api/suppliers", methods=["POST"])
@login_required
def add_supplier():
    d = body()
    name, phone = str(d.get("name", "")).strip(), str(d.get("phone", "")).strip()
    if not name or not phone:
        return err("Name and phone are required")
    q("INSERT INTO suppliers (name, phone, address) VALUES (?,?,?)", (name, phone, str(d.get("address", "")).strip()))
    return jsonify(message="Supplier saved"), 201


@app.route("/api/suppliers/<int:i>", methods=["DELETE"])
@login_required
def delete_supplier(i):
    if q("SELECT 1 FROM purchases WHERE supplier_id=?", (i,)):
        return err("This supplier has purchases, so it cannot be deleted")
    q("DELETE FROM suppliers WHERE id=?", (i,))
    return jsonify(message="Deleted")


# ---------------------------------------------------------------- purchases
@app.route("/api/purchases", methods=["GET"])
@login_required
def list_purchases():
    return jsonify(q("""SELECT p.*, s.name AS supplier_name FROM purchases p
        JOIN suppliers s ON s.id = p.supplier_id ORDER BY p.date DESC, p.id DESC"""))


@app.route("/api/purchases", methods=["POST"])
@login_required
def add_purchase():
    d = body()
    try:
        t = trade(d, BUY_ITEMS)
        sid = int(d.get("supplier_id"))
    except (TypeError, ValueError) as e:
        return err(str(e) if str(e).startswith(("Enter", "Please", "Choose", "Weight", "Paid")) else "Select a supplier")
    if not q("SELECT 1 FROM suppliers WHERE id=?", (sid,)):
        return err("Select a valid supplier")
    q("INSERT INTO purchases (date, supplier_id, item, kg, rate, paid) VALUES (?,?,?,?,?,?)",
      (t["date"], sid, t["item"], t["kg"], t["rate"], t["paid"]))
    return jsonify(message="Purchase saved"), 201


@app.route("/api/purchases/<int:i>/pay", methods=["POST"])
@login_required
def pay_purchase(i):
    return add_payment("purchases", i)


@app.route("/api/purchases/<int:i>", methods=["DELETE"])
@login_required
def delete_purchase(i):
    problem = change("DELETE FROM purchases WHERE id=?", (i,))
    return err(problem) if problem else jsonify(message="Deleted")


# ---------------------------------------------------------------- milling
@app.route("/api/millings", methods=["GET"])
@login_required
def list_millings():
    rows = q("SELECT * FROM millings ORDER BY date DESC, id DESC")
    for r in rows:
        r["yield_percent"] = round(r["rice_kg"] / r["paddy_kg"] * 100, 1)
    return jsonify(rows)


@app.route("/api/millings", methods=["POST"])
@login_required
def add_milling():
    d = body()
    try:
        m = dict(date=day(d), paddy=num(d, "paddy_kg"), rice=num(d, "rice_kg"), broken=num(d, "broken_kg"),
                 bran=num(d, "bran_kg"), husk=num(d, "husk_kg"))
    except ValueError as e:
        return err(str(e))
    if m["paddy"] <= 0 or m["rice"] <= 0:
        return err("Paddy and rice weight must be more than zero")
    if m["rice"] + m["broken"] + m["bran"] + m["husk"] > m["paddy"]:
        return err("Output weight cannot be more than the paddy used")
    problem = change("INSERT INTO millings (date, paddy_kg, rice_kg, broken_kg, bran_kg, husk_kg) VALUES (?,?,?,?,?,?)",
                     (m["date"], m["paddy"], m["rice"], m["broken"], m["bran"], m["husk"]))
    return err(problem) if problem else (jsonify(message="Milling saved"), 201)


@app.route("/api/millings/<int:i>", methods=["DELETE"])
@login_required
def delete_milling(i):
    problem = change("DELETE FROM millings WHERE id=?", (i,))
    return err(problem) if problem else jsonify(message="Deleted")


# ---------------------------------------------------------------- sales
@app.route("/api/sales", methods=["GET"])
@login_required
def list_sales():
    return jsonify(q("SELECT * FROM sales ORDER BY date DESC, id DESC"))


@app.route("/api/customers")
@login_required
def customer_names():
    """Names used before, so the Sales form can suggest them."""
    return jsonify([r["customer_name"] for r in q("SELECT DISTINCT customer_name FROM sales ORDER BY customer_name")])


@app.route("/api/sales", methods=["POST"])
@login_required
def add_sale():
    d = body()
    name = str(d.get("customer_name", "")).strip()
    if not name or len(name) > 100:
        return err("Enter the customer name")
    try:
        t = trade(d, STOCK_ITEMS)
    except ValueError as e:
        return err(str(e))
    problem = change("INSERT INTO sales (date, customer_name, item, kg, rate, paid) VALUES (?,?,?,?,?,?)",
                     (t["date"], name, t["item"], t["kg"], t["rate"], t["paid"]))
    return err(problem) if problem else (jsonify(message="Sale saved"), 201)


@app.route("/api/sales/<int:i>/pay", methods=["POST"])
@login_required
def receive_sale(i):
    return add_payment("sales", i)


@app.route("/api/sales/<int:i>", methods=["DELETE"])
@login_required
def delete_sale(i):
    q("DELETE FROM sales WHERE id=?", (i,))
    return jsonify(message="Deleted")


if __name__ == "__main__":
    app.run()