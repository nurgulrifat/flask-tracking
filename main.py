from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
app.secret_key = "replace_this_with_a_random_secret"

DB_PATH = "data.db"

def init_db():
    if not os.path.exists(DB_PATH):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""CREATE TABLE users (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       phone TEXT UNIQUE,
                       password_hash TEXT
                     )""")
        c.execute("""CREATE TABLE packages (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       user_id INTEGER,
                       title TEXT,
                       tracking_code TEXT,
                       status TEXT,
                       created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                       FOREIGN KEY(user_id) REFERENCES users(id)
                     )""")
        conn.commit()
        conn.close()

def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

init_db()

# --- Auth routes (very simple) ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        phone = request.form.get("phone")
        password = request.form.get("password")
        if not phone or not password:
            flash("Введите номер телефона и пароль")
            return redirect(url_for("register"))
        pw_hash = generate_password_hash(password)
        conn = get_db_conn()
        try:
            conn.execute("INSERT INTO users (phone, password_hash) VALUES (?, ?)", (phone, pw_hash))
            conn.commit()
            flash("Регистрация успешна. Войдите.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Пользователь с таким номером уже существует.")
            return redirect(url_for("register"))
        finally:
            conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        phone = request.form.get("phone")
        password = request.form.get("password")
        conn = get_db_conn()
        user = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["phone"] = user["phone"]
            flash("Вход успешен!")
            return redirect(url_for("index"))
        else:
            flash("Неверный телефон или пароль.")
            return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли.")
    return redirect(url_for("index"))

# --- Packages ---
@app.route("/")
def index():
    user_id = session.get("user_id")
    conn = get_db_conn()
    if user_id:
        pkgs = conn.execute("SELECT * FROM packages WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
    else:
        pkgs = []
    conn.close()
    return render_template("index.html", packages=pkgs)

@app.route("/add", methods=["GET", "POST"])
def add_package():
    if "user_id" not in session:
        flash("Пожалуйста, войдите чтобы добавить посылку.")
        return redirect(url_for("login"))
    if request.method == "POST":
        title = request.form.get("title")
        tracking = request.form.get("tracking")
        status = request.form.get("status")
        if not (title and tracking and status):
            flash("Заполните все поля.")
            return redirect(url_for("add_package"))
        conn = get_db_conn()
        conn.execute("INSERT INTO packages (user_id, title, tracking_code, status) VALUES (?, ?, ?, ?)",
                     (session["user_id"], title, tracking, status))
        conn.commit()
        conn.close()
        flash("Посылка добавлена.")
        return redirect(url_for("index"))
    return render_template("add.html")

@app.route("/package/<int:pkg_id>")
def package_detail(pkg_id):
    if "user_id" not in session:
        flash("Пожалуйста, войдите.")
        return redirect(url_for("login"))
    conn = get_db_conn()
    pkg = conn.execute("SELECT * FROM packages WHERE id = ? AND user_id = ?", (pkg_id, session["user_id"])).fetchone()
    conn.close()
    if not pkg:
        flash("Посылка не найдена.")
        return redirect(url_for("index"))
    return render_template("package.html", pkg=pkg)

if __name__ == "__main__":