"""SQLAlchemy Student model and database instance for the Flask Student API."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Student(db.Model):
    """Represents a student record stored in SQLite."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)

    __table_args__ = (
        db.CheckConstraint("length(trim(name)) > 0", name="ck_student_name_nonempty"),
        db.CheckConstraint("age >= 0 AND age <= 150", name="ck_student_age_range"),
    )

    def to_dict(self):
        """Serialize the student record as a JSON-friendly dict."""
        return {"id": self.id, "name": self.name, "age": self.age}
