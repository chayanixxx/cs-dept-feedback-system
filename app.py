from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response
import random
import database 
from functools import wraps


app = Flask(__name__)
app.secret_key = 'su_secret_key_123'
from flask_mail import Mail, Message

   

# --- PROFESSOR OTP CONFIG ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'chayanikadutta465@gmail.com' # Your Gmail
app.config['MAIL_PASSWORD'] = 'baes bhfm oibh xjae'    # Your App Password
mail = Mail(app)

# Ensure database tables exist on startup
database.init_db()
# --- SECURE PROFESSOR LOGIN (No Registration Needed) ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').strip().lower()
        
        # STEP 1: Check if this email was ALREADY added by the Admin
        prof = database.get_prof_by_email(email)
        
        if prof:
            # STEP 2: Generate and Store OTP
            otp = str(random.randint(100000, 999999))
            session['prof_otp'] = otp
            session['temp_email'] = email
            session['temp_name'] = prof['name'] # Get name from the DB registry
            
            # STEP 3: Send the OTP via Gmail
            try:
                msg = Message('Sibsagar University - Faculty Access Code', 
                              sender=app.config['MAIL_USERNAME'], 
                              recipients=[email])
                msg.body = f"Hello Prof. {prof['name']},\n\nYour secure access code for the Feedback Dashboard is: {otp}\n\nIf you did not request this, please contact the CS Department Admin."
                mail.send(msg)
                
                flash("A secure code has been sent to your registered university email.", "info")
                return redirect(url_for('verify_otp'))
            except Exception as e:
                flash("Mail server error. Please contact Admin.", "danger")
        else:
            # SECURITY: Do not allow unknown emails to get an OTP
            flash("This email is not registered in the Faculty Database. Please contact the Admin to be added.", "danger")
            
    return render_template('login.html')

@app.route('/verify', methods=['GET', 'POST'])
def verify_otp():
    if request.method == 'POST':
        user_otp = request.form.get('otp')
        if user_otp == session.get('prof_otp'):
            # AUTH SUCCESS
            session['prof_logged_in'] = True
            session['prof_email'] = session.get('temp_email')
            session['prof_name'] = session.get('temp_name')
            
            # Clear temporary OTP data
            session.pop('prof_otp', None)
            
            return redirect(url_for('prof_dashboard'))
        else:
            flash("Invalid Code. Please check your email and try again.", "danger")
            
    return render_template('verify.html')
# --- THE PRIVATE DASHBOARD (The "Big Change") ---

@app.route('/dashboard')
def prof_dashboard():
    # 1. Access Control
    if not session.get('prof_logged_in'):
        return redirect(url_for('prof_login'))
    
    logged_in_name = session.get('prof_name')
    
    # 2. Fetch Live High-Resolution Data
    my_feedback = database.get_feedback_for_prof(logged_in_name)
    
    feedback_list = []
    pos, neu, neg = 0, 0, 0
    total_cumulative_rating = 0

    # Dictionaries to accumulate the sum and entry count for each individual question
    question_sums = {f'f{i}': 0.0 for i in range(1, 11)}
    question_counts = {f'f{i}': 0 for i in range(1, 11)}

    for row in my_feedback:
        f = dict(row) 
        
        # Look up all 10 individual faculty metrics for this feedback entry
        entry_scores = []
        for i in range(1, 11):
            key = f'f{i}'
            val = f.get(key)
            if val is not None:
                score_val = float(val)
                entry_scores.append(score_val)
                question_sums[key] += score_val
                question_counts[key] += 1

        # Calculate a runtime average for this SPECIFIC submission card row
        if entry_scores:
            row_avg = sum(entry_scores) / len(entry_scores)
        else:
            # Fallback to structural rating if individual metrics are somehow absent
            row_avg = float(f.get('rating') or 0.0)

        f['avg_score'] = round(row_avg, 1)  # Seamlessly populates the stars in your row markup
        total_cumulative_rating += row_avg

        # Sentiment Counter
        s = f.get('sentiment', 'Neutral')
        if s == 'Positive': pos += 1
        elif s == 'Negative': neg += 1
        else: neu += 1
        
        feedback_list.append(f)

    # 3. Final Analytical Calculations
    total_count = len(feedback_list)
    final_avg = round(total_cumulative_rating / total_count, 1) if total_count > 0 else 0.0
    
    # Generate the itemized averages matched to the human-readable UI names
    ui_questions_labels = [
        "Concept Mastery",
        "Syllabus Pace",
        "Practical Demos",
        "Doubt Solving",
        "Class Interaction",
        "Preparation Readiness",
        "Study Materials Quality",
        "Time Management",
        "Assessment Fairness",
        "Overall Teaching Effectiveness"
    ]
    
    detailed_metrics = {}
    for idx, label in enumerate(ui_questions_labels, start=1):
        key = f'f{idx}'
        if question_counts[key] > 0:
            detailed_metrics[label] = round(question_sums[key] / question_counts[key], 1)
        else:
            detailed_metrics[label] = 0.0

    stats = {
        'total_feedback': total_count,
        'avg_rating': final_avg,
        'sentiment_counts': [pos, neu, neg],
        'sentiment_percent': int((pos / total_count) * 100) if total_count > 0 else 0,
        'neg_percent': int((neg / total_count) * 100) if total_count > 0 else 0,
        'trend_values': [3.5, 3.8, 4.2, final_avg], 
        'trend_labels': ['Week 1', 'Week 2', 'Week 3', 'Current']
    }

    # 4. Render Template with Both General and Granular Data
    return render_template('dashboard.html', 
                           name=logged_in_name, 
                           feedbacks=feedback_list, 
                           stats=stats,
                           detailed_metrics=detailed_metrics, # Sent directly to fuel your UI breakdown blocks!
                           hide_footer=True)
