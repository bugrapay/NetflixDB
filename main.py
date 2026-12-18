"""NetflixDB: a small Flask REST API for user accounts and a film catalogue."""
import json
import os
import secrets
import smtplib
from email.message import EmailMessage
from pathlib import Path

from flask import Flask, abort, current_app, jsonify, request
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from flask_sqlalchemy import SQLAlchemy
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()
jwt = JWTManager()

RESET_MAX_AGE = 15 * 60  # seconds
USER_FIELDS = ("name", "surname", "username", "email", "password", "location")
FILM_FIELDS = ("name", "year", "cast", "director", "genre", "score", "url")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)
    surname = db.Column(db.String, nullable=False)
    username = db.Column(db.String, nullable=False, unique=True)
    email = db.Column(db.String, nullable=False, unique=True)
    password_hash = db.Column(db.String, nullable=False)
    location = db.Column(db.String, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {"id": self.id, "username": self.username, "name": self.name,
                "surname": self.surname, "location": self.location}


class Film(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)
    year = db.Column(db.Integer)
    cast = db.Column(db.String)
    director = db.Column(db.String)
    genre = db.Column(db.String)
    score = db.Column(db.Float)
    url = db.Column(db.String)

    def to_dict(self):
        return {"id": self.id, **{f: getattr(self, f) for f in FILM_FIELDS}}


def json_body(*required):
    """Return the JSON body, or abort with 400 if a required string is missing."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "JSON body expected")
    missing = [f for f in required
               if not isinstance(data.get(f), str) or not data[f].strip()]
    if missing:
        abort(400, "Missing fields: " + ", ".join(missing))
    return data


def own_account(user_id):
    """Return the user, or abort unless the token belongs to that user."""
    if get_jwt_identity() != str(user_id):
        abort(403, "You can only change your own account")
    return db.get_or_404(User, user_id)


def commit_user():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "Username or email is already in use")


def reset_serializer():
    return URLSafeTimedSerializer(current_app.config["JWT_SECRET_KEY"], salt="reset")


def send_reset_email(recipient, token):
    config = current_app.config
    message = EmailMessage()
    message["From"] = config["SMTP_USER"]
    message["To"] = recipient
    message["Subject"] = "Password reset"
    message.set_content(f"Your reset token, valid for 15 minutes:\n\n{token}\n")
    with smtplib.SMTP_SSL(config["SMTP_HOST"], 465, timeout=10) as smtp:
        smtp.login(config["SMTP_USER"], config["SMTP_PASSWORD"])
        smtp.send_message(message)


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///netflixdb.db"),
        # Without JWT_SECRET_KEY a random key is used, so tokens end on restart.
        JWT_SECRET_KEY=os.environ.get("JWT_SECRET_KEY") or secrets.token_hex(32),
        SMTP_HOST=os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        SMTP_USER=os.environ.get("SMTP_USER"),
        SMTP_PASSWORD=os.environ.get("SMTP_PASSWORD"),
    )
    app.config.update(config or {})
    db.init_app(app)
    jwt.init_app(app)

    for code in (400, 403, 404, 409, 503):
        app.register_error_handler(
            code, lambda e: (jsonify(msg=e.description), e.code))

    @app.post("/login")
    def login():
        data = json_body("username", "password")
        user = User.query.filter_by(username=data["username"]).first()
        if user is None or not user.check_password(data["password"]):
            return jsonify(msg="Wrong username or password"), 401
        return jsonify(access_token=create_access_token(identity=str(user.id)))

    @app.get("/users")
    @jwt_required()
    def list_users():
        return jsonify([u.to_dict() for u in User.query.order_by(User.username)])

    @app.post("/users")
    def create_user():
        data = json_body(*USER_FIELDS)
        user = User(**{f: data[f] for f in USER_FIELDS if f != "password"})
        user.set_password(data["password"])
        db.session.add(user)
        commit_user()
        return jsonify(user.to_dict()), 201

    @app.get("/users/<int:user_id>")
    @jwt_required()
    def get_user(user_id):
        return jsonify(db.get_or_404(User, user_id).to_dict())

    @app.patch("/users/<int:user_id>")
    @jwt_required()
    def update_user(user_id):
        user = own_account(user_id)
        data = json_body()
        changes = [f for f in USER_FIELDS if f in data]
        json_body(*changes)
        for field in changes:
            if field == "password":
                user.set_password(data[field])
            else:
                setattr(user, field, data[field])
        commit_user()
        return jsonify(user.to_dict())

    @app.delete("/users/<int:user_id>")
    @jwt_required()
    def delete_user(user_id):
        db.session.delete(own_account(user_id))
        db.session.commit()
        return "", 204

    @app.post("/password/forgot")
    def forgot_password():
        data = json_body("email")
        if not app.config["SMTP_USER"] or not app.config["SMTP_PASSWORD"]:
            abort(503, "Email is not configured")
        user = User.query.filter_by(email=data["email"]).first()
        if user:
            # Part of the current hash makes the token single use.
            token = reset_serializer().dumps([user.id, user.password_hash[-12:]])
            send_reset_email(user.email, token)
        return jsonify(msg="If the address is registered, an email has been sent")

    @app.post("/password/reset")
    def reset_password():
        data = json_body("token", "password")
        try:
            user_id, tail = reset_serializer().loads(data["token"], max_age=RESET_MAX_AGE)
        except BadSignature:
            abort(400, "Invalid or expired token")
        user = db.session.get(User, user_id)
        if user is None or user.password_hash[-12:] != tail:
            abort(400, "Invalid or expired token")
        user.set_password(data["password"])
        db.session.commit()
        return jsonify(msg="Password changed")

    @app.get("/films")
    def list_films():
        return jsonify([f.to_dict() for f in Film.query.order_by(Film.name)])

    @app.post("/films")
    @jwt_required()
    def add_film():
        data = json_body("name")
        film = Film(**{f: data.get(f) for f in FILM_FIELDS})
        db.session.add(film)
        db.session.commit()
        return jsonify(film.to_dict()), 201

    with app.app_context():
        db.create_all()
        if Film.query.first() is None:
            films = json.loads(
                Path(__file__).with_name("films.json").read_text(encoding="utf-8"))
            db.session.add_all(Film(**film) for film in films)
            db.session.commit()

    return app


if __name__ == "__main__":
    create_app().run()
