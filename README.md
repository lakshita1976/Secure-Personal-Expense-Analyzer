# Secure Personal Expense Analyzer with GenAI Insights

Mini project – Department of Information Technology, Sri Manakula Vinayagar Engineering College.
Team: Megha K (23UIT082), Lakshita A (23UIT067), Nirubashri R (23UIT090). Guide: Mrs. K. Poornambigai.

The original system ran on AWS Academy Learner Lab (API Gateway → Lambda → S3 → Glue → Athena).
This repository is a runnable local version of the same system with a web frontend and a SQLite database,
using the same API endpoint, fields, dataset and queries shown in the report.

## Architecture mapping

| Report (AWS) | This repo |
| --- | --- |
| API Gateway `POST /expense` | Flask route `POST /expense` (`app.py`) |
| Lambda `ExpenseProcessor` | `save_expense()` in `app.py` (original code in `aws/lambda_function.py`) |
| S3 `expenses/<timestamp>.json` | `storage/expenses/*.json` + SQLite |
| Glue `expense_db` + Athena | SQLite table `expenses` + `/api/analytics` (queries in `aws/athena_queries.sql`) |
| Lambda `expense-analyzer-ml` | `ml_engine.py` – prediction + Normal / Warning / Anomaly |
| GenAI insights (Bedrock / logic) | `genai_insights.py` |
| IAM / access control | Login with hashed passwords, sessions, user/admin roles, audit log |

## Run locally

```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 to see the home page, then log in.

| Account | Email | Password | Access |
| --- | --- | --- | --- |
| Demo user | demo@expense.com | demo123 | Own expenses (the 10 records from the report) |
| Admin | admin@expense.com | admin123 | All users' expenses |

New users can sign up on the Create account page. Each user sees only their own expenses.

The database `expense.db` is created automatically with three tables: `users`, `expenses` and `audit_log`.

## Pages

| URL | Page |
| --- | --- |
| `/` | Home page |
| `/login` | Login |
| `/register` | Create account |
| `/dashboard` | Dashboard (login required) |

## API (all expense endpoints require login)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/register`, `/api/login`, `/api/logout` | Authentication |
| POST | `/expense` | Save an expense (same body as the Postman test, `aws/sample_request.json`) |
| GET | `/api/expenses` | All records |
| DELETE | `/api/expenses/<id>` | Delete a record |
| GET | `/api/analytics` | Total, max, min, count, monthly, category, city, payment |
| GET | `/api/ml` | Prediction and anomaly detection |
| GET | `/api/insights` | Plain-language insights |

## Project structure
```
app.py              Flask API + serves frontend
database.py         SQLite schema and seed
ml_engine.py        Prediction and anomaly detection
genai_insights.py   Insight generation
frontend/           home.html, login.html, register.html, dashboard.html, style.css, auth.js, app.js
data/expenses.csv   Dataset from the report
aws/                Original Lambda code, Athena queries, Postman sample
```
