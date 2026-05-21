import sqlite3
import os

DB_PATH = 'university.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=20)  
    conn.execute("PRAGMA foreign_keys = ON") 
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. Professors Table
    c.execute('''CREATE TABLE IF NOT EXISTS professors 
              (id INTEGER PRIMARY KEY AUTOINCREMENT, 
               name TEXT, 
               dept TEXT, 
               email TEXT UNIQUE)''')
    
    # 2. Courses Table
    c.execute('''CREATE TABLE IF NOT EXISTS courses 
          (id INTEGER PRIMARY KEY AUTOINCREMENT, 
           name TEXT, 
           code TEXT, 
           credits TEXT, 
           sem TEXT)''')

    # 3. HIGH-RESOLUTION FEEDBACK TABLE (Tracks all 30 separate question elements)
    c.execute('''CREATE TABLE IF NOT EXISTS feedback 
              (id INTEGER PRIMARY KEY AUTOINCREMENT, 
               prof_id INTEGER, 
               course_id INTEGER, 
               sem TEXT, 
               comment TEXT, 
               sentiment TEXT,
               submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
               -- 10 Faculty Metrics
               f1 REAL, f2 REAL, f3 REAL, f4 REAL, f5 REAL, f6 REAL, f7 REAL, f8 REAL, f9 REAL, f10 REAL,
               -- 10 Course Metrics
               c1 REAL, c2 REAL, c3 REAL, c4 REAL, c5 REAL, c6 REAL, c7 REAL, c8 REAL, c9 REAL, c10 REAL,
               -- 10 Infrastructure Metrics
               i1 REAL, i2 REAL, i3 REAL, i4 REAL, i5 REAL, i6 REAL, i7 REAL, i8 REAL, i9 REAL, i10 REAL,
               FOREIGN KEY(prof_id) REFERENCES professors(id) ON DELETE CASCADE,
               FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE)''')
    
    conn.commit()
    conn.close()
    print("Database Ready: Granular metric columns configured successfully.")

# --- FETCH FUNCTIONS ---
def get_all_profs():
    conn = get_db_connection()
    profs = conn.execute("SELECT * FROM professors").fetchall()
    conn.close()
    return profs

def get_all_courses():
    conn = get_db_connection()
    courses = conn.execute("SELECT * FROM courses").fetchall()
    conn.close()
    return courses

def get_all_feedback():
    conn = get_db_connection()
    query = """
        SELECT 
            f.id, p.name as prof, c.code as course, f.sem, 
            f.comment, f.sentiment, f.submitted_at,
            ROUND((f1+f2+f3+f4+f5+f6+f7+f8+f9+f10)/10.0, 1) as rating
        FROM feedback f
        JOIN professors p ON f.prof_id = p.id
        JOIN courses c ON f.course_id = c.id
        ORDER BY f.id DESC
    """
    feedback = conn.execute(query).fetchall()
    conn.close()
    return feedback

def get_prof_by_email(email):
    conn = get_db_connection()
    prof = conn.execute("SELECT * FROM professors WHERE LOWER(email) = LOWER(?)", (email,)).fetchone()
    conn.close()
    return prof

def get_feedback_for_prof(prof_name):
    conn = get_db_connection()
    query = """
        SELECT f.*, ROUND((f1+f2+f3+f4+f5+f6+f7+f8+f9+f10)/10.0, 1) as rating FROM feedback f
        JOIN professors p ON f.prof_id = p.id
        WHERE p.name = ?
        ORDER BY f.id DESC
    """
    feedback = conn.execute(query, (prof_name,)).fetchall()
    conn.close()
    return feedback

