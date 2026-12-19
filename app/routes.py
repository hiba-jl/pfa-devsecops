"""Pages web et API JSON de MiniTickets."""

import hashlib
from functools import wraps

from flask import Blueprint, abort, jsonify, redirect, render_template, request, session, url_for
from psycopg.errors import UniqueViolation

from .db import get_db

bp = Blueprint("main", __name__)


def hash_password(password: str) -> str:
    # FAILLE V3 : MD5 est cassé et sans sel.
    return hashlib.md5(password.encode()).hexdigest()


def verify_password(password_hash: str, password: str) -> bool:
    return password_hash == hash_password(password)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify(error="authentification requise"), 401
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)

    return wrapped


def find_tickets(query: str = ""):
    # FAILLE V1 : injection SQL, la saisie est collée dans la requête.
    sql = (
        f"SELECT id, title, body FROM tickets WHERE owner_id = {session['user_id']} "
        f"AND title ILIKE '%{query}%' ORDER BY id DESC"
    )
    return get_db().execute(sql).fetchall()


def create_ticket(title: str, body: str) -> int:
    row = get_db().execute(
        "INSERT INTO tickets (owner_id, title, body) VALUES (%s, %s, %s) RETURNING id",
        (session["user_id"], title, body),
    )
    return row.fetchone()["id"]


@bp.get("/health")
def health():
    get_db().execute("SELECT 1")
    return jsonify(status="ok")


@bp.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or len(password) < 8:
            error = "Nom requis et mot de passe de 8 caractères minimum."
        else:
            try:
                get_db().execute(
                    "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
                    (username, hash_password(password)),
                )
                return redirect(url_for("main.login"))
            except UniqueViolation:
                error = "Ce nom est déjà pris."
    return render_template("auth.html", title="Créer un compte", error=error), 400 if error else 200


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = (
            get_db()
            .execute("SELECT * FROM users WHERE username = %s", (request.form.get("username", ""),))
            .fetchone()
        )
        if user and verify_password(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("main.index"))
        error = "Identifiants invalides."
    return render_template("auth.html", title="Connexion", error=error), 401 if error else 200


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if title:
            create_ticket(title, request.form.get("body", ""))
        return redirect(url_for("main.index"))
    query = request.args.get("q", "")
    return render_template("index.html", tickets=find_tickets(query), q=query)


@bp.get("/api/tickets")
@login_required
def api_list():
    return jsonify(find_tickets(request.args.get("q", "")))


@bp.post("/api/tickets")
@login_required
def api_create():
    data = request.get_json()
    title = data.get("title") if isinstance(data, dict) else None
    if not isinstance(title, str) or not title.strip():
        return jsonify(error="title requis"), 400
    return jsonify(id=create_ticket(title.strip(), str(data.get("body", "")))), 201


@bp.get("/api/tickets/<int:ticket_id>")
@login_required
def api_get(ticket_id: int):
    # FAILLE V4 : IDOR, on ne vérifie pas que le ticket appartient à l'utilisateur.
    ticket = (
        get_db()
        .execute("SELECT id, title, body FROM tickets WHERE id = %s", (ticket_id,))
        .fetchone()
    )
    if ticket is None:
        abort(404)
    return jsonify(ticket)
