"""GenAI insight layer (Module 2). Turns analytics + ML output into plain-language
insights. Rule-based, matching the report's "GenAI Logic" (Amazon Bedrock was optional)."""
from collections import defaultdict


def _top(d):
    return max(d.items(), key=lambda kv: kv[1]) if d else (None, 0)


def generate(expenses, ml):
    if not expenses:
        return ["Add your first expense to see insights."]
    total = sum(e["amount"] for e in expenses)
    cat, city, pay = defaultdict(float), defaultdict(float), defaultdict(int)
    for e in expenses:
        cat[e["category"]] += e["amount"]
        city[e["city"] or "Unknown"] += e["amount"]
        pay[e["payment_method"]] += 1

    top_cat, top_cat_amt = _top(cat)
    top_city, top_city_amt = _top(city)
    top_pay, top_pay_n = _top(pay)
    tips = {
        "food": "Try planning meals and limiting eating out a few days a week.",
        "shopping": "Set a monthly shopping limit and wait a day before non-essential buys.",
        "travel": "Use passes or shared rides for routine trips.",
        "bills": "Review recurring plans and switch to cheaper packs where possible.",
        "health": "Keep a small health reserve so these costs don't disturb your budget.",
    }
    out = [
        f"{top_cat.title()} expenses are highest: ₹{top_cat_amt:,.0f} "
        f"({top_cat_amt / total:.0%} of total spending).",
        f"Most money was spent in {top_city} (₹{top_city_amt:,.0f}).",
        f"{top_pay} is your most used payment method ({top_pay_n} of {len(expenses)} transactions).",
    ]
    for a in ml["transactions"]:
        if a["status"] == "Anomaly":
            out.append(f"Unusual expense: ₹{a['amount']:,.0f} on {a['category']} "
                       f"({a['note'] or 'no note'}) on {a['date']} is {a['deviation']}x your average.")
    out.append(f"Predicted spending for next month: ₹{ml['prediction']['predicted_next_month']:,.0f}.")
    out.append(tips.get(top_cat, "Track this category closely to find savings."))
    return out
