import streamlit as st
import sqlite3
import hashlib
import secrets
import re
import uuid
from datetime import date, timedelta

# ---------------- PAGE CONFIG ----------------

st.set_page_config(
    page_title="AI Travel Booking System",
    page_icon="✈️",
    layout="wide"
)

DB_NAME = "travel_booking.db"


# ---------------- DATABASE ----------------

def get_connection():
    return sqlite3.connect(DB_NAME)


def create_database():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            destination TEXT NOT NULL,
            start_date TEXT NOT NULL,
            return_date TEXT NOT NULL,
            travellers INTEGER NOT NULL,
            budget REAL NOT NULL,
            requirements TEXT,
            status TEXT DEFAULT 'Confirmed',
            payment_status TEXT DEFAULT 'Pending',
            payment_method TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            booking_id TEXT NOT NULL,
            rating INTEGER NOT NULL,
            comments TEXT
        )
    """)

    # Preserve older database versions
    cur.execute("PRAGMA table_info(bookings)")
    columns = [row[1] for row in cur.fetchall()]

    if "payment_status" not in columns:
        cur.execute("""
            ALTER TABLE bookings
            ADD COLUMN payment_status TEXT DEFAULT 'Pending'
        """)

    if "payment_method" not in columns:
        cur.execute("""
            ALTER TABLE bookings
            ADD COLUMN payment_method TEXT
        """)

    conn.commit()
    conn.close()


# ---------------- PASSWORD SECURITY ----------------

def hash_password(password):
    salt = secrets.token_hex(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()

    return salt + ":" + hashed


def verify_password(password, stored):
    try:
        salt, saved_hash = stored.split(":")

        new_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            salt.encode(),
            200000
        ).hex()

        return secrets.compare_digest(
            new_hash,
            saved_hash
        )
    except ValueError:
        return False


# ---------------- SIGNUP ----------------

def register_user(name, email, phone, password):
    conn = get_connection()
    cur = conn.cursor()

    try:
        cur.execute("""
            INSERT INTO users
            (name, email, phone, password)
            VALUES (?, ?, ?, ?)
        """, (
            name,
            email,
            phone,
            hash_password(password)
        ))

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


# ---------------- LOGIN ----------------

def login_user(email, password):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, name, email, phone, password
        FROM users
        WHERE email=?
    """, (email,))

    user = cur.fetchone()
    conn.close()

    if user and verify_password(password, user[4]):
        return user

    return None


# ---------------- BOOKING ----------------

def save_booking(user_id, destination, start,
                 end, travellers, budget, requirements):

    conn = get_connection()
    cur = conn.cursor()

    booking_id = "TRIP-" + uuid.uuid4().hex[:8].upper()

    cur.execute("""
        INSERT INTO bookings (
            booking_id, user_id, destination,
            start_date, return_date, travellers,
            budget, requirements, status,
            payment_status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        booking_id,
        user_id,
        destination,
        str(start),
        str(end),
        travellers,
        budget,
        requirements,
        "Confirmed",
        "Pending"
    ))

    conn.commit()
    conn.close()

    return booking_id


def get_bookings(user_id):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT booking_id, destination,
        start_date, return_date, travellers,
        budget, requirements, status,
        payment_status, payment_method
        FROM bookings
        WHERE user_id=?
        ORDER BY id DESC
    """, (user_id,))

    result = cur.fetchall()
    conn.close()

    return result


# ---------------- PAYMENT ----------------

