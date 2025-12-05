from flask import Flask, render_template, request, redirect, flash, url_for
import sqlite3
import re
import os

app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_in_production'

# Database file path
DATABASE = 'student_management.db'

# ---------- DATABASE CONNECTION ----------
def get_db_connection():
    try:
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row  # This makes rows behave like dictionaries
        return conn
    except sqlite3.Error as e:
        flash(f'Database connection failed: {str(e)}', 'danger')
        return None

def init_db():
    """Initialize the database with the students table"""
    conn = get_db_connection()
    if conn:
        try:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    class TEXT NOT NULL,
                    roll_no TEXT NOT NULL UNIQUE,
                    gender TEXT NOT NULL,
                    address TEXT,
                    email TEXT,
                    phone TEXT
                )
            ''')
            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            print(f'Error initializing database: {str(e)}')
            if conn:
                conn.close()

# ---------- VALIDATION FUNCTIONS ----------
def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone):
    pattern = r'^[+]?[\d\s\-\(\)]{10,15}$'
    return re.match(pattern, phone) is not None

def validate_student_data(name, cls, roll, gender, email=None, phone=None):
    errors = []
    
    if not name or len(name.strip()) < 2:
        errors.append("Name must be at least 2 characters long")
    
    if not cls or len(cls.strip()) < 1:
        errors.append("Class is required")
    
    if not roll or len(str(roll).strip()) < 1:
        errors.append("Roll number is required")
    
    if not gender or gender not in ['Male', 'Female', 'Other']:
        errors.append("Please select a valid gender")
    
    if email and email.strip() and not validate_email(email.strip()):
        errors.append("Please enter a valid email address")
    
    if phone and phone.strip() and not validate_phone(phone.strip()):
        errors.append("Please enter a valid phone number")
    
    return errors

# ---------- HOME PAGE ----------
@app.route('/')
def index():
    return render_template('index.html')

# ---------- ADD STUDENT ----------
@app.route('/add', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        cls = request.form.get('class', '').strip()
        roll = request.form.get('roll_no', '').strip()
        gender = request.form.get('gender', '')
        address = request.form.get('address', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()

        # Validate input
        errors = validate_student_data(name, cls, roll, gender, email, phone)
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('add_student.html')

        conn = get_db_connection()
        if conn is None:
            return render_template('add_student.html')
            
        cursor = None
        try:
            cursor = conn.cursor()
            
            # Check if roll number already exists
            cursor.execute("SELECT id FROM students WHERE roll_no = ?", (roll,))
            if cursor.fetchone():
                flash('Roll number already exists!', 'danger')
                return render_template('add_student.html')
            
            cursor.execute("""
                INSERT INTO students (name, class, roll_no, gender, address, email, phone)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (name, cls, roll, gender, address, email, phone))
            conn.commit()
            flash('Student added successfully!', 'success')
            return redirect(url_for('view_students'))
            
        except sqlite3.Error as e:
            conn.rollback()
            flash(f'Error adding student: {str(e)}', 'danger')
            return render_template('add_student.html')
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    return render_template('add_student.html')

# ---------- VIEW STUDENTS ----------
@app.route('/view')
def view_students():
    conn = get_db_connection()
    if conn is None:
        return render_template('view_student.html', students=[])
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students ORDER BY id DESC")
        students = cursor.fetchall()
        return render_template('view_student.html', students=students)
        
    except sqlite3.Error as e:
        flash(f'Error retrieving students: {str(e)}', 'danger')
        return render_template('view_student.html', students=[])
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ---------- UPDATE STUDENT ----------
@app.route('/update/<int:id>', methods=['GET', 'POST'])
def update_student(id):
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed!', 'danger')
        return redirect(url_for('view_students'))
        
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE id=?", (id,))
        student = cursor.fetchone()
        
        if not student:
            flash('Student not found!', 'danger')
            return redirect(url_for('view_students'))

        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            cls = request.form.get('class', '').strip()
            roll = request.form.get('roll_no', '').strip()
            gender = request.form.get('gender', '')
            address = request.form.get('address', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()

            # Validate input
            errors = validate_student_data(name, cls, roll, gender, email, phone)
            
            if errors:
                for error in errors:
                    flash(error, 'danger')
                return render_template('update_student.html', student=student)

            # Check if roll number already exists for other students
            cursor.execute("SELECT id FROM students WHERE roll_no = ? AND id != ?", (roll, id))
            if cursor.fetchone():
                flash('Roll number already exists for another student!', 'danger')
                return render_template('update_student.html', student=student)
            
            cursor.execute("""
                UPDATE students SET name=?, class=?, roll_no=?, gender=?,
                address=?, email=?, phone=? WHERE id=?
            """, (name, cls, roll, gender, address, email, phone, id))
            conn.commit()
            flash('Student updated successfully!', 'success')
            return redirect(url_for('view_students'))

        return render_template('update_student.html', student=student)
        
    except sqlite3.Error as e:
        if conn:
            conn.rollback()
        flash(f'Error updating student: {str(e)}', 'danger')
        return redirect(url_for('view_students'))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ---------- DELETE STUDENT CONFIRMATION ----------
@app.route('/delete/<int:id>')
def delete_student_confirm(id):
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed!', 'danger')
        return redirect(url_for('view_students'))
        
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE id=?", (id,))
        student = cursor.fetchone()
        
        if not student:
            flash('Student not found!', 'danger')
            return redirect(url_for('view_students'))
            
        return render_template('delete_student.html', student=student)
        
    except sqlite3.Error as e:
        flash(f'Error retrieving student: {str(e)}', 'danger')
        return redirect(url_for('view_students'))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ---------- DELETE STUDENT EXECUTE ----------
@app.route('/delete/confirm/<int:id>')
def delete_student_execute(id):
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed!', 'danger')
        return redirect(url_for('view_students'))
        
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM students WHERE id=?", (id,))
        
        if cursor.rowcount > 0:
            conn.commit()
            flash('Student deleted successfully!', 'success')
        else:
            flash('Student not found!', 'danger')
            
    except sqlite3.Error as e:
        if conn:
            conn.rollback()
        flash(f'Error deleting student: {str(e)}', 'danger')
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            
    return redirect(url_for('view_students'))

if __name__ == '__main__':
    # Initialize database on startup
    init_db()
    print("Database initialized successfully!")
    print(f"Database file: {DATABASE}")
    app.run(debug=True)
