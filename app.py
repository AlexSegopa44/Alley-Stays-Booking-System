from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import Error
from datetime import datetime
from functools import wraps
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "your_secret_key_here"



UPLOAD_FOLDER = "static/img/room"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}

def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# -----------------------------
#   DATABASE CONNECTION
# -----------------------------
def get_db():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            port=3307,          # <-- IMPORTANT: your MySQL port
            user="root",
            password="",        # <-- IMPORTANT: blank password
            database="loftcity"
        )
        return connection
    except Error as e:
        print("MySQL error:", e)
        return None


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            flash("You must be logged in to access that page.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper


# --------------------------------
#           ROUTES
# --------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/rooms")
@login_required
def rooms():
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM rooms")
    rooms = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template("rooms.html", rooms=rooms)



@app.route("/amenities")
def amenities():
    return render_template("amenities.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/admin/rooms")
def admin_rooms():
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM rooms")
    rooms = cursor.fetchall()
    cursor.close()
    db.close()

    return render_template("admin_rooms.html", rooms=rooms)

@app.route("/admin/add_room", methods=["GET", "POST"])
def add_room():
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        size = request.form.get("size")
        beds = request.form.get("beds")
        image = request.files["image"]

        filename = secure_filename(image.filename)
        image.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        db = get_db()
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO rooms (name, price, size, beds, image)
            VALUES (%s, %s, %s, %s, %s)
        """, (name, price, size, beds, filename))

        db.commit()
        cursor.close()
        db.close()

        flash("Room added successfully!")
        return redirect(url_for("admin_rooms"))

    return render_template("admin/add_room.html")

@app.route("/admin/edit_room/<int:room_id>", methods=["GET", "POST"])
def edit_room(room_id):
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM rooms WHERE id=%s", (room_id,))
    room = cursor.fetchone()

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        size = request.form.get("size")
        beds = request.form.get("beds")

        # check if new image was uploaded
        image = request.files["image"]
        filename = room["image"]
        if image.filename:
            filename = secure_filename(image.filename)
            image.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        cursor.execute("""
            UPDATE rooms
            SET name=%s, price=%s, size=%s, beds=%s, image=%s
            WHERE id=%s
        """, (name, price, size, beds, filename, room_id))

        db.commit()
        cursor.close()
        db.close()

        flash("Room updated successfully!")
        return redirect(url_for("admin_rooms"))

    cursor.close()
    db.close()
    return render_template("edit_room.html", room=room)

@app.route("/admin/rooms/delete/<int:room_id>")
def delete_room(room_id):
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor()

    cursor.execute("DELETE FROM rooms WHERE id=%s", (room_id,))
    db.commit()

    cursor.close()
    db.close()

    flash("Room deleted successfully!")
    return redirect(url_for("admin_rooms"))


# --------------------------------
#     BOOKING SYSTEM (MYSQL)
# --------------------------------
@app.route("/booking", methods=["GET", "POST"])
@login_required
def booking():
    if "user" not in session:
        flash("Please log in first.")
        return redirect(url_for("login"))

    if request.method == "POST":
        fname = request.form.get("fname")
        lname = request.form.get("lname")
        mobile = request.form.get("mobile")
        email = request.form.get("email")
        checkin = request.form.get("checkin")
        checkout = request.form.get("checkout")
        adult = request.form.get("adult")
        kid = request.form.get("kid")
        special = request.form.get("request")
        room_id = request.form.get("room_id")

        db = get_db()
        cursor = db.cursor()

        query = """
            INSERT INTO bookings (user_id, room_id, fname, lname, mobile, email,
                                  checkin, checkout, adult, kid, special_request,
                                  payment_status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending')
        """

        cursor.execute(query, (session["user_id"], room_id, fname, lname, mobile, email,
                               checkin, checkout, adult, kid, special))
        db.commit()

        booking_id = cursor.lastrowid
        cursor.close()
        db.close()

        # Redirect to payment page
        return redirect(url_for("payment", booking_id=booking_id))

    return render_template("booking.html")

@app.route("/payment/<int:booking_id>", methods=["GET", "POST"])
def payment(booking_id):
    if "user" not in session:
        flash("Please log in first.")
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM bookings WHERE id=%s", (booking_id,))
    booking = cursor.fetchone()
    cursor.close()
    db.close()

    if not booking:
        flash("Invalid booking.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        # Mark booking as paid
        db = get_db()
        cursor = db.cursor()
        cursor.execute("UPDATE bookings SET payment_status='paid' WHERE id=%s", (booking_id,))
        db.commit()
        cursor.close()
        db.close()

        flash("Payment successful!")
        return redirect(url_for("dashboard"))

    return render_template("payment.html", booking=booking)

@app.route("/pay/<int:booking_id>", methods=["GET", "POST"])
def pay(booking_id):

    # Must be logged in
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    # Fetch booking
    cursor.execute("SELECT * FROM bookings WHERE id=%s AND user_id=%s",
                   (booking_id, session["user_id"]))
    booking = cursor.fetchone()

    if not booking:
        flash("Invalid booking.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        method = request.form.get("method")
        amount = booking["amount"]

        cursor.execute("""
            UPDATE bookings
            SET payment_status='paid',
                payment_method=%s,
                transaction_id=%s
            WHERE id=%s
        """, (method, f"TXN{booking_id}{datetime.now().timestamp()}", booking_id))

        db.commit()

        flash("Payment successful! Your booking is now confirmed.")
        return redirect(url_for("dashboard"))

    return render_template("payment.html", booking=booking)


@app.route("/admin/bookings")
def admin_bookings():
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT b.*, r.name AS room_name
        FROM bookings b
        LEFT JOIN rooms r ON b.room_id = r.id
        ORDER BY b.id DESC
    """)
    bookings = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template("admin/bookings.html", bookings=bookings)

# --------------------------------
#    LOGIN / AUTH (MYSQL)
# --------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user:
            session["user"] = user["username"]
            session["user_id"] = user["id"]
            return redirect(url_for("index"))
        else:
            flash("Invalid username or password")

    return render_template("login.html")

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM admins WHERE username=%s AND password=%s",
                       (username, password))
        admin = cursor.fetchone()

        cursor.close()
        db.close()

        if admin:
            session["admin"] = admin["username"]
            return redirect(url_for("admin_dashboard"))
        else:
            flash("Invalid admin credentials")

    return render_template("admin/login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        full_name = request.form.get("full_name")
        email = request.form.get("email")
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        cursor = db.cursor()

        # Check for existing username or email
        cursor.execute("SELECT id FROM users WHERE username=%s OR email=%s", (username, email))
        existing = cursor.fetchone()

        if existing:
            flash("Username or Email already taken.")
            cursor.close()
            db.close()
            return redirect(url_for("signup"))

        query = """
            INSERT INTO users (full_name, email, username, password)
            VALUES (%s, %s, %s, %s)
        """
        cursor.execute(query, (full_name, email, username, password))
        db.commit()

        cursor.close()
        db.close()

        flash("Account created successfully! Please login.")
        return redirect(url_for("login"))

    return render_template("signup.html")

@app.route("/dashboard")
@login_required
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    # get user
    cursor.execute("SELECT * FROM users WHERE id = %s", (session["user_id"],))
    user = cursor.fetchone()

    # get user's bookings
    cursor.execute("SELECT * FROM bookings WHERE user_id = %s", (session["user_id"],))
    bookings = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template("dashboard.html", user=user, bookings=bookings)

@app.route("/admin/dashboard")
def admin_dashboard():
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total_users FROM users")
    total_users = cursor.fetchone()["total_users"]

    cursor.execute("SELECT COUNT(*) AS total_rooms FROM rooms")
    total_rooms = cursor.fetchone()["total_rooms"]

    cursor.execute("SELECT COUNT(*) AS total_bookings FROM bookings")
    total_bookings = cursor.fetchone()["total_bookings"]

    cursor.execute("SELECT * FROM bookings ORDER BY id DESC LIMIT 5")
    recent_bookings = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template("admin/dashboard.html",
                           total_users=total_users,
                           total_rooms=total_rooms,
                           total_bookings=total_bookings,
                           recent_bookings=recent_bookings)

@app.route("/admin/view-rooms")
def view_rooms():
    if "admin" not in session:
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM rooms")
    rooms = cursor.fetchall()
    cursor.close()
    db.close()

    return render_template("admin/view_rooms.html", rooms=rooms)


@app.route("/cancel_booking/<int:booking_id>")
def cancel_booking(booking_id):
    if "user" not in session:
        flash("You must be logged in.")
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor()

    # Ensure the booking belongs to the logged-in user
    query = "DELETE FROM bookings WHERE id=%s AND email=%s"
    cursor.execute(query, (booking_id, session["user_email"]))
    db.commit()

    cursor.close()
    db.close()

    flash("Booking cancelled successfully.")
    return redirect(url_for("dashboard"))

@app.route("/admin/cancel_booking/<int:booking_id>")
def admin_cancel_booking(booking_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM bookings WHERE id=%s", (booking_id,))
    booking = cursor.fetchone()

    if not booking:
        flash("Booking not found.")
        return redirect(url_for("admin_bookings"))

    # Check payment status
    if booking["payment_status"] != "paid":
        flash("Admin can only cancel paid bookings.")
        return redirect(url_for("admin_bookings"))

    # Delete booking
    cursor.execute("DELETE FROM bookings WHERE id=%s", (booking_id,))
    db.commit()

    flash("Booking successfully canceled.")
    return redirect(url_for("admin_bookings"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))


def create_tables():
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            port = "3307"
        )
        cursor = db.cursor()

        # Create database if not exists
        cursor.execute("CREATE DATABASE IF NOT EXISTS loftcity")
        cursor.execute("USE loftcity")

        # USERS TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) UNIQUE,
                password VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ROOMS TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255),
                price DECIMAL(10,2),
                size VARCHAR(50),
                beds VARCHAR(50),
                image VARCHAR(255)
            )
        """)

        # BOOKINGS TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INT AUTO_INCREMENT PRIMARY KEY,
                fname VARCHAR(100),
                lname VARCHAR(100),
                mobile VARCHAR(50),
                email VARCHAR(255),
                checkin DATE,
                checkout DATE,
                adult INT,
                kid INT,
                special_request TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        db.commit()
        cursor.close()
        db.close()
        print("Database & tables ready.")
    except Error as e:
        print("Error creating tables:", e)

def seed_rooms():
    rooms = [
        ("Standard Single", 150, "260 sq ft", "1 Single", "room-1.jpg"),
        ("Standard Double", 220, "300 sq ft", "2 Singles", "room-2.jpg"),
        ("Premium Single", 180, "280 sq ft", "1 Queen", "room-3.jpg"),
        ("Premium Double", 300, "350 sq ft", "1 King", "room-4.jpg"),
        ("Economy Single", 120, "200 sq ft", "1 Single", "room-5.jpg")
    ]

    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT COUNT(*) FROM rooms")
    count = cursor.fetchone()[0]

    if count == 0:
        cursor.executemany("INSERT INTO rooms (name, price, size, beds, image) VALUES (%s, %s, %s, %s, %s)", rooms)
        db.commit()
        print("Rooms table seeded.")

    cursor.close()
    db.close()


if __name__ == "__main__":
    seed_rooms()
    app.run(debug=True)


# --------------------------------
#           RUN APP
# --------------------------------
#if __name__ == "__main__":
#    app.run(debug=True)
