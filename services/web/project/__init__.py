from datetime import datetime

from flask import Flask, render_template, request, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text


app = Flask(__name__)
app.config.from_object("project.config.Config")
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
