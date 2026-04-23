from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from pathlib import Path
import os
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or os.urandom(32).hex()
db_env_path = os.environ.get('DATABASE_PATH', str(Path(__file__).with_name('lockedin.db')))
DB_PATH = Path(db_env_path)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.executescript('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        is_public INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS food_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        food_name TEXT NOT NULL,
        calories INTEGER NOT NULL,
        protein INTEGER DEFAULT 0,
        carbs INTEGER DEFAULT 0,
        fats INTEGER DEFAULT 0,
        water_oz INTEGER DEFAULT 0,
        logged_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS food_library (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        food_name TEXT UNIQUE NOT NULL,
        calories INTEGER NOT NULL,
        protein INTEGER DEFAULT 0,
        carbs INTEGER DEFAULT 0,
        fats INTEGER DEFAULT 0,
        times_logged INTEGER DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS workout_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        exercise TEXT NOT NULL,
        muscle_group TEXT NOT NULL,
        sets INTEGER NOT NULL,
        reps INTEGER NOT NULL,
        weight REAL NOT NULL,
        rest_seconds INTEGER DEFAULT 60,
        logged_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS weight_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        body_weight REAL NOT NULL,
        logged_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS progress_photos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        photo_url TEXT NOT NULL,
        notes TEXT,
        logged_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS friends (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        friend_id INTEGER NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(friend_id) REFERENCES users(id),
        UNIQUE(user_id, friend_id)
    );

    CREATE TABLE IF NOT EXISTS activity_streaks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        current_streak INTEGER DEFAULT 0,
        last_activity_date TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id),
        UNIQUE(user_id)
    );
    ''')
    conn.commit()

    # Keep a practical starter food library so search works on fresh installs.
    food_lib = [
        ('Chicken Bowl', 550, 45, 50, 15),
        ('Greek Yogurt', 150, 15, 12, 2),
        ('Oatmeal', 300, 10, 54, 6),
        ('Protein Shake', 220, 30, 10, 4),
        ('Banana', 105, 1, 27, 0),
        ('Rice and Beans', 410, 14, 72, 5),
        ('Chicken Breast', 165, 31, 0, 3),
        ('Brown Rice', 111, 3, 23, 1),
    ]
    for food in food_lib:
        cur.execute(
            "INSERT INTO food_library (food_name, calories, protein, carbs, fats) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(food_name) DO UPDATE SET calories=excluded.calories, protein=excluded.protein, carbs=excluded.carbs, fats=excluded.fats",
            food
        )

    conn.commit()
    conn.close()


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


def update_streak(user_id):
    """Update user's activity streak"""
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    
    streak = conn.execute("SELECT * FROM activity_streaks WHERE user_id=?", (user_id,)).fetchone()
    
    if streak is None:
        conn.execute("INSERT INTO activity_streaks (user_id, current_streak, last_activity_date) VALUES (?, ?, ?)",
                    (user_id, 1, today))
    else:
        last_date = streak['last_activity_date']
        if last_date != today:
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            if last_date == yesterday:
                new_streak = streak['current_streak'] + 1
            else:
                new_streak = 1
            conn.execute("UPDATE activity_streaks SET current_streak=?, last_activity_date=? WHERE user_id=?",
                        (new_streak, today, user_id))
    
    conn.commit()
    conn.close()


def get_user_streak(user_id):
    """Get user's current streak"""
    conn = get_db()
    streak = conn.execute("SELECT current_streak FROM activity_streaks WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return streak['current_streak'] if streak else 0


@app.route('/')
def home():
    return render_template('home.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        is_public = 1 if request.form.get('is_public') else 0

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, email, password_hash, is_public) VALUES (?, ?, ?, ?)",
                (username, email, generate_password_hash(password), is_public)
            )
            conn.commit()
            flash('Account created successfully. Please log in.')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username or email already exists.')
        finally:
            conn.close()
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form['email'].strip()
        password = request.form['password']
        conn = get_db()
        # Try email first (case-insensitive), then fall back to username
        user = conn.execute(
            "SELECT * FROM users WHERE LOWER(email)=LOWER(?)", (identifier,)
        ).fetchone()
        if user is None:
            user = conn.execute(
                "SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (identifier,)
            ).fetchone()
        conn.close()
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash(f'Welcome back, {user["username"]}!')
            return redirect(url_for('dashboard'))
        flash('No account found with that email/username, or the password is incorrect.')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out.')
    return redirect(url_for('home'))


@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    conn = get_db()
    foods = conn.execute("SELECT * FROM food_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 10", (user_id,)).fetchall()
    workouts = conn.execute("SELECT * FROM workout_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 10", (user_id,)).fetchall()
    weights = conn.execute("SELECT * FROM weight_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 5", (user_id,)).fetchall()
    public_users = conn.execute("SELECT username, is_public FROM users WHERE is_public=1 AND id != ?", (user_id,)).fetchall()
    photos = conn.execute("SELECT * FROM progress_photos WHERE user_id=? ORDER BY logged_at DESC LIMIT 3", (user_id,)).fetchall()
    conn.close()

    totals = {
        'calories': sum(r['calories'] for r in foods),
        'protein': sum(r['protein'] for r in foods),
        'carbs': sum(r['carbs'] for r in foods),
        'fats': sum(r['fats'] for r in foods),
        'water': sum(r['water_oz'] for r in foods),
    }
    
    streak = get_user_streak(user_id)
    
    return render_template('dashboard.html', foods=foods, workouts=workouts, weights=weights, totals=totals, 
                         public_users=public_users, photos=photos, streak=streak)


@app.route('/food/add', methods=['POST'])
@login_required
def add_food():
    data = (
        session['user_id'],
        request.form['food_name'],
        int(request.form['calories']),
        int(request.form['protein'] or 0),
        int(request.form['carbs'] or 0),
        int(request.form['fats'] or 0),
        int(request.form['water_oz'] or 0),
        datetime.now().strftime('%Y-%m-%d %H:%M')
    )
    conn = get_db()
    conn.execute("INSERT INTO food_logs (user_id, food_name, calories, protein, carbs, fats, water_oz, logged_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", data)
    
    food_check = conn.execute("SELECT id FROM food_library WHERE food_name=?", (request.form['food_name'],)).fetchone()
    if food_check:
        conn.execute("UPDATE food_library SET times_logged=times_logged+1 WHERE food_name=?", (request.form['food_name'],))
    else:
        conn.execute("INSERT INTO food_library (food_name, calories, protein, carbs, fats) VALUES (?, ?, ?, ?, ?)",
                    (request.form['food_name'], int(request.form['calories']), int(request.form['protein'] or 0),
                     int(request.form['carbs'] or 0), int(request.form['fats'] or 0)))
    
    conn.commit()
    conn.close()
    update_streak(session['user_id'])
    flash('Food saved.')
    return redirect(url_for('dashboard'))


@app.route('/workout/add', methods=['POST'])
@login_required
def add_workout():
    data = (
        session['user_id'],
        request.form['exercise'],
        request.form['muscle_group'],
        int(request.form['sets']),
        int(request.form['reps']),
        float(request.form['weight']),
        int(request.form['rest_seconds'] or 60),
        datetime.now().strftime('%Y-%m-%d %H:%M')
    )
    conn = get_db()
    conn.execute("INSERT INTO workout_logs (user_id, exercise, muscle_group, sets, reps, weight, rest_seconds, logged_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", data)
    conn.commit()
    conn.close()
    update_streak(session['user_id'])
    flash('Workout saved.')
    return redirect(url_for('dashboard'))


@app.route('/weight/add', methods=['POST'])
@login_required
def add_weight():
    data = (
        session['user_id'],
        float(request.form['body_weight']),
        datetime.now().strftime('%Y-%m-%d %H:%M')
    )
    conn = get_db()
    conn.execute("INSERT INTO weight_logs (user_id, body_weight, logged_at) VALUES (?, ?, ?)", data)
    conn.commit()
    conn.close()
    update_streak(session['user_id'])
    flash('Weight logged.')
    return redirect(url_for('dashboard'))


@app.route('/food/search')
@login_required
def search_food():
    query = request.args.get('q', '').strip()
    conn = get_db()
    
    if query:
        foods = conn.execute(
            "SELECT * FROM food_library WHERE food_name LIKE ? ORDER BY times_logged DESC",
            (f'%{query}%',)
        ).fetchall()
    else:
        foods = conn.execute("SELECT * FROM food_library ORDER BY times_logged DESC LIMIT 20").fetchall()
    
    conn.close()
    return render_template('food_search.html', foods=foods, query=query)


@app.route('/food/quick-add/<food_id>')
@login_required
def quick_add_food(food_id):
    conn = get_db()
    food = conn.execute("SELECT * FROM food_library WHERE id=?", (food_id,)).fetchone()
    
    if food:
        now = datetime.now().strftime('%Y-%m-%d %H:%M')
        conn.execute(
            "INSERT INTO food_logs (user_id, food_name, calories, protein, carbs, fats, logged_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session['user_id'], food['food_name'], food['calories'], food['protein'], food['carbs'], food['fats'], now)
        )
        conn.execute("UPDATE food_library SET times_logged=times_logged+1 WHERE id=?", (food_id,))
        conn.commit()
        update_streak(session['user_id'])
        flash('Food saved.')
    
    conn.close()
    return redirect(url_for('search_food', q=''))


@app.route('/photo/add', methods=['POST'])
@login_required
def add_photo():
    photo_url = request.form.get('photo_url', '').strip()
    notes = request.form.get('notes', '').strip()
    
    if photo_url:
        conn = get_db()
        conn.execute(
            "INSERT INTO progress_photos (user_id, photo_url, notes, logged_at) VALUES (?, ?, ?, ?)",
            (session['user_id'], photo_url, notes, datetime.now().strftime('%Y-%m-%d %H:%M'))
        )
        conn.commit()
        conn.close()
        update_streak(session['user_id'])
        flash('Photo added.')
    
    return redirect(url_for('dashboard'))


@app.route('/feed')
@login_required
def activity_feed():
    user_id = session['user_id']
    conn = get_db()
    
    public_users = conn.execute("SELECT id, username FROM users WHERE is_public=1 AND id != ?", (user_id,)).fetchall()
    
    activities = []
    
    for user in public_users:
        foods = conn.execute(
            "SELECT user_id, food_name, calories, logged_at FROM food_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 2",
            (user['id'],)
        ).fetchall()
        activities.extend([('food', user['username'], f['food_name'], f['logged_at'], f['calories']) for f in foods])
        
        workouts = conn.execute(
            "SELECT user_id, exercise, muscle_group, logged_at FROM workout_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 2",
            (user['id'],)
        ).fetchall()
        activities.extend([('workout', user['username'], f'{w["exercise"]} ({w["muscle_group"]})', w['logged_at'], None) for w in workouts])

        weights = conn.execute(
            "SELECT user_id, body_weight, logged_at FROM weight_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 1",
            (user['id'],)
        ).fetchall()
        activities.extend([('weight', user['username'], f'logged weight {w["body_weight"]} lbs', w['logged_at'], None) for w in weights])
    
    activities.sort(key=lambda x: x[3], reverse=True)
    conn.close()
    
    return render_template('activity_feed.html', activities=activities)


if __name__ == '__main__':
    init_db()
    app.run(
        host='0.0.0.0',
        port=int(os.environ.get('PORT', 5000)),
        debug=os.environ.get('FLASK_DEBUG', '0') == '1'
    )


# Ensure tables and seed data exist when started by a WSGI server.
init_db()
