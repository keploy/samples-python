"""Unit and API tests for the Flask + SQLite Student Management app."""

import os
import subprocess
import sys
import tempfile
import unittest

from sqlalchemy.exc import IntegrityError

from app import create_app
from models import Student, db


class StudentAPITestCase(unittest.TestCase):
    """Covers CRUD routes, validation, pagination/filtering, and DB constraints."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = os.path.join(self.temp_dir.name, "test.db")
        self.app = create_app(
            {"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}"}
        )
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.temp_dir.cleanup()

    def _create_student(self, name="Alice", age=21):
        return self.client.post("/students", json={"name": name, "age": age})

    def test_home_and_health(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.get_json(), {"success": True, "message": "Flask Student API"})

        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json(), {"success": True, "status": "ok"})

    def test_create_and_get_single_student(self):
        resp = self._create_student("  Alice  ", 21)
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            resp.get_json(), {"success": True, "id": 1, "name": "Alice", "age": 21}
        )

        get_resp = self.client.get("/students/1")
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(
            get_resp.get_json(),
            {"success": True, "student": {"id": 1, "name": "Alice", "age": 21}},
        )
        self.assertEqual(self.client.get("/students/999").status_code, 404)
        self.assertEqual(
            self.client.get("/students/99999999999999999999999").status_code, 404
        )

    def test_post_validation_errors(self):
        self.assertEqual(
            self.client.post("/students", data='{"name": "A", "age": 20}').status_code,
            415,
        )
        self.assertEqual(
            self.client.post(
                "/students", data="{bad", content_type="application/json"
            ).status_code,
            400,
        )

        for payload in (
            123,
            ["Alice", 20],
            {},
            {"name": "Alice"},
            {"age": 20},
            {"name": "   ", "age": 20},
            {"name": "x" * 101, "age": 20},
            {"name": "Alice", "age": True},
            {"name": "Alice", "age": "20"},
            {"name": "Alice", "age": -1},
            {"name": "Alice", "age": 151},
            {"name": "Alice", "age": 20, "extra": "nope"},
        ):
            resp = self.client.post("/students", json=payload)
            self.assertEqual(resp.status_code, 400, f"Expected 400 for {payload!r}")

    def test_list_pagination_filtering_and_sorting(self):
        self._create_student("Alice", 21)
        self._create_student("Bob", 22)
        self._create_student("Alicia", 21)
        self._create_student("100% Real", 25)

        resp = self.client.get(
            "/students?name=ali&age=21&page=1&per_page=1&sort=name&order=desc"
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["total_pages"], 2)
        self.assertEqual(data["students"], [{"id": 3, "name": "Alicia", "age": 21}])

        pct = self.client.get("/students?name=%25")
        self.assertEqual(pct.status_code, 200)
        self.assertEqual(pct.get_json()["total"], 1)

        capped = self.client.get("/students?per_page=500")
        self.assertEqual(capped.status_code, 200)
        self.assertEqual(capped.get_json()["per_page"], 100)

    def test_list_invalid_query_params(self):
        for query in (
            "page=abc",
            "page=0",
            "page=-1",
            "per_page=0",
            "age=abc",
            "age=1_0",
            "age=-1",
            "age=151",
            "age=²",
            "sort=grade",
            "order=sideways",
        ):
            self.assertEqual(
                self.client.get(f"/students?{query}").status_code,
                400,
                f"Expected 400 for ?{query}",
            )

    def test_update_and_delete_student(self):
        self._create_student("Alice", 21)

        put_resp = self.client.put("/students/1", json={"age": 22})
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(
            put_resp.get_json()["student"], {"id": 1, "name": "Alice", "age": 22}
        )

        for bad_payload in ({}, {"unknown": "x"}, 123, {"age": True}):
            self.assertEqual(
                self.client.put("/students/1", json=bad_payload).status_code, 400
            )
        self.assertEqual(
            self.client.put("/students/999", json={"name": "X"}).status_code, 404
        )

        self.assertEqual(self.client.delete("/students/1").status_code, 200)
        self.assertEqual(self.client.get("/students/1").status_code, 404)
        self.assertEqual(self.client.delete("/students/1").status_code, 404)

    def test_http_errors_and_check_constraints(self):
        self.assertEqual(self.client.get("/nonexistent").status_code, 404)
        self.assertEqual(self.client.patch("/students").status_code, 405)

        with self.app.app_context():
            db.session.add(Student(name="   ", age=20))
            with self.assertRaises(IntegrityError):
                db.session.commit()
            db.session.rollback()

            db.session.add(Student(name="Valid", age=200))
            with self.assertRaises(IntegrityError):
                db.session.commit()
            db.session.rollback()

    def test_dotenv_loading(self):
        with tempfile.TemporaryDirectory() as env_dir:
            db_path = os.path.join(env_dir, "dotenv.db")
            with open(os.path.join(env_dir, ".env"), "w", encoding="utf-8") as f:
                f.write(f"DATABASE_URI=sqlite:///{db_path}\n")

            env = os.environ.copy()
            env.pop("DATABASE_URI", None)
            env["PYTHONPATH"] = os.path.dirname(
                os.path.dirname(os.path.abspath(__file__))
            )

            out = subprocess.check_output(
                [
                    sys.executable,
                    "-c",
                    (
                        "import app; "
                        "r = app.app.test_client().get('/students'); "
                        "assert r.status_code == 200; "
                        "print(app.app.config['SQLALCHEMY_DATABASE_URI'])"
                    ),
                ],
                cwd=env_dir,
                env=env,
                text=True,
            ).strip()
            self.assertEqual(out, f"sqlite:///{db_path}")
            self.assertTrue(os.path.exists(db_path))


if __name__ == "__main__":
    unittest.main()
