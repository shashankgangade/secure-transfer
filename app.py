import os
import sqlite3
import secrets
import string
import time
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash

app = Flask(__name__)
app.secret_key = "supersecretkey"
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# DB setup
def init_db():
    conn = sqlite3.connect("files.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS files (
                 id TEXT PRIMARY KEY,
                 filename TEXT,
                 otp TEXT,
                 expiry INTEGER,
                 used INTEGER)""")
    conn.commit()
    conn.close()

init_db()

def get_db_connection():
    conn = sqlite3.connect("files.db")
    conn.row_factory = sqlite3.Row
    return conn

# Generate random OTP
def generate_otp(length=6):
    return ''.join(secrets.choice(string.digits) for _ in range(length))

@app.route("/", methods=["GET", "POST"])
def upload_file():
    if request.method == "POST":
        if "file" not in request.files:
            flash("No file part")
            return redirect(request.url)

        file = request.files["file"]
        if file.filename == "":
            flash("No selected file")
            return redirect(request.url)

        if file:
            file_id = secrets.token_hex(8)
            otp = generate_otp()
            filename = file_id + "_" + file.filename
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)

            expiry = int(time.time()) + 300  # expires in 5 mins

            conn = get_db_connection()
            conn.execute("INSERT INTO files (id, filename, otp, expiry, used) VALUES (?, ?, ?, ?, ?)",
                         (file_id, filename, otp, expiry, 0))
            conn.commit()
            conn.close()

            link = url_for("enter_otp", file_id=file_id, _external=True)
            return f"""
            ✅ File uploaded!<br>
            Share this link with recipient: <a href='{link}'>{link}</a><br>
            OTP (share separately): <b>{otp}</b><br>
            Link expires in 5 minutes.
            """

    return render_template("upload.html")

@app.route("/enter_otp/<file_id>", methods=["GET", "POST"])
def enter_otp(file_id):
    if request.method == "POST":
        entered_otp = request.form["otp"]
        conn = get_db_connection()
        file = conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()

        if file is None:
            return "❌ Invalid file link"

        if file["used"]:
            return "❌ Link already used"

        if time.time() > file["expiry"]:
            return "❌ Link expired"

        if entered_otp == file["otp"]:
            conn.execute("UPDATE files SET used = 1 WHERE id = ?", (file_id,))
            conn.commit()
            conn.close()
            return redirect(url_for("download_file", filename=file["filename"]))
        else:
            flash("Invalid OTP")
    return render_template("enter_otp.html", file_id=file_id)

@app.route("/download/<filename>")
def download_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)