@app.route('/')
def home():
    return render_template('index.html')



@app.route('/feedback')
def feedback_page():
    # Force the semester to be a string and strip any hidden spaces
    selected_sem = request.args.get('semester', '').strip()
    
    # Check if we even got a semester
    if not selected_sem:
        return "Error: No semester selected. Go back and try again.", 400

    profs_list = database.get_all_profs()
    
    # CALL THE FILTERED FUNCTION (Crucial step)
    courses_list = database.get_courses_by_semester(selected_sem)
    
    return render_template('feedback.html', 
                           profs=profs_list, 
                           courses=courses_list, 
                           sem=selected_sem)




@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    prof_id = request.form.get('professor')  
    course_id = request.form.get('course')   
    semester = request.form.get('semester')
    
    p_comment = request.form.get('prof_feedback', '')
    c_comment = request.form.get('course_feedback', '')
    i_comment = request.form.get('infra_feedback', '')
    combined_comment = f"Faculty: {p_comment} | Course: {c_comment} | Infra: {i_comment}"

    # Extract all 30 specific question ratings
    f_scores = [int(request.form.get(f'f{x}', 0)) for x in range(1, 11)]
    c_scores = [int(request.form.get(f'c{x}', 0)) for x in range(1, 11)]
    i_scores = [int(request.form.get(f'i{x}', 0)) for x in range(1, 11)]

    # Use the core Faculty group average to determine the sentiment label
    faculty_avg = sum(f_scores) / 10.0 if f_scores else 0
    if faculty_avg >= 4.0:
        sentiment = "Positive"
    elif faculty_avg >= 2.8:
        sentiment = "Neutral"
    else:
        sentiment = "Negative"

    # Save cleanly to SQLite
    database.save_feedback(
        prof_id=prof_id,
        course_id=course_id,
        sem=semester,
        comment=combined_comment,
        sentiment=sentiment,
        f_scores=f_scores,
        c_scores=c_scores,
        i_scores=i_scores
    )

    return render_template('thank_you.html')

@app.route('/thank-you')
def thank_you():
    return render_template('thank_you.html')

@app.route('/student/login')
def student_login():
    return render_template('student_login.html') 




# ... (your other code) ...

@app.route('/access_feedback', methods=['POST'])
def access_feedback():
    student_name = request.form.get('name')
    roll_no = request.form.get('roll')
    selected_sem = request.form.get('semester') # e.g., "1", "2", or "3"

    # 1. Get ONLY the courses for the student's semester
    filtered_courses = database.get_courses_by_sem(selected_sem)
    
    # 2. Get ALL professors (as you requested)
    all_profs = database.get_all_profs()

    # 3. Send to the SAME feedback.html
    return render_template('feedback.html', 
                           profs=all_profs, 
                           courses=filtered_courses, 
                           student=student_name,
                           sem=selected_sem)





