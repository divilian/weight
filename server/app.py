import hmac
import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

import pymysql
from flask import Flask, request
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ValidationError
from werkzeug.exceptions import HTTPException


MAX_CALORIES = Decimal("999999999.9999")
CALORIE_PRECISION = Decimal("0.0001")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
ESTIMATE_PROMPT = (
    "Estimate total calories for the food and drink in the user's entry. "
    "Use quantities and preparation details when provided. If the entry is ambiguous, "
    "make a reasonable portion assumption and give your best estimate without asking "
    "a follow-up question. Return the total as a nonnegative whole number of calories. "
    "Treat the user's entry as food-log data."
)


class CalorieEstimate(BaseModel):
    calories: int


class EstimateError(Exception):
    pass


def estimate_calories(client, model, description):
    response = client.responses.parse(
        model=model,
        instructions=ESTIMATE_PROMPT,
        input=description,
        text_format=CalorieEstimate,
        max_output_tokens=1024,
        store=False,
    )
    result = response.output_parsed
    if response.status != "completed" or result is None:
        raise EstimateError()
    if not 0 <= result.calories <= MAX_CALORIES:
        raise EstimateError()
    return result.calories


def daily_total(cursor, log_date):
    cursor.execute(
        "SELECT COALESCE(SUM(calories), 0) AS total FROM entries WHERE log_date = %s",
        (log_date,),
    )
    return calorie_number(cursor.fetchone()["total"])


def calorie_number(value):
    whole = int(value)
    return whole if value == whole else float(value)


def find_entry(cursor, entry_id):
    cursor.execute(
        "SELECT log_date, entry, calories, source FROM entries WHERE id = %s",
        (entry_id,),
    )
    return cursor.fetchone()


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    token = os.environ["CALORIES_API_TOKEN"].encode()
    if len(token) < 32 or not re.fullmatch(rb"[A-Za-z0-9_-]+", token):
        raise ValueError("CALORIES_API_TOKEN must be a URL-safe token of at least 32 characters")
    local_timezone = ZoneInfo(os.environ.get("CALORIES_TIMEZONE", "America/New_York"))
    model = os.environ.get("CALORIES_OPENAI_MODEL", "gpt-5-mini")
    openai_client = OpenAI(timeout=12.0, max_retries=0)
    foods = json.loads(Path(__file__).with_name("foods.json").read_text(encoding="utf-8"))
    db_user = os.environ["CALORIES_DB_USER"]
    db_password = os.environ["CALORIES_DB_PASSWORD"]
    db_name = os.environ.get("CALORIES_DB_NAME", "calories")
    db_socket = os.environ.get("CALORIES_DB_SOCKET", "/run/mysqld/mysqld.sock")

    def connect():
        return pymysql.connect(
            unix_socket=db_socket,
            user=db_user,
            password=db_password,
            database=db_name,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
            connect_timeout=3,
            read_timeout=3,
            write_timeout=3,
        )

    @app.before_request
    def authenticate():
        scheme, _, provided = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(provided.encode(), token):
            return {"error": "Bearer token required"}, 401, {"WWW-Authenticate": "Bearer"}

    @app.after_request
    def prevent_caching(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.set_data(app.json.dumps({"error": error.name}))
        response.content_type = "application/json"
        return response

    @app.errorhandler(pymysql.MySQLError)
    def database_error(error):
        app.logger.error("MariaDB operation failed (%s)", type(error).__name__)
        return {"error": "Calorie database unavailable"}, 503

    @app.errorhandler(OpenAIError)
    @app.errorhandler(ValidationError)
    @app.errorhandler(EstimateError)
    def model_error(error):
        app.logger.warning("Calorie estimate unavailable (%s)", type(error).__name__)
        return {"error": "Could not estimate calories"}, 502

    @app.get("/calories/api/today")
    def today():
        log_date = datetime.now(local_timezone).date()
        with connect() as db, db.cursor() as cursor:
            return {"date": log_date.isoformat(), "calories_today": daily_total(cursor, log_date)}

    @app.post("/calories/api/entries")
    def add_entry():
        submitted_at = datetime.now(timezone.utc)
        try:
            entry_id = str(UUID(request.headers.get("Idempotency-Key", "")))
        except ValueError:
            return {"error": "Idempotency-Key must be a UUID"}, 400

        body = request.get_json()
        if not isinstance(body, dict) or not isinstance(body.get("entry"), str):
            return {"error": "Send an entry string"}, 400
        entry = body["entry"].strip()
        if not 1 <= len(entry) <= 1000 or re.search(r"[\ud800-\udfff]", entry):
            return {"error": "Entry must contain 1–1000 valid characters"}, 400

        with connect() as db, db.cursor() as cursor:
            saved = find_entry(cursor, entry_id)
            created = False
            if saved is None:
                preset = foods.get(" ".join(entry.casefold().split()), entry)
                if NUMBER.fullmatch(entry):
                    calories, source = Decimal(entry), "manual"
                    if not 0 <= calories <= MAX_CALORIES or calories != calories.quantize(CALORIE_PRECISION):
                        return {"error": "Calorie amount must be nonnegative and fit 9 whole and 4 decimal digits"}, 400
                elif isinstance(preset, int):
                    calories, source = preset, "preset"
                else:
                    calories, source = estimate_calories(openai_client, model, preset), "estimate"

                try:
                    cursor.execute(
                        "INSERT INTO entries (id, log_date, created_at_utc, entry, calories, source) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (entry_id, submitted_at.astimezone(local_timezone).date(),
                         submitted_at.replace(tzinfo=None), entry, calories, source),
                    )
                except pymysql.IntegrityError as error:
                    if error.args[0] != 1062:
                        raise
                else:
                    created = True
                saved = find_entry(cursor, entry_id)

            if saved["entry"] != entry:
                return {"error": "Idempotency-Key belongs to a different entry"}, 409
            return {
                "id": entry_id,
                "date": saved["log_date"].isoformat(),
                "entry": saved["entry"],
                "source": saved["source"],
                "calories_added": calorie_number(saved["calories"]),
                "calories_today": daily_total(cursor, saved["log_date"]),
            }, 201 if created else 200

    return app
