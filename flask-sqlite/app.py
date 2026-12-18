"""Flask + SQLite Student Management REST API for CRUD and Keploy testing."""

import logging
import os
import re

from dotenv import load_dotenv
from flask import Blueprint, Flask, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import BadRequest, HTTPException

from models import Student, db

ALLOWED_FIELDS = frozenset({"name", "age"})
MAX_PER_PAGE = 100
MAX_PAGE = 100_000
SQLITE_MAX_INT = 9_223_372_036_854_775_807
SORT_COLUMNS = {"id": Student.id, "name": Student.name, "age": Student.age}
_ASCII_INT_RE = re.compile(r"^[+-]?\d+$", re.ASCII)

api = Blueprint("api", __name__)


def _error(message, status):
    return jsonify({"success": False, "error": message}), status


def validate_student_data(data, partial=False):
    """Validate create/update JSON payloads and return an error message or None."""
    if not isinstance(data, dict):
        return "JSON body must be an object"
    if not data:
        return "Missing JSON body"

    unknown = set(data) - ALLOWED_FIELDS
    if unknown:
        return f"Unsupported field(s): {', '.join(sorted(unknown))}"

    if not partial:
        if "name" not in data:
            return "Missing 'name'"
        if "age" not in data:
            return "Missing 'age'"

    if "name" in data:
        if not isinstance(data["name"], str) or not data["name"].strip():
            return "Invalid 'name'"
        if len(data["name"].strip()) > 100:
            return "'name' too long"

    if "age" in data:
        # Reject bool explicitly because bool subclasses int in Python.
        if isinstance(data["age"], bool) or not isinstance(data["age"], int):
            return "Invalid 'age'"
        if data["age"] < 0 or data["age"] > 150:
            return "'age' out of valid range"

    return None


def _parse_json_object():
    """Require JSON Content-Type and return a parsed JSON object dict."""
    if not request.is_json:
        return None, _error("Content-Type must be application/json", 415)
    try:
        data = request.get_json()
    except BadRequest:
        return None, _error("Invalid JSON", 400)
    if not isinstance(data, dict):
        return None, _error("JSON body must be an object", 400)
    return data, None


def _parse_ascii_int(raw):
    """Parse an integer strictly from ASCII digits (rejects underscores and Unicode numerals)."""
    stripped = raw.strip()
    if not _ASCII_INT_RE.fullmatch(stripped):
        raise ValueError("Invalid integer")
    return int(stripped)


def _get_student_or_404(student_id):
    """Look up a student by ID while guarding against out-of-range 64-bit SQLite integers."""
    if student_id < 1 or student_id > SQLITE_MAX_INT:
        return None, _error("Student not found", 404)
    student = db.session.get(Student, student_id)
    if not student:
        return None, _error("Student not found", 404)
    return student, None


def _commit_session():
    """Commit the current DB session or roll back and return a 500 response."""
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Database error during commit")
        return _error("Database error", 500)
    return None


def _escape_like(value):
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@api.route("/", methods=["GET"])
def home():
    return jsonify({"success": True, "message": "Flask Student API"}), 200


@api.route("/health", methods=["GET"])
def health():
    """Readiness probe returning 200 once the app is serving."""
    return jsonify({"success": True, "status": "ok"}), 200


