# NetflixDB

[![Tests](https://github.com/bugrapay/NetflixDB/actions/workflows/tests.yml/badge.svg)](https://github.com/bugrapay/NetflixDB/actions/workflows/tests.yml)

*[Türkçe](README.tr.md)*

A small REST API for user accounts and a film catalogue, built with Flask and SQLite. I wrote the first version in 2023 while learning backend development, and reworked it in 2026 to fix its security problems.

## Features

- Registration and login with JSON Web Tokens
- Hashed passwords; users can only change or delete their own account
- Password reset by email, with a single-use token that expires in 15 minutes
- A film catalogue that starts with eight sample films

## Getting started

```sh
pip install -r requirements.txt
python main.py
```

The API runs on `http://localhost:5000`. The database is created on the first run.

## Endpoints

| Method | Path | Token | Purpose |
|---|---|---|---|
| POST | `/users` | | Register |
| POST | `/login` | | Get an access token |
| GET | `/users`, `/users/<id>` | yes | List users, or show one |
| PATCH | `/users/<id>` | yes | Update your account |
| DELETE | `/users/<id>` | yes | Delete your account |
| POST | `/password/forgot` | | Email a reset token |
| POST | `/password/reset` | | Set a new password with the token |
| GET | `/films` | | List films |
| POST | `/films` | yes | Add a film |

Requests and responses use JSON. Send the token as `Authorization: Bearer <token>`.

## Settings

Set these as environment variables. All are optional.

| Variable | Purpose |
|---|---|
| `JWT_SECRET_KEY` | Signs the tokens. Without it, a random key is used and logins end on restart. |
| `DATABASE_URL` | SQLAlchemy address, SQLite by default |
| `SMTP_USER`, `SMTP_PASSWORD` | Mail account for password resets |
| `SMTP_HOST` | Mail server, `smtp.gmail.com` by default |

## Tests

```sh
pip install pytest
pytest
```

## License

[MIT](LICENSE). This is a learning project and is not affiliated with Netflix.
