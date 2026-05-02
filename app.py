from flask import Flask, render_template, request, redirect, session, jsonify
import mysql.connector
from datetime import datetime
import os
import random
import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'rec_voting_secret_2024')

# ---------------- DB ----------------
def get_db():
    return mysql.connector.connect(
        host=os.environ.get('DB_HOST', 'localhost'),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASSWORD', '123456789'),
        database="voting_system2"
    )

# ---------------- SETUP ----------------
def setup_database():
    conn = mysql.connector.connect(
        host=os.environ.get('DB_HOST', 'localhost'),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASSWORD', '123456789')
    )
    cursor = conn.cursor(buffered=True)
    cursor.execute("CREATE DATABASE IF NOT EXISTS voting_system2")
    cursor.execute("USE voting_system2")

    cursor.execute('''CREATE TABLE IF NOT EXISTS users(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) UNIQUE,
        password VARCHAR(255),
        email VARCHAR(100),
        department VARCHAR(50),
        year VARCHAR(10),
        registered_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS candidates(
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100),
        department VARCHAR(100),
        year VARCHAR(20),
        bio TEXT,
        photo_url VARCHAR(255),
        manifesto TEXT,
        added_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS votes(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50),
        candidate_id INT,
        voted_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS admins(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) UNIQUE,
        password VARCHAR(255)
    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS settings(
        id INT PRIMARY KEY,
        voting_status VARCHAR(10),
        result_status VARCHAR(10),
        start_time DATETIME,
        end_time DATETIME,
        election_title VARCHAR(200)
    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS audit_log(
        id INT AUTO_INCREMENT PRIMARY KEY,
        action VARCHAR(200),
        performed_by VARCHAR(50),
        performed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        details TEXT
    )''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS otp_store(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50),
        otp VARCHAR(10),
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')

    conn.commit()
    conn.close()

def insert_defaults():
    conn = get_db()
    cursor = conn.cursor(buffered=True)

    cursor.execute("SELECT * FROM admins")
    if cursor.fetchone() is None:
        cursor.execute("INSERT INTO admins(username,password) VALUES ('admin','admin123')")

    cursor.execute("SELECT * FROM candidates")
    if cursor.fetchone() is None:
        cursor.execute("""INSERT INTO candidates(name,department,year,bio,photo_url,manifesto)
            VALUES ('Arjun Kumar','Computer Science','Final Year',
            'Passionate about technology and student welfare. Former class representative with 3 years of leadership experience.',
            'https://api.dicebear.com/7.x/avataaars/svg?seed=arjun',
            'Better WiFi, More Labs, Student Grievance Portal')""")
        cursor.execute("""INSERT INTO candidates(name,department,year,bio,photo_url,manifesto)
            VALUES ('Priya Sharma','Electronics & Communication','Third Year',
            'Dedicated to improving campus facilities and academic support systems for all students.',
            'https://api.dicebear.com/7.x/avataaars/svg?seed=priya',
            'Extended Library Hours, Sports Fund, Mental Health Support')""")
        cursor.execute("""INSERT INTO candidates(name,department,year,bio,photo_url,manifesto)
            VALUES ('Rahul Nair','Mechanical Engineering','Final Year',
            'Student activist focused on transparency and inclusive campus governance.',
            'https://api.dicebear.com/7.x/avataaars/svg?seed=rahul',
            'Canteen Renovation, Bus Facility, Cultural Events Budget')""")

    cursor.execute("SELECT * FROM settings WHERE id=1")
    if cursor.fetchone() is None:
        now = datetime.now()
        cursor.execute(
            "INSERT INTO settings VALUES (1,'OFF','HIDDEN',%s,%s,'REC Student Council Election 2024')",
            (now, now)
        )

    conn.commit()
    conn.close()

setup_database()
insert_defaults()

# ---------------- HELPERS ----------------
def get_settings():
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT voting_status, result_status, start_time, end_time, election_title FROM settings WHERE id=1")
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            'voting_status': row[0],
            'result_status': row[1],
            'start_time': row[2],
            'end_time': row[3],
            'election_title': row[4]
        }
    return None

def is_admin():
    return 'admin' in session

def is_user():
    return 'user' in session

def log_action(action, performed_by, details=""):
    try:
        conn = get_db()
        cursor = conn.cursor(buffered=True)
        cursor.execute(
            "INSERT INTO audit_log(action, performed_by, details) VALUES (%s,%s,%s)",
            (action, performed_by, details)
        )
        conn.commit()
        conn.close()
    except:
        pass

def get_voting_status():
    s = get_settings()
    now = datetime.now()
    if s['voting_status'] == "ON" and s['start_time'] and s['end_time']:
        if s['start_time'] <= now <= s['end_time']:
            return "LIVE"
        elif now > s['end_time']:
            return "ENDED"
        else:
            return "SOON"
    return "OFF"

# ---------------- LOGIN ----------------
@app.route('/', methods=['GET','POST'])
def login():
    error = None
    username = ""
    if request.method == 'POST':
        email = request.form['email']
        pwd = request.form['password']
        conn = get_db()
        cursor = conn.cursor(buffered=True)
        # FIX: login by email + password
        cursor.execute("SELECT * FROM users WHERE email=%s AND password=%s", (email, pwd))
        result = cursor.fetchone()
        conn.close()
        if result:
            session['user'] = result[1]   # store roll number as username
            session['user_id'] = result[0]
            session['user_email'] = email
            log_action("Student Login", result[1])
            return redirect('/dashboard')
        else:
            error = "Invalid email or password. Please try again."
    s = get_settings()
    return render_template('login.html', error=error, username=username, settings=s)

# ---------------- REGISTER (DISABLED - Admin only adds students) ----------------
@app.route('/register')
def register():
    return redirect('/')

# ---------------- ADMIN ADD STUDENT ----------------
@app.route('/add_student', methods=['POST'])
def add_student():
    if not is_admin():
        return redirect('/admin')
    rollno = request.form['rollno']
    email = request.form['email']
    dept = request.form.get('department', '')
    year = request.form.get('year', '')
    password = request.form['password']
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    try:
        cursor.execute(
            "INSERT INTO users(username,password,email,department,year) VALUES (%s,%s,%s,%s,%s)",
            (rollno, password, email, dept, year)
        )
        conn.commit()
        log_action("Student Added by Admin", session['admin'], f"Roll: {rollno}, Email: {email}")
    except Exception:
        pass  # duplicate roll number — silently ignore
    conn.close()
    return redirect('/admin_dashboard')

# ---------------- ADMIN DELETE STUDENT ----------------
@app.route('/delete_student/<int:id>', methods=['POST'])
def delete_student(id):
    if not is_admin():
        return redirect('/admin')
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT username FROM users WHERE id=%s", (id,))
    row = cursor.fetchone()
    cursor.execute("DELETE FROM users WHERE id=%s", (id,))
    cursor.execute("DELETE FROM votes WHERE username=%s", (row[0],))  # remove their vote too
    conn.commit()
    conn.close()
    log_action("Student Removed by Admin", session['admin'], f"Roll: {row[0] if row else id}")
    return redirect('/admin_dashboard')

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if not is_user():
        return redirect('/')
    s = get_settings()
    now = datetime.now()
    status = get_voting_status()

    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT * FROM votes WHERE username=%s", (session['user'],))
    has_voted = cursor.fetchone() is not None

    cursor.execute("SELECT COUNT(*) FROM users")
    total_students = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM votes")
    total_votes = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM candidates")
    total_candidates = cursor.fetchone()[0]

    conn.close()

    turnout = round((total_votes / total_students * 100), 1) if total_students > 0 else 0

    return render_template('dashboard.html',
        user=session['user'],
        status=status,
        settings=s,
        now=now,
        has_voted=has_voted,
        total_students=total_students,
        total_votes=total_votes,
        total_candidates=total_candidates,
        turnout=turnout
    )

# ---------------- CANDIDATES ----------------
@app.route('/candidates')
def candidates():
    if not is_user():
        return redirect('/')
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT * FROM candidates")
    c = cursor.fetchall()
    conn.close()
    return render_template('candidates.html', candidates=c, user=session['user'])

# ---------------- VOTE ----------------
@app.route('/vote', methods=['GET','POST'])
def vote():
    if not is_user():
        return redirect('/')

    status = get_voting_status()
    if status != "LIVE":
        return redirect('/dashboard')

    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT * FROM votes WHERE username=%s", (session['user'],))
    voted = cursor.fetchone()

    if request.method == 'POST':
        if voted:
            conn.close()
            return redirect('/dashboard')
        cid = request.form['candidate']
        cursor.execute("INSERT INTO votes(username,candidate_id) VALUES (%s,%s)", (session['user'], cid))
        conn.commit()
        conn.close()
        log_action("Vote Cast", session['user'], f"Candidate ID: {cid}")
        return redirect('/voted_success')

    cursor.execute("SELECT * FROM candidates")
    c = cursor.fetchall()
    conn.close()
    return render_template('vote.html', candidates=c, voted=voted, user=session['user'])

# ---------------- VOTED SUCCESS ----------------
@app.route('/voted_success')
def voted_success():
    if not is_user():
        return redirect('/')
    return render_template('voted_success.html', user=session['user'])

# ---------------- RESULTS ----------------
@app.route('/results')
def results():
    if not is_user() and not is_admin():
        return redirect('/')
    s = get_settings()
    now = datetime.now()
    message = None

    if s['end_time'] and now < s['end_time'] and not is_admin():
        message = "Results will be available after voting ends!"
        return render_template('results.html', data=None, message=message, settings=s)

    if s['result_status'] == "HIDDEN" and not is_admin():
        message = "Admin has hidden the results. Please wait for the official announcement."
        return render_template('results.html', data=None, message=message, settings=s)

    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("""
        SELECT candidates.name, candidates.department, candidates.photo_url,
               COUNT(votes.id) as vote_count
        FROM candidates
        LEFT JOIN votes ON candidates.id = votes.candidate_id
        GROUP BY candidates.id, candidates.name, candidates.department, candidates.photo_url
        ORDER BY vote_count DESC
    """)
    data = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM votes")
    total_votes = cursor.fetchone()[0]
    conn.close()
    return render_template('results.html', data=data, message=None, settings=s, total_votes=total_votes)

# ---------------- LIVE CHART API ----------------
@app.route('/api/live_results')
def live_results():
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("""
        SELECT candidates.name, COUNT(votes.id) as vote_count
        FROM candidates
        LEFT JOIN votes ON candidates.id = votes.candidate_id
        GROUP BY candidates.id, candidates.name
        ORDER BY vote_count DESC
    """)
    data = cursor.fetchall()
    conn.close()
    return jsonify([{'name': row[0], 'votes': row[1]} for row in data])

# ---------------- ADMIN LOGIN ----------------
@app.route('/admin', methods=['GET','POST'])
def admin():
    error = None
    if request.method == 'POST':
        user = request.form['username']
        pwd = request.form['password']
        conn = get_db()
        cursor = conn.cursor(buffered=True)
        cursor.execute("SELECT * FROM admins WHERE username=%s AND password=%s", (user, pwd))
        res = cursor.fetchone()
        conn.close()
        if res:
            session['admin'] = user
            log_action("Admin Login", user)
            return redirect('/admin_dashboard')
        else:
            error = "Invalid admin credentials!"
    return render_template('admin.html', error=error)

# ---------------- ADMIN DASHBOARD ----------------
@app.route('/admin_dashboard')
def admin_dashboard():
    if not is_admin():
        return redirect('/admin')
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT * FROM candidates")
    c = cursor.fetchall()
    cursor.execute("SELECT * FROM users ORDER BY registered_at DESC")
    students = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM users")
    total_students = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM votes")
    total_votes = cursor.fetchone()[0]
    cursor.execute("SELECT * FROM audit_log ORDER BY performed_at DESC LIMIT 20")
    logs = cursor.fetchall()
    cursor.execute("""
        SELECT candidates.name, COUNT(votes.id) as vote_count
        FROM candidates LEFT JOIN votes ON candidates.id = votes.candidate_id
        GROUP BY candidates.id ORDER BY vote_count DESC
    """)
    vote_data = cursor.fetchall()
    conn.close()
    s = get_settings()
    status = get_voting_status()
    turnout = round((total_votes / total_students * 100), 1) if total_students > 0 else 0
    return render_template('admin_dashboard.html',
        candidates=c, settings=s, status=status,
        students=students,
        total_students=total_students, total_votes=total_votes,
        logs=logs, vote_data=vote_data, turnout=turnout
    )

# ---------------- ADD CANDIDATE ----------------
@app.route('/add_candidate', methods=['POST'])
def add_candidate():
    if not is_admin():
        return redirect('/admin')
    name = request.form['name']
    dept = request.form.get('department', '')
    year = request.form.get('year', '')
    bio = request.form.get('bio', '')
    manifesto = request.form.get('manifesto', '')
    photo_url = f"https://api.dicebear.com/7.x/avataaars/svg?seed={name.replace(' ','')}"
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute(
        "INSERT INTO candidates(name,department,year,bio,photo_url,manifesto) VALUES (%s,%s,%s,%s,%s,%s)",
        (name, dept, year, bio, photo_url, manifesto)
    )
    conn.commit()
    conn.close()
    log_action("Candidate Added", session['admin'], f"Name: {name}")
    return redirect('/admin_dashboard')

# ---------------- DELETE CANDIDATE ----------------
@app.route('/delete_candidate/<int:id>', methods=['POST'])
def delete_candidate(id):
    if not is_admin():
        return redirect('/admin')
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("SELECT name FROM candidates WHERE id=%s", (id,))
    row = cursor.fetchone()
    cursor.execute("DELETE FROM candidates WHERE id=%s", (id,))
    conn.commit()
    conn.close()
    log_action("Candidate Deleted", session['admin'], f"Name: {row[0] if row else id}")
    return redirect('/admin_dashboard')

# ---------------- UPDATE SETTINGS ----------------
@app.route('/update_settings', methods=['POST'])
def update_settings():
    if not is_admin():
        return redirect('/admin')
    v = request.form['voting']
    r = request.form['result']
    title = request.form.get('election_title', 'REC Student Council Election 2024')
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    if v == "OFF":
        cursor.execute(
            "UPDATE settings SET voting_status=%s, result_status=%s, election_title=%s WHERE id=1",
            (v, r, title)
        )
    else:
        start = request.form.get('start')
        end = request.form.get('end')
        if not start or not end:
            conn.close()
            return redirect('/admin_dashboard')
        start_dt = datetime.strptime(start, "%Y-%m-%dT%H:%M")
        end_dt = datetime.strptime(end, "%Y-%m-%dT%H:%M")
        cursor.execute(
            "UPDATE settings SET voting_status=%s, result_status=%s, start_time=%s, end_time=%s, election_title=%s WHERE id=1",
            (v, r, start_dt, end_dt, title)
        )
    conn.commit()
    conn.close()
    log_action("Settings Updated", session['admin'], f"Voting={v}, Results={r}")
    return redirect('/admin_dashboard')

# ---------------- RESET VOTES ----------------
@app.route('/reset_votes', methods=['POST'])
def reset_votes():
    if not is_admin():
        return redirect('/admin')
    conn = get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("DELETE FROM votes")
    conn.commit()
    conn.close()
    log_action("Votes Reset", session['admin'], "All votes cleared")
    return redirect('/admin_dashboard')

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    user = session.get('user') or session.get('admin', 'unknown')
    log_action("Logout", user)
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    app.run(debug=True)