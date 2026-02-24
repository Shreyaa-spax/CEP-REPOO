from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import datetime

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            description TEXT,
            target_amount REAL,
            amount_raised REAL DEFAULT 0,
            category TEXT,
            status TEXT DEFAULT 'active',
            created_at TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER,
            amount REAL,
            description TEXT,
            bill_image TEXT,
            date TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS animals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            description TEXT,
            monthly_cost REAL,
            sponsored INTEGER DEFAULT 0
        )
    ''')

    conn.commit()
    conn.close()

@app.route('/')
def dashboard():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute("SELECT * FROM campaigns")
    campaigns = c.fetchall()

    c.execute("SELECT * FROM animals")
    animals = c.fetchall()

    conn.close()
    return render_template("dashboard.html", campaigns=campaigns, animals=animals)

@app.route('/add_campaign', methods=['GET', 'POST'])
def add_campaign():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        target = request.form['target']
        category = request.form['category']

        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute('''
            INSERT INTO campaigns (title, description, target_amount, category, created_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (title, description, target, category, datetime.now()))
        conn.commit()
        conn.close()

        return redirect(url_for('dashboard'))

    return render_template('add_campaign.html')

@app.route('/add_animal', methods=['GET', 'POST'])
def add_animal():
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        cost = request.form['monthly_cost']

        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute('''
            INSERT INTO animals (name, description, monthly_cost)
            VALUES (?, ?, ?)
        ''', (name, description, cost))
        conn.commit()
        conn.close()

        return redirect(url_for('dashboard'))

    return render_template('add_animal.html')

if __name__ == '__main__':
    init_db()
    app.run(debug=True)