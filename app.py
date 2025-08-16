from flask import Flask, render_template, request, redirect, url_for, session, send_file
import sqlite3
import csv
import io
import pandas as pd

app = Flask(__name__)
app.secret_key = "mysecretkey"   # Needed for session login

# ------------------ Database Setup ------------------
def init_db():
    conn = sqlite3.connect("students.db")
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        roll_no TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        department TEXT NOT NULL,
        email TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()

init_db()

# ------------------ Routes ------------------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        # Simple static login (for demo, no DB users yet)
        if username == "admin" and password == "admin123":
            session["user"] = username
            return redirect(url_for("dashboard"))
        else:
            return render_template("login.html", error="Invalid credentials!")
    return render_template("login.html")


@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("students.db")
    cursor = conn.cursor()

    query = "SELECT * FROM students"
    params = ()

    # Handle search/filter
    if request.method == "POST":
        search_name = request.form.get("search_name")
        search_dept = request.form.get("search_dept")

        query = "SELECT * FROM students WHERE 1=1"
        if search_name:
            query += " AND name LIKE ?"
            params += (f"%{search_name}%",)
        if search_dept and search_dept != "All":
            query += " AND department=?"
            params += (search_dept,)

    cursor.execute(query, params)
    students = cursor.fetchall()
    conn.close()

    return render_template("dashboard.html", students=students)


@app.route("/add", methods=["POST"])
def add_student():
    roll_no = request.form["roll_no"]
    name = request.form["name"]
    department = request.form["department"]
    email = request.form["email"]

    conn = sqlite3.connect("students.db")
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO students VALUES (?, ?, ?, ?)", 
                       (roll_no, name, department, email))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    conn.close()

    return redirect(url_for("dashboard"))


@app.route("/delete/<string:roll_no>")
def delete_student(roll_no):
    conn = sqlite3.connect("students.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM students WHERE roll_no=?", (roll_no,))
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))


@app.route("/export")
def export_csv():
    conn = sqlite3.connect("students.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students")
    rows = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll No", "Name", "Department", "Email"])
    writer.writerows(rows)
    output.seek(0)

    return send_file(io.BytesIO(output.getvalue().encode()), 
                     mimetype="text/csv",
                     as_attachment=True,
                     download_name="students.csv")


# ---------------- Excel Import ----------------
@app.route("/import", methods=["POST"])
def import_excel():
    if "file" not in request.files:
        return redirect("/dashboard")

    file = request.files["file"]

    if file.filename == "":
        return redirect("/dashboard")

    if file and file.filename.endswith(".xlsx"):
        df = pd.read_excel(file)

        # Expect columns: Roll No, Name, Department, Email
        conn = sqlite3.connect("students.db")
        c = conn.cursor()

        for _, row in df.iterrows():
            try:
                c.execute("INSERT INTO students VALUES (?, ?, ?, ?)", 
                          (row["Roll No"], row["Name"], row["Department"], row["Email"]))
            except sqlite3.IntegrityError:
                # Skip if roll number already exists
                continue

        conn.commit()
        conn.close()

    return redirect("/dashboard")


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
