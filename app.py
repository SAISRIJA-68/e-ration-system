from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import re
import os

app = Flask(__name__)
app.secret_key = "replace_this_with_a_strong_secret"

DB_PATH = "database.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if not os.path.exists(DB_PATH):
        conn = get_db_connection()
        conn.execute('''
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                aadhar TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                family_members INTEGER NOT NULL
            )
        ''')
        conn.execute('''
            CREATE TABLE ration_bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                booked_at TEXT NOT NULL,
                items TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        ''')
        conn.commit()
        conn.close()

init_db()

def valid_aadhar(aadhar):
    return re.fullmatch(r"\d{12}", aadhar) is not None

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():
    msg = None
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        aadhar = request.form.get('aadhar','').strip()
        password = request.form.get('password','').strip()
        family_members = request.form.get('family_members','').strip()
        if not name or not aadhar or not password or not family_members:
            msg = "Please fill all fields."
            return render_template('register.html', msg=msg)
        if not valid_aadhar(aadhar):
            msg = "Aadhar must be 12 digits."
            return render_template('register.html', msg=msg)
        try:
            family_members = int(family_members)
            if family_members <= 0:
                msg = "Family members must be positive."
                return render_template('register.html', msg=msg)
        except ValueError:
            msg = "Family members must be a number."
            return render_template('register.html', msg=msg)

        password_hash = generate_password_hash(password)
        conn = get_db_connection()
        try:
            conn.execute(
                "INSERT INTO users (name, aadhar, password_hash, family_members) VALUES (?, ?, ?, ?)",
                (name, aadhar, password_hash, family_members)
            )
            conn.commit()
            conn.close()
            return redirect(url_for('login', registered='1'))
        except sqlite3.IntegrityError:
            conn.close()
            msg = "Aadhar already registered."
    return render_template('register.html', msg=msg)

@app.route('/login', methods=['GET','POST'])
def login():
    msg = None
    if request.method == 'POST':
        aadhar = request.form.get('aadhar','').strip()
        password = request.form.get('password','').strip()
        if not aadhar or not password:
            msg = "Enter both Aadhar and password."
            return render_template('login.html', msg=msg)
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE aadhar = ?", (aadhar,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['name'] = user['name']
            return redirect(url_for('dashboard'))
        else:
            msg = "Invalid credentials."
    if request.args.get('registered') == '1':
        msg = "Registration successful. Please log in."
    return render_template('login.html', msg=msg)

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    conn = get_db_connection()
    user = conn.execute("SELECT id, name, aadhar, family_members FROM users WHERE id = ?", (user_id,)).fetchone()
    bookings = conn.execute("SELECT * FROM ration_bookings WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
    conn.close()
    return render_template('dashboard.html', user=user, bookings=bookings)

@app.route('/book_ration', methods=['GET','POST'])
def book_ration():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    msg = None
    if request.method == 'POST':
        items = request.form.get('items','').strip()
        if not items:
            msg = "Enter items to book."
            return render_template('book_ration.html', msg=msg)
        booked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO ration_bookings (user_id, booked_at, items) VALUES (?, ?, ?)",
            (session['user_id'], booked_at, items)
        )
        conn.commit()
        conn.close()
        return redirect(url_for('dashboard'))
    return render_template('book_ration.html', msg=msg)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True)