def make_payment(booking_id, user_id, method):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE bookings
        SET payment_status=?, payment_method=?
        WHERE booking_id=? AND user_id=?
        AND status='Confirmed'
        AND payment_status='Pending'
    """, (
        "Paid (Demo)",
        method,
        booking_id,
        user_id
    ))

    conn.commit()
    changed = cur.rowcount
    conn.close()

    return changed > 0


# ---------------- CANCELLATION ----------------

def cancel_booking(booking_id, user_id):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE bookings
        SET status='Cancelled',
            payment_status=CASE
                WHEN payment_status='Paid (Demo)'
                THEN 'Refund Requested (Demo)'
                ELSE 'Not Applicable'
            END
        WHERE booking_id=?
        AND user_id=?
        AND status='Confirmed'
    """, (booking_id, user_id))

    conn.commit()
    changed = cur.rowcount
    conn.close()

    return changed > 0


# ---------------- FEEDBACK ----------------

def save_feedback(user_id, booking_id, rating, comments):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO feedback
        (user_id, booking_id, rating, comments)
        VALUES (?, ?, ?, ?)
    """, (
        user_id,
        booking_id,
        rating,
        comments
    ))

    conn.commit()
    conn.close()


# ---------------- BUDGET CALCULATOR ----------------

def calculate_budget(budget):

    transport = budget * 0.30
    accommodation = budget * 0.35
    food = budget * 0.20
    sightseeing = budget * 0.15

    return {
        "Transport": transport,
        "Accommodation": accommodation,
        "Food": food,
        "Sightseeing": sightseeing
    }


# ---------------- SAMPLE ITINERARY ----------------

def generate_itinerary(destination, days):

    activities = [
        "Explore popular tourist attractions",
        "Visit local sightseeing locations",
        "Discover local food and restaurants",
        "Explore cultural and historical places",
        "Enjoy shopping and local markets",
        "Visit nature and scenic locations",
        "Enjoy leisure activities and relaxation"
    ]

    st.subheader("Your Trip Itinerary")

    for day in range(1, days + 1):

        activity = activities[(day - 1) % len(activities)]

        with st.expander(
            f"Day {day} - {destination}"
        ):
            st.write("Morning: Explore " + destination)
            st.write("Afternoon: " + activity)
            st.write("Evening: Local food and relaxation")


# ---------------- INITIALIZE ----------------

create_database()

if "user" not in st.session_state:
    st.session_state.user = None


# ---------------- WEBSITE HEADER ----------------

st.title("✈️ AI MINI TRIP PLANNER")
st.subheader("Your Smart Travel Booking System")

st.write(
    "Plan your journey, manage bookings "
    "and explore new destinations!"
)

st.divider()


# ==================================================
# LOGIN AND SIGNUP
# ==================================================

if st.session_state.user is None:

    login_tab, signup_tab = st.tabs(
        ["Login", "Create Account"]
    )

    # LOGIN

    with login_tab:

        st.header("Welcome Back!")

        with st.form("login_form"):

            email = st.text_input("Email Address")

            password = st.text_input(
                "Password",
                type="password"
            )

            login_button = st.form_submit_button(
                "Login",
                use_container_width=True
            )

            if login_button:

                user = login_user(
                    email.strip().lower(),
                    password
                )

                if user:
                    st.session_state.user = user
                    st.rerun()

                else:
                    st.error("Invalid email or password.")

    # SIGNUP

    with signup_tab:

        st.header("Create Your Account")

        with st.form("signup_form"):

            name = st.text_input("Full Name")

            new_email = st.text_input(
                "Email Address"
            )

            phone = st.text_input(
                "Contact Number"
            )

            new_password = st.text_input(
                "Create Password",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password"
            )

            signup_button = st.form_submit_button(
                "Sign Up",
                use_container_width=True
            )

            if signup_button:

                if not all([
                    name.strip(),
                    new_email.strip(),
                    phone.strip(),
                    new_password,
                    confirm_password
                ]):
                    st.error("Fill all fields.")

                elif not re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    new_email.strip()
                ):
                    st.error("Enter a valid email.")

                elif not re.fullmatch(
                    r"\+?[0-9]{10,13}",
                    phone.strip()
                ):
                    st.error("Enter a valid phone number.")

                elif len(new_password) < 8:
                    st.error("Password needs at least 8 characters.")

                elif new_password != confirm_password:
                    st.error("Passwords do not match.")

                else:

                    success = register_user(
                        name.strip(),
                        new_email.strip().lower(),
                        phone.strip(),
                        new_password
                    )

                    if success:
                        st.success(
                            "Account created! Please login."
                        )
                    else:
                        st.error(
                            "Email already registered."
                        )


# ==================================================
# LOGGED-IN USER DASHBOARD
# ==================================================

else:

    user = st.session_state.user

    st.success("Welcome, " + user[1] + "! 🎉")

    st.write("Email:", user[2])
    st.write("Contact:", user[3])

    st.divider()

    menu = st.sidebar.selectbox(
        "Travel Menu",
        [
            "Dashboard",
            "Book a Trip",
            "My Bookings",
            "Payments",
            "Feedback"
        ]
    )

    st.sidebar.write("---")

    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.rerun()

    # ----------------------------------------------
    # DASHBOARD
    # ----------------------------------------------

    if menu == "Dashboard":

        st.header("🏠 Your Travel Dashboard")

        bookings = get_bookings(user[0])

        total = len(bookings)
        confirmed = sum(
            1 for b in bookings if b[7] == "Confirmed"
        )

        cancelled = sum(
            1 for b in bookings if b[7] == "Cancelled"
        )

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Bookings", total)
        col2.metric("Confirmed Trips", confirmed)
        col3.metric("Cancelled Trips", cancelled)

        st.info(
            "Start planning your next adventure!"
        )

        if st.button("Plan My Next Trip"):
            st.info("Select 'Book a Trip' from the sidebar.")

    # ----------------------------------------------
    # BOOK A TRIP
    # ----------------------------------------------

    elif menu == "Book a Trip":

        st.header("🌍 Plan Your Trip")

        st.write("Enter your travel details below.")

        destination = st.text_input(
            "Destination",
            placeholder="Example: Ooty, Goa, Kerala"
        )

        col1, col2 = st.columns(2)

        with col1:
            start_date = st.date_input(
                "Departure Date",
                value=date.today(),
                min_value=date.today()
            )

        with col2:
            return_date = st.date_input(
                "Return Date",
                value=date.today() + timedelta(days=1),
                min_value=date.today() + timedelta(days=1)
            )

        travellers = st.number_input(
            "Number of Travellers",
            min_value=1,
            max_value=20,
            value=1
        )

        budget = st.number_input(
            "Choose Your Total Budget (₹)",
            min_value=1000,
            max_value=1000000,
            value=10000,
            step=1000
        )

        requirements = st.text_area(
            "Special Requirements",
            placeholder="Family trip, hotel preference, food preference..."
        )

        st.divider()

        st.subheader("💰 Estimated Budget Breakdown")

        breakdown = calculate_budget(budget)

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Transport",
                f"₹{breakdown['Transport']:,.0f}"
            )

            st.metric(
                "Accommodation",
                f"₹{breakdown['Accommodation']:,.0f}"
            )

        with col2:
            st.metric(
                "Food",
                f"₹{breakdown['Food']:,.0f}"
            )

            st.metric(
                "Sightseeing",
                f"₹{breakdown['Sightseeing']:,.0f}"
            )

        st.caption(
            "These are estimated allocations, "
            "not actual supplier prices."
        )

        if st.button(
            "Generate Trip & Confirm Booking ✈️",
            use_container_width=True
        ):

            if not destination.strip():

                st.error("Enter your destination.")

            elif return_date <= start_date:

                st.error(
                    "Return date must be after departure date."
                )

            else:

                booking_id = save_booking(
                    user[0],
                    destination.strip(),
                    start_date,
                    return_date,
                    travellers,
                    budget,
                    requirements.strip()
                )

                st.success("Trip booked successfully!")

                st.subheader("Booking Confirmation")

                st.write("Booking ID:", booking_id)
                st.write("Destination:", destination)
                st.write("Departure:", start_date)
                st.write("Return:", return_date)
                st.write("Travellers:", travellers)
                st.write("Total Budget: ₹", budget)

                days = (return_date - start_date).days

                generate_itinerary(
                    destination,
                    days
                )

                st.info(
                    "Your booking is saved. "
                    "Visit Payments to try demo payment."
                )

    # ----------------------------------------------
    # MY BOOKINGS
    # ----------------------------------------------

    elif menu == "My Bookings":

        st.header("📋 My Booking History")

        bookings = get_bookings(user[0])

        if not bookings:

            st.info("No bookings available.")

        else:

            for booking in bookings:

                with st.expander(
                    booking[0] + " - " + booking[1]
                ):

                    st.write("Booking ID:", booking[0])
                    st.write("Destination:", booking[1])
                    st.write("Departure:", booking[2])
                    st.write("Return:", booking[3])
                    st.write("Travellers:", booking[4])
                    st.write("Budget: ₹", booking[5])
                    st.write("Requirements:", booking[6])
                    st.write("Booking Status:", booking[7])
                    st.write("Payment Status:", booking[8])

                    if booking[7] == "Confirmed":

                        if st.button(
                            "Cancel This Booking",
                            key="cancel_" + booking[0]
                        ):

                            if cancel_booking(
                                booking[0],
                                user[0]
                            ):
                                st.warning(
                                    "Booking cancellation recorded."
                                )
                                st.rerun()

                    else:

                        st.caption("This booking is cancelled.")

    # ----------------------------------------------
    # PAYMENTS
    # ----------------------------------------------

    elif menu == "Payments":

        st.header("💳 Payment Center")

        bookings = get_bookings(user[0])

        pending = [
            b for b in bookings
            if b[8] == "Pending" and b[7] == "Confirmed"
        ]

        if not pending:

            st.info("No pending payments.")

        else:

            for booking in pending:

                st.subheader(
                    booking[0] + " - " + booking[1]
                )

                st.write("Amount: ₹", booking[5])

                method = st.selectbox(
                    "Select Payment Method",
                    ["UPI (Demo)", "Card (Demo)", "Net Banking (Demo)"],
                    key="method_" + booking[0]
                )

                if st.button(
                    "Complete Demo Payment",
                    key="pay_" + booking[0]
                ):

                    success = make_payment(
                        booking[0],
                        user[0],
                        method
                    )

                    if success:

                        st.success(
                            "Demo payment successful!"
                        )

                        st.info(
                            "No real money was transferred."
                        )

                        st.rerun()

                    else:
                        st.error("Payment could not be completed.")

        st.caption(
            "Demo only: No real payment gateway is connected. "
            "Never enter actual card or UPI credentials here."
        )

    # ----------------------------------------------
    # FEEDBACK
    # ----------------------------------------------

    elif menu == "Feedback":

        st.header("⭐ Share Your Feedback")

        bookings = get_bookings(user[0])

        eligible = [
            b for b in bookings if b[7] == "Confirmed"
        ]

        if not eligible:

            st.info(
                "You need a confirmed booking to submit feedback."
            )

        else:

            booking_options = {
                b[0] + " - " + b[1]: b[0]
                for b in eligible
            }

            selected = st.selectbox(
                "Select Your Booking",
                list(booking_options.keys())
            )

            rating = st.slider(
                "Rate Your Experience",
                min_value=1,
                max_value=5,
                value=5
            )

            comments = st.text_area(
                "Your Comments",
                placeholder="Tell us about your experience..."
            )

            if st.button("Submit Feedback"):

                save_feedback(
                    user[0],
                    booking_options[selected],
                    rating,
                    comments.strip()
                )

                st.success(
                    "Thank you for your feedback! ❤️"
                )


# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "AI Mini Trip Planner | Smart Travel Booking System"
)
