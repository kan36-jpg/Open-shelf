import json
import logging
from functools import lru_cache

import boto3
import psycopg2
from botocore.config import Config
from flask import Flask, jsonify, request
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

secrets = boto3.client(
    "secretsmanager",
    region_name="us-east-1",
    config=Config(
        connect_timeout=5,
        read_timeout=5,
        retries={"max_attempts": 2}
    )
)

@lru_cache(maxsize=1)
def database_credentials():
    response = secrets.get_secret_value(
        SecretId="open-shelf/database"
    )
    return json.loads(response["SecretString"])

def connect_database():
    secret = database_credentials()
    return psycopg2.connect(
        host=secret["host"],
        port=int(secret["port"]),
        dbname=secret["dbname"],
        user=secret["username"],
        password=secret["password"],
        sslmode="verify-full",
        sslrootcert="/etc/open-shelf/db-trust-bundle.crt",
        connect_timeout=5,
        options="-c statement_timeout=5000"
    )

@app.route("/api/health")
def health():
    return jsonify(status="ok")

@app.route("/api/books")
def books():
    query = request.args.get("q", "").strip()

    if len(query) > 200:
        return jsonify(error="Search must be 200 characters or fewer."), 400

    connection = None
    try:
        connection = connect_database()
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT id, title, author, genre,
                       publication_year, description
                FROM public.books
                WHERE title ILIKE %s OR author ILIKE %s
                ORDER BY title, id
                LIMIT 50
                """,
                ("%" + query + "%", "%" + query + "%")
            )
            return jsonify(books=[dict(row) for row in cursor.fetchall()])
    except Exception:
        app.logger.exception("Catalog lookup failed")
        return jsonify(error="Catalog is temporarily unavailable."), 503
    finally:
        if connection is not None:
            connection.close()

from flask import g
from token_auth import require_login

@app.route("/api/reading-list", methods=["GET"])
@require_login
def reading_list():
    connection = None
    try:
        connection = connect_database()
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT b.id, b.title, b.author, b.genre,
                       b.publication_year, b.description, r.added_at
                FROM public.reading_list r
                JOIN public.books b ON b.id = r.book_id
                WHERE r.user_sub = %s
                ORDER BY r.added_at DESC, b.id
                """,
                (g.user_sub,)
            )
            return jsonify(books=[dict(row) for row in cursor.fetchall()])
    except Exception:
        app.logger.exception("Reading list lookup failed")
        return jsonify(error="Reading list is temporarily unavailable."), 503
    finally:
        if connection is not None:
            connection.close()

@app.route("/api/reading-list/<int:book_id>", methods=["POST", "DELETE"])
@require_login
def change_reading_list(book_id):
    if book_id < 1 or book_id > 2147483647:
        return jsonify(error="Invalid book ID."), 400

    connection = None
    try:
        connection = connect_database()
        with connection:
            with connection.cursor() as cursor:
                if request.method == "POST":
                    cursor.execute(
                        "SELECT id FROM public.books WHERE id = %s",
                        (book_id,)
                    )
                    if cursor.fetchone() is None:
                        return jsonify(error="Book not found."), 404
                    cursor.execute(
                        """
                        INSERT INTO public.reading_list (user_sub, book_id)
                        VALUES (%s, %s)
                        ON CONFLICT (user_sub, book_id) DO NOTHING
                        """,
                        (g.user_sub, book_id)
                    )
                else:
                    cursor.execute(
                        """
                        DELETE FROM public.reading_list
                        WHERE user_sub = %s AND book_id = %s
                        """,
                        (g.user_sub, book_id)
                    )
        return jsonify(status="saved" if request.method == "POST" else "removed")
    except Exception:
        app.logger.exception("Reading list update failed")
        return jsonify(error="Reading list is temporarily unavailable."), 503
    finally:
        if connection is not None:
            connection.close()
