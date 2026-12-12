"""ML engine (Module 3, Lambda "expense-analyzer-ml").
Statistical + threshold model: prediction = average of past expenses with trend
adjustment; anomaly = deviation from the average (Normal / Warning / Anomaly)."""
import calendar
from collections import defaultdict
from statistics import mean

WARNING_RATIO = 1.5   # slight deviation
ANOMALY_RATIO = 2.5   # high deviation


def classify(amount, avg):
    ratio = amount / avg if avg else 0
    if ratio > ANOMALY_RATIO:
        return "Anomaly"
    if ratio > WARNING_RATIO:
        return "Warning"
    return "Normal"


def level(amount):
    if amount >= 500:
        return "High"
    if amount >= 150:
        return "Medium"
    return "Low"


def detect_anomalies(expenses):
    if not expenses:
        return []
    avg = mean(e["amount"] for e in expenses)
    return [{**e,
             "deviation": round(e["amount"] / avg, 2),
             "status": classify(e["amount"], avg),
             "level": level(e["amount"])} for e in expenses]


def features(expenses):
    if not expenses:
        return {}
    days = {e["date"] for e in expenses}
    monthly, category = defaultdict(float), defaultdict(float)
    for e in expenses:
        monthly[e["date"][:7]] += e["amount"]
        category[e["category"]] += e["amount"]
    return {
        "total_monthly_expense": dict(sorted(monthly.items())),
        "average_daily_expense": round(sum(e["amount"] for e in expenses) / len(days), 2),
        "category_wise_expense": dict(category),
        "spending_frequency": round(len(expenses) / len(days), 2),
    }


def predict_next_month(expenses):
    f = features(expenses)
    if not f:
        return {"predicted_next_month": 0, "method": "no data"}
    months = list(f["total_monthly_expense"].values())
    if len(months) >= 2:
        avg = mean(months)
        trend = months[-1] - avg                      # trend adjustment
        value, method = avg + 0.5 * trend, "average of past months + trend adjustment"
    else:
        last = max(f["total_monthly_expense"])
        y, m = map(int, last.split("-"))
        value = f["average_daily_expense"] * calendar.monthrange(y, m)[1]
        method = "average daily expense x days in month"
    return {"predicted_next_month": round(value, 2), "method": method}


def run(expenses):
    analysed = detect_anomalies(expenses)
    if not expenses:
        return {"features": {"average_daily_expense": 0}, "prediction": predict_next_month(expenses),
                "transactions": [], "summary": {"Normal": 0, "Warning": 0, "Anomaly": 0}}
    return {
        "features": features(expenses),
        "prediction": predict_next_month(expenses),
        "transactions": analysed,
        "summary": {s: sum(1 for a in analysed if a["status"] == s)
                    for s in ("Normal", "Warning", "Anomaly")},
    }
