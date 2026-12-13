import os
from datetime import datetime

from flask import (
    Flask, render_template, request, abort,
    session, redirect, url_for
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash


app = Flask(__name__)
app.config.from_object("project.config.Config")
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

db = SQLAlchemy(app)


@app.route("/")
def home():
    direction = request.args.get("direction")
    params = {"limit": 21}

    query = """
        SELECT
            t.id_tweets,
            u.screen_name,
            t.created_at,
            t.text
        FROM tweets t
        JOIN users u ON t.id_users = u.id_users
    """

    if direction is not None:
        try:
            params["ts"] = datetime.fromisoformat(
                request.args["ts"]
            )
            params["tid"] = int(request.args["tid"])

            if params["ts"].tzinfo is None:
                abort(400)

            if not 0 < params["tid"] <= 9223372036854775807:
                abort(400)

        except (ValueError, KeyError, OverflowError):
            abort(400)

    if direction == "older":
        query += """
            WHERE (t.created_at, t.id_tweets) < (:ts, :tid)
            ORDER BY t.created_at DESC, t.id_tweets DESC
        """
    elif direction == "newer":
        query += """
            WHERE (t.created_at, t.id_tweets) > (:ts, :tid)
            ORDER BY t.created_at ASC, t.id_tweets ASC
        """
    elif direction is None:
        query += """
            ORDER BY t.created_at DESC, t.id_tweets DESC
        """
    else:
        abort(400)

    query += " LIMIT :limit"

    rows = db.session.execute(
        text(query), params
    ).mappings().all()

    tweets = rows[:20]

    if direction == "newer":
        tweets.reverse()
        has_newer = len(rows) > 20
        has_older = True
    else:
        has_newer = direction == "older"
        has_older = len(rows) > 20

    return render_template(
        "home.html",
        tweets=tweets,
        has_newer=has_newer,
        has_older=has_older
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("home"))

    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        query = text("""
            SELECT u.id_users, u.screen_name,
                   c.password_hash
            FROM users u
            JOIN credentials c
                ON u.id_users = c.id_users
            WHERE u.screen_name = :username
        """)

        user = db.session.execute(
            query, {"username": username}
        ).mappings().first()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            session.clear()
            session["user_id"] = user["id_users"]
            session["username"] = user["screen_name"]

            return redirect(url_for("home"))

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/create_account", methods=["GET", "POST"])
def create_account():
    if "user_id" in session:
        return redirect(url_for("home"))

    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not password:
            error = "Username and password are required."

        elif password != confirm:
            error = "Passwords do not match."

        else:
            user_id = db.session.execute(
                text("""
                    INSERT INTO users (screen_name)
                    VALUES (:username)
                    ON CONFLICT (screen_name) DO NOTHING
                    RETURNING id_users
                """),
                {"username": username}
            ).scalar()

            if user_id is None:
                db.session.rollback()
                error = "Username already exists."

            else:
                db.session.execute(
                    text("""
                        INSERT INTO credentials
                            (id_users, password_hash)
                        VALUES (:user_id, :password_hash)
                    """),
                    {
                        "user_id": user_id,
                        "password_hash": generate_password_hash(password)
                    }
                )

                db.session.commit()

                return redirect(url_for("login"))

    return render_template("create_account.html", error=error)


@app.route("/create_message", methods=["GET", "POST"])
def create_message():
    if "user_id" not in session:
        return redirect(url_for("login"))

    error = None

    if request.method == "POST":
        message = request.form.get("message", "")

        if not message.strip():
            error = "Message cannot be empty."

        else:
            db.session.execute(
                text("""
                    INSERT INTO tweets (id_users, text)
                    VALUES (:user_id, :message)
                """),
                {
                    "user_id": session["user_id"],
                    "message": message
                }
            )

            db.session.commit()

            return redirect(url_for("home"))

    return render_template("create_message.html", error=error)