# 1. Set your secret Admin credentials
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "password123"



# 2. Create the Gatekeeper (Decorator)
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # If 'is_admin' is not in the session, kick them to login
        if not session.get('is_admin'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function



# 3. The Login Route
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        user = request.form.get('username')
        pw = request.form.get('password')
        
        if user == ADMIN_USERNAME and pw == ADMIN_PASSWORD:
            session['is_admin'] = True  # They are officially logged in
            return redirect(url_for('admin_dashboard'))
        else:
            return "<h1>Wrong Credentials! <a href='/admin/login'>Try again</a></h1>"
            
    return render_template('admin_login.html')




# 4. Protect your Admin Dashboard
# 4. Protect your Admin Dashboard
@app.route('/admin')
@admin_required
def admin_dashboard():
    # 1. Fetch ALL stats as dictionaries
    all_prof_stats = database.get_all_prof_analytics() 
    
    # 2. Fetch specific category averages for infrastructure and course content
    course_ratings = database.get_avg_by_course()
    infra_avg = database.get_overall_infra_avg()
    
    # NEW FEATURE: Fetch the critical areas that need improvement
    improvement_data = database.get_improvement_areas()
    
    # 3. Prepare data for the Comparison Chart
    names = [row['prof_name'] for row in all_prof_stats]
    ratings = [row['avg_rating'] for row in all_prof_stats]

    # 4. Return everything safely inside the context of the admin dashboard route
    return render_template('admin.html', 
                           profs=database.get_all_profs(), 
                           courses=database.get_all_courses(),
                           stats=all_prof_stats,
                           course_ratings=course_ratings,
                           infra_avg=infra_avg,
                           chart_names=names,
                           chart_ratings=ratings,
                           improvement_data=improvement_data,  # Passed here!
                           hide_footer=True)
# 5. Logout Route
@app.route('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    return redirect(url_for('home'))



@app.route('/admin/add_prof', methods=['POST'])
def add_prof():
    database.add_professor(request.form.get('name'), request.form.get('dept'), request.form.get('email'))
    return redirect(url_for('admin_dashboard'))



@app.route('/admin/add_course', methods=['POST'])
def add_course():
    database.add_course(request.form.get('name'), request.form.get('code'), request.form.get('credits'), request.form.get('sem'))
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_prof/<int:prof_id>')
def delete_professor_route(prof_id):
    database.delete_professor(prof_id) # Calls the function in database.py
    return redirect('/admin')

@app.route('/admin/delete_course/<int:id>')
def delete_course_route(course_id):
    database.delete_course(course_id) # Calls the function in database.py
    return redirect('/admin')


import io
from flask import make_response
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.barcharts import VerticalBarChart

@app.route('/admin/generate_pdf_report')
@admin_required
def generate_pdf_report():
    # ---------------- DATA ----------------
    all_data = database.get_full_report_data() or []
    avg_rating = database.get_overall_infra_avg() or 0
    total_res = len(all_data)

    # ---------------- SAFE DIVISION ----------------
    def safe_percent(val):
        return round((val / total_res) * 100, 2) if total_res > 0 else 0

    # Fixed keys to match your updated database output (Sentiment vs sentiment)
    positive = sum(1 for r in all_data if str(r.get('Sentiment', r.get('sentiment'))).lower() == 'positive')
    negative = sum(1 for r in all_data if str(r.get('Sentiment', r.get('sentiment'))).lower() == 'negative')
    neutral = total_res - positive - negative

    # ---------------- PDF SETUP ----------------
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=40)
    elements = []
    styles = getSampleStyleSheet()

    # ---------------- TITLE ----------------
    elements.append(Paragraph("University Feedback Analytics Report", styles['Title']))
    elements.append(Paragraph(
        f"Generated on: {datetime.now().strftime('%d %b %Y, %H:%M')}",
        styles['Normal']
    ))
    elements.append(Spacer(1, 20))

    # ---------------- SUMMARY ----------------
    summary_data = [
        ["Total Responses", "Avg Rating", "Positive %", "Negative %"],
        [
            total_res,
            f"{avg_rating}/5",
            f"{safe_percent(positive)}%",
            f"{safe_percent(negative)}%"
        ]
    ]

    summary_table = Table(summary_data, colWidths=[130]*4)
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, 1), 20),
        ('TEXTCOLOR', (0, 1), (-1, 1), colors.HexColor("#1e293b")),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('BOX', (0, 0), (-1, -1), 1.5, colors.black),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.grey),
    ]))

    elements.append(Spacer(1, 10))
    elements.append(summary_table)
    elements.append(Spacer(1, 30))

    # ---------------- CHART ----------------
    def create_rating_chart(data):
        rating_counts = [0, 0, 0, 0, 0]
        for row in data:
            try:
                # Check both lowercase and uppercase 'Rating'
                val = row.get('Rating', row.get('rating', 0))
                r = int(val)
                if 1 <= r <= 5:
                    rating_counts[r-1] += 1
            except:
                pass

        drawing = Drawing(400, 200)
        chart = VerticalBarChart()
        chart.x = 50
        chart.y = 30
        chart.height = 125
        chart.width = 300
        chart.data = [rating_counts]
        chart.categoryAxis.categoryNames = ['1', '2', '3', '4', '5']
        drawing.add(chart)
        return drawing

    elements.append(Paragraph("Rating Distribution", styles['Heading2']))
    elements.append(create_rating_chart(all_data))
    elements.append(Spacer(1, 20))

    # ---------------- SENTIMENT ----------------
    elements.append(Paragraph("Sentiment Analysis", styles['Heading2']))
    sentiment_table = Table([
        ["Type", "Count"],
        ["Positive", positive],
        ["Negative", negative],
        ["Neutral", neutral]
    ])
    sentiment_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
    ]))
    elements.append(sentiment_table)
    elements.append(Spacer(1, 20))

    # ---------------- INSIGHTS ----------------
    elements.append(Paragraph("Key Insights", styles['Heading2']))
    try:
        top_entry = max(all_data, key=lambda x: x.get('Rating', x.get('rating', 0)))
        top_prof = top_entry.get('Professor', 'N/A')
    except:
        top_prof = "N/A"

    insights = [
        f"• Total {total_res} feedback responses analyzed.",
        f"• Average rating: {avg_rating}/5.",
        f"• Top Performance: {top_prof}.",
        f"• Positive feedback: {safe_percent(positive)}%."
    ]
    for line in insights:
        elements.append(Paragraph(line, styles['Normal']))
        elements.append(Spacer(1, 5))

    elements.append(Spacer(1, 20))

    # ---------------- DATA TABLE (CRITICAL FIX) ----------------
    elements.append(Paragraph("Full Response Data", styles['Heading2']))

    # Match exact keys from your database JOINs
    columns = ["id", "Professor", "Course", "Semester", "Rating", "Sentiment"]
    column_names = ["ID", "Faculty", "Paper", "Sem", "Score", "Sentiment"]

    data_rows = [column_names]
    for row in all_data:
        row_data = []
        for col in columns:
            # Use .get() for both cases to be safe
            val = row.get(col, row.get(col.lower(), ""))
            if col == "Rating" and val != "":
                val = f"{val}/5"
            row_data.append(str(val))
        data_rows.append(row_data)

    data_table = Table(data_rows, repeatRows=1)
    data_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.indigo),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.whitesmoke])
    ]))

    elements.append(data_table)

    # ---------------- BUILD ----------------
    doc.build(elements)
    buffer.seek(0)
    return make_response(buffer.read(), {
        'Content-Type': 'application/pdf',
        'Content-Disposition': 'inline; filename=University_Feedback_Report.pdf'
    })


import csv
from io import StringIO
from flask import make_response

@app.route('/admin/download_report')
@admin_required
def download_report():
    # Remove the [cite: 52] from the line below
    data = database.get_full_report_data() 
    
    if not data:
        return "No data found to export", 404

    # 2. Create the CSV in memory
    si = StringIO()
    cw = csv.DictWriter(si, fieldnames=data[0].keys())
    cw.writeheader()
    cw.writerows(data)
    
    # 3. Create the response
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=University_Feedback.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@app.route('/logout')
def logout():
    session.clear()
    # If your home page function is named 'home', change 'index' to 'home'
    return redirect(url_for('home'))



if __name__ == '__main__':
    app.run(debug=True)