# --- SAVE METRICS CONFIGURATION ---
def save_feedback(prof_id, course_id, sem, comment, sentiment, f_scores, c_scores, i_scores):
    conn = get_db_connection()
    query = """
        INSERT INTO feedback (
            prof_id, course_id, sem, comment, sentiment,
            f1, f2, f3, f4, f5, f6, f7, f8, f9, f10,
            c1, c2, c3, c4, c5, c6, c7, c8, c9, c10,
            i1, i2, i3, i4, i5, i6, i7, i8, i9, i10
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    all_params = [prof_id, course_id, sem, comment, sentiment] + f_scores + c_scores + i_scores
    conn.execute(query, all_params)
    conn.commit()
    conn.close()

# --- ADMINISTRATIVE DIAGNOSTICS & ANALYTICS ---
def get_all_prof_analytics():
    conn = get_db_connection()
    query = """
        SELECT 
            p.name as prof_name, 
            COUNT(f.id) as total_feedback, 
            ROUND(AVG((f1+f2+f3+f4+f5+f6+f7+f8+f9+f10)/10.0), 1) as avg_rating,
            SUM(CASE WHEN LOWER(f.sentiment) = 'positive' THEN 1 ELSE 0 END) as pos,
            SUM(CASE WHEN LOWER(f.sentiment) = 'neutral' THEN 1 ELSE 0 END) as neu,
            SUM(CASE WHEN LOWER(f.sentiment) = 'negative' THEN 1 ELSE 0 END) as neg
        FROM feedback f
        JOIN professors p ON f.prof_id = p.id
        GROUP BY p.id, p.name
        ORDER BY avg_rating DESC
    """
    results = conn.execute(query).fetchall()
    conn.close()
    return [dict(row) for row in results]

def get_overall_infra_avg():
    conn = get_db_connection()
    res = conn.execute("SELECT ROUND(AVG((i1+i2+i3+i4+i5+i6+i7+i8+i9+i10)/10.0), 1) FROM feedback").fetchone()[0]
    conn.close()
    return res if res else 0.0

def get_avg_by_course():
    conn = get_db_connection()
    query = """
        SELECT 
            c.code AS course_code, 
            ROUND(AVG((c1+c2+c3+c4+c5+c6+c7+c8+c9+c10)/10.0), 1) as avg 
        FROM feedback f
        JOIN courses c ON f.course_id = c.id
        GROUP BY f.course_id, c.code
    """
    results = [dict(row) for row in conn.execute(query).fetchall()]
    conn.close()
    return results

# --- NEW: GLOBAL ADMINISTRATIVE IMPROVEMENT DETECTOR ---
def get_improvement_areas():
    """Calculates institution-wide performance gaps across classroom metrics."""
    conn = get_db_connection()
    query = """
        SELECT 
            ROUND(AVG(f1), 1) as f1_avg, ROUND(AVG(f2), 1) as f2_avg,
            ROUND(AVG(f3), 1) as f3_avg, ROUND(AVG(f4), 1) as f4_avg,
            ROUND(AVG(f5), 1) as f5_avg, ROUND(AVG(f6), 1) as f6_avg,
            ROUND(AVG(f7), 1) as f7_avg, ROUND(AVG(f8), 1) as f8_avg,
            ROUND(AVG(f9), 1) as f9_avg, ROUND(AVG(f10), 1) as f10_avg
        FROM feedback f
    """
    row = conn.execute(query).fetchone()
    conn.close()
    
    ui_labels = [
        ("Concept Mastery", 'f1_avg'),
        ("Syllabus Pace", 'f2_avg'),
        ("Practical Demos", 'f3_avg'),
        ("Doubt Solving", 'f4_avg'),
        ("Class Interaction", 'f5_avg'),
        ("Preparation Readiness", 'f6_avg'),
        ("Study Materials Quality", 'f7_avg'),
        ("Time Management", 'f8_avg'),
        ("Assessment Fairness", 'f9_avg'),
        ("Overall Teaching Effectiveness", 'f10_avg')
    ]
    
    compiled_areas = []
    for label, fallback_key in ui_labels:
        score = row[fallback_key] if (row and row[fallback_key] is not None) else 0.0
        compiled_areas.append({'metric': label, 'avg_score': score})
        
    # Lower metrics bubbles right up to the top for the Admin view
    compiled_areas.sort(key=lambda x: x['avg_score'])
    return [area for area in compiled_areas if area['avg_score'] <= 4.0]
    

# --- PER-QUESTION RADAR BREAKDOWN FOR IMPROVEMENT ---
def get_prof_question_breakdown(prof_name):
    conn = get_db_connection()
    query = """
        SELECT 
            ROUND(AVG(f.f1), 1) as f1_avg, ROUND(AVG(f.f2), 1) as f2_avg,
            ROUND(AVG(f.f3), 1) as f3_avg, ROUND(AVG(f.f4), 1) as f4_avg,
            ROUND(AVG(f.f5), 1) as f5_avg, ROUND(AVG(f.f6), 1) as f6_avg,
            ROUND(AVG(f.f7), 1) as f7_avg, ROUND(AVG(f.f8), 1) as f8_avg,
            ROUND(AVG(f.f9), 1) as f9_avg, ROUND(AVG(f.f10), 1) as f10_avg
        FROM feedback f
        JOIN professors p ON f.prof_id = p.id
        WHERE p.name = ?
    """
    row = conn.execute(query, (prof_name,)).fetchone()
    conn.close()
    
    if not row or row['f1_avg'] is None:
        return None
        
    return {
        "Concept Mastery": row['f1_avg'],
        "Syllabus Pace": row['f2_avg'],
        "Practical Demos": row['f3_avg'],
        "Doubt Solving": row['f4_avg'],
        "Class Interaction": row['f5_avg'],
        "Preparation Readiness": row['f6_avg'],
        "Study Materials Quality": row['f7_avg'],
        "Time Management": row['f8_avg'],
        "Assessment Fairness": row['f9_avg'],
        "Overall Teaching Effectiveness": row['f10_avg']
    }

def get_courses_by_sem(sem_value):
    conn = get_db_connection()
    search_val = str(sem_value).replace("Semester ", "").replace("Masters Semester ", "M").strip()
    query = "SELECT * FROM courses WHERE sem LIKE ?"
    courses = conn.execute(query, (f"%{search_val}%",)).fetchall()
    conn.close()
    return courses

def add_professor(name, dept, email):
    conn = get_db_connection()
    conn.execute("INSERT INTO professors (name, dept, email) VALUES (?, ?, ?)", (name, dept, email))
    conn.commit()
    conn.close()

def add_course(name, code, credits, sem):
    conn = get_db_connection()
    conn.execute("INSERT INTO courses (name, code, credits, sem) VALUES (?, ?, ?, ?)", (name, code, credits, sem))
    conn.commit()
    conn.close()