@api.route("/students", methods=["GET"])
def get_students():
    """List students with pagination, sorting, and optional name/age filters."""
    try:
        page = _parse_ascii_int(request.args.get("page", "1"))
        per_page = _parse_ascii_int(request.args.get("per_page", "10"))
    except ValueError:
        return _error("'page' and 'per_page' must be integers", 400)

    if page < 1 or per_page < 1:
        return _error("'page' and 'per_page' must be positive integers", 400)
    if page > MAX_PAGE:
        return _error(f"'page' must not exceed {MAX_PAGE}", 400)

    sort_by = request.args.get("sort", "id")
    order = request.args.get("order", "asc")
    if sort_by not in SORT_COLUMNS:
        return _error(f"Invalid 'sort'; choose from: {', '.join(SORT_COLUMNS)}", 400)
    if order not in ("asc", "desc"):
        return _error("'order' must be 'asc' or 'desc'", 400)

    students_query = db.select(Student)

    name_filter = request.args.get("name", "").strip()
    if name_filter:
        escaped = _escape_like(name_filter)
        students_query = students_query.filter(
            Student.name.ilike(f"%{escaped}%", escape="\\")
        )

    age_filter = request.args.get("age", "").strip()
    if age_filter:
        try:
            age_value = _parse_ascii_int(age_filter)
        except ValueError:
            return _error("'age' must be an integer between 0 and 150", 400)
        if age_value < 0 or age_value > 150:
            return _error("'age' must be an integer between 0 and 150", 400)
        students_query = students_query.filter(Student.age == age_value)

    sort_col = SORT_COLUMNS[sort_by]
    primary = sort_col.desc() if order == "desc" else sort_col.asc()
    order_clauses = [primary] if sort_by == "id" else [primary, Student.id.asc()]
    students_query = students_query.order_by(*order_clauses)

    pagination = db.paginate(
        students_query,
        page=page,
        per_page=per_page,
        max_per_page=MAX_PER_PAGE,
        error_out=False,
    )
    return jsonify({
        "success": True,
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "total_pages": pagination.pages,
        "students": [s.to_dict() for s in pagination.items],
    }), 200


@api.route("/students/<int:student_id>", methods=["GET"])
def get_student(student_id):
    student, err = _get_student_or_404(student_id)
    if err:
        return err
    return jsonify({"success": True, "student": student.to_dict()}), 200


@api.route("/students", methods=["POST"])
def add_student():
    data, err = _parse_json_object()
    if err:
        return err
    validation_error = validate_student_data(data)
    if validation_error:
        return _error(validation_error, 400)

    student = Student(name=data["name"].strip(), age=data["age"])
    db.session.add(student)
    err = _commit_session()
    if err:
        return err
    return jsonify({
        "success": True,
        "id": student.id,
        "name": student.name,
        "age": student.age,
    }), 201


@api.route("/students/<int:student_id>", methods=["PUT"])
def update_student(student_id):
    student, err = _get_student_or_404(student_id)
    if err:
        return err
    data, err = _parse_json_object()
    if err:
        return err
    validation_error = validate_student_data(data, partial=True)
    if validation_error:
        return _error(validation_error, 400)

    if "name" in data:
        student.name = data["name"].strip()
    if "age" in data:
        student.age = data["age"]

    err = _commit_session()
    if err:
        return err
    return jsonify({
        "success": True,
        "message": "Updated",
        "student": student.to_dict(),
    }), 200


@api.route("/students/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    student, err = _get_student_or_404(student_id)
    if err:
        return err
    db.session.delete(student)
    err = _commit_session()
    if err:
        return err
    return jsonify({"success": True, "message": "Deleted"}), 200


def create_app(test_config=None):
    """Create and configure the Flask Student API application."""
    if test_config is None:
        load_dotenv()

    flask_app = Flask(__name__)
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "DATABASE_URI", "sqlite:///students.db"
    )
    flask_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    if test_config:
        flask_app.config.update(test_config)

    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO)

    db.init_app(flask_app)
    flask_app.extensions["db_ready"] = False

    def ensure_tables():
        if not flask_app.extensions.get("db_ready"):
            db.create_all()
            flask_app.extensions["db_ready"] = True

    if test_config is not None:
        with flask_app.app_context():
            ensure_tables()

    @flask_app.before_request
    def _init_db():
        ensure_tables()

    flask_app.register_blueprint(api)

    @flask_app.errorhandler(Exception)
    def handle_exception(e):
        if isinstance(e, HTTPException):
            return _error(e.name or "HTTP Error", e.code or 500)
        flask_app.logger.exception("Unhandled error")
        return _error("Internal server error", 500)

    flask_app.ensure_tables = ensure_tables
    return flask_app


app = create_app()

if __name__ == "__main__":
    with app.app_context():
        app.ensure_tables()
    app.run(debug=False, port=int(os.getenv("PORT", "5000")))
