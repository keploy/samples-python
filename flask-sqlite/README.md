# Flask + SQLite Sample App with Keploy

A minimal **Student Management REST API** built with Flask, Flask-SQLAlchemy, and SQLite, demonstrating input validation, pagination/filtering, unit tests, and **API record-and-replay testing with [Keploy](https://keploy.io)**.

---

## Tech Stack

- **Flask** (`3.1.3`) & **Flask-SQLAlchemy** (`3.1.1`)
- **SQLite** (local file DB, zero external setup)
- **python-dotenv** (`1.2.4`) for optional `.env` configuration (`DATABASE_URI`, `PORT`)
- **Keploy** for recording and replaying API test cases

---

## Endpoints

| Method   | Endpoint         | Description |
| -------- | ---------------- | ----------- |
| `GET`    | `/`              | Welcome response (`{"success": true, "message": "Flask Student API"}`) |
| `GET`    | `/health`        | Readiness probe (`{"success": true, "status": "ok"}`) |
| `GET`    | `/students`      | List students (`page`, `per_page`, `name`, `age`, `sort`, `order`) |
| `GET`    | `/students/<id>` | Fetch a single student by ID |
| `POST`   | `/students`      | Create a student (`{"name": str, "age": int}`) |
| `PUT`    | `/students/<id>` | Partially or fully update a student (`name` and/or `age`) |
| `DELETE` | `/students/<id>` | Delete a student by ID |

---

## Setup & Run

1. **Clone and set up a virtual environment**

```bash
git clone https://github.com/<your-username>/samples-python.git
cd samples-python/flask-sqlite

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. **Configure `.env` (optional)**

```bash
# Default DB is sqlite:///students.db
DATABASE_URI=sqlite:///students.db
PORT=5000
```

3. **Run the app** (with your virtual environment activated):

```bash
source .venv/bin/activate   # if not already active
python app.py
```

For production deployments, serve `app:app` using a WSGI server (such as Gunicorn or Waitress) instead of `app.run()`.

---

## Running Unit Tests

```bash
python -m unittest discover -s tests -v
```

---

## Running Keploy Tests (Linux)

### 1. Install Keploy CLI

Requires Linux kernel `5.10+` and `curl` (no installer script is left in the repo):

```bash
source /dev/stdin <<<"$(curl -fsSL https://keploy.io/install.sh || echo 'echo Keploy installer download failed >&2; return 1')"
keploy --version
```

### 2. Record API Tests

Reset any existing SQLite DB so auto-increment IDs start at `1`, start Keploy in record mode, and drive traffic with `curl` (avoid browser requests so browser cookies are not captured):

```bash
source .venv/bin/activate
rm -rf instance
sudo -E env PATH="$PATH" keploy record -c "python app.py"
```

In a second terminal:

```bash
curl http://localhost:5000/
curl http://localhost:5000/health
curl http://localhost:5000/students

curl -X POST http://localhost:5000/students \
     -H "Content-Type: application/json" \
     -d '{"name": "Alice", "age": 21}'

curl -X POST http://localhost:5000/students \
     -H "Content-Type: application/json" \
     -d '{"name": "Bob", "age": 22}'

curl "http://localhost:5000/students?page=1&per_page=5&name=ali&age=21&sort=name&order=asc"
curl http://localhost:5000/students/1

curl -X PUT http://localhost:5000/students/1 \
     -H "Content-Type: application/json" \
     -d '{"name": "Alice Updated", "age": 22}'

curl -X DELETE http://localhost:5000/students/1
curl -X DELETE http://localhost:5000/students/2
```

Stop recording with `Ctrl+C`.

### 3. Replay & Test

Reset `instance/` before replaying so the database matches the clean starting state from recording:

```bash
source .venv/bin/activate
rm -rf instance
sudo -E env PATH="$PATH" keploy test -c "python app.py" --delay 10
```

### 4. Test Summary & HTML Report

![Keploy Test Run Summary](assets/summary.png)

After running `keploy test`, view the generated HTML report at [keploy/reports/test-run-0/report.html](keploy/reports/test-run-0/report.html):

```bash
# Open directly in your browser
xdg-open keploy/reports/test-run-0/report.html

# Or serve locally and visit http://localhost:8080/test-run-0/report.html
python3 -m http.server 8080 --directory keploy/reports
```

---

## Folder Structure

```text
flask-sqlite/
├── app.py               # Flask app, routes, validation, pagination, error handling
├── models.py            # Student SQLAlchemy model & check constraints
├── tests/
│   └── test_app.py      # Unit & API tests
├── requirements.txt     # Pinned dependencies
├── .coveragerc          # Coverage config
├── keploy.yml           # Keploy config (ignores dynamic Date/Server headers)
├── keploy/              # Recorded Keploy tests & local reports
├── assets/
│   └── summary.png      # Keploy test run summary screenshot
└── README.md
```
