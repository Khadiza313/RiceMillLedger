import os
import re
import secrets
import sqlite3
from functools import wraps
from flask import Flask, request, jsonify, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(BASE, "..", "Frontend")
DB = os.path.join(BASE, "ricemill.db")
KEY_FILE = os.path.join(BASE, "secret.key")

# Create a secret key once and reuse it
if not os.path.exists(KEY_FILE):
    with open(KEY_FILE, "w") as f:
        f.write(secrets.token_hex(32))

app = Flask(__name__, static_folder=FRONTEND, static_url_path="")
app.secret_key = open(KEY_FILE).read()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def run(sql, args=(), fetch=False):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    try:
        with con:
            cur = con.execute(sql, args)
            return [dict(r) for r in cur.fetchall()] if fetch else None
    finally:
        con.close()


run("""CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL)""")

run("""CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT)""")


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify(error="Please login"), 401
        return f(*args, **kwargs)
    return wrapper


@app.route("/")
def index():
    return redirect("/Login/login.html")


# ---------- Register / Login / Logout ----------
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    confirm = str(data.get("confirmPassword", ""))

    if not name:
        return jsonify(error="Name is required"), 400
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify(error="Enter a valid email"), 400
    if len(password) < 8:
        return jsonify(error="Password must be at least 8 characters"), 400
    if password != confirm:
        return jsonify(error="Passwords do not match"), 400
    if not data.get("terms"):
        return jsonify(error="Please accept the terms and conditions"), 400

    try:
        run("INSERT INTO accounts (name, email, password) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)))
    except sqlite3.IntegrityError:
        return jsonify(error="This email is already registered"), 409
    return jsonify(message="Registration successful"), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    rows = run("SELECT name, password FROM accounts WHERE email = ?", (email,), fetch=True)

    if not rows or not check_password_hash(rows[0]["password"], str(data.get("password", ""))):
        return jsonify(error="Wrong email or password"), 401

    session["user"] = rows[0]["name"]
    return jsonify(message="Login successful")


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(message="Logged out")


# ---------- Supplier ----------
@app.route("/api/suppliers", methods=["GET"])
@login_required
def list_suppliers():
    return jsonify(run("SELECT * FROM suppliers ORDER BY id DESC", fetch=True))


@app.route("/api/suppliers", methods=["POST"])
@login_required
def add_supplier():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    address = str(data.get("address", "")).strip()

    if not name or not phone:
        return jsonify(error="Name and phone are required"), 400

    run("INSERT INTO suppliers (name, phone, address) VALUES (?, ?, ?)",
        (name, phone, address))
    return jsonify(message="Supplier saved"), 201


@app.route("/api/suppliers/<int:supplier_id>", methods=["DELETE"])
@login_required
def delete_supplier(supplier_id):
    run("DELETE FROM suppliers WHERE id = ?", (supplier_id,))
    return jsonify(message="Supplier deleted")


if __name__ == "__main__":
    app.run()