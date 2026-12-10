"""Identity lifecycle and access review audit.

Reads the synthetic HR feed and app-access export, applies five rules, writes:
  outputs/findings.csv     one row per finding with a recommended action
  outputs/summary.md       counts by rule and top-risk accounts
  outputs/evaluation.md    rule results checked against the planted answer key
"""
import csv
import os
from collections import Counter, defaultdict
from datetime import date

AS_OF = date(2026, 12, 6)
DORMANT_DAYS = 90
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "outputs")
os.makedirs(OUT, exist_ok=True)

ACTIONS = {
    "orphan": "Confirm owner; disable account if no active business need.",
    "leaver_enabled": "Disable account now; review logins after termination date.",
    "sod_conflict": "Remove one of the two conflicting roles or add a documented compensating control.",
    "excess_admin": "Confirm business need for admin rights outside IT; downgrade if not justified.",
    "dormant": "Disable or request owner justification; flag for next access review.",
}
SEVERITY = {
    "orphan": "high", "leaver_enabled": "high", "sod_conflict": "high",
    "excess_admin": "high", "dormant": "medium",
}


def read_csv(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def days_since(iso):
    return (AS_OF - date.fromisoformat(iso)).days


hr = {row["employee_id"]: row for row in read_csv("hr_feed.csv")}
accounts = read_csv("app_access.csv")

# Group Payments roles per user for segregation-of-duties checks
roles_by_user = defaultdict(set)
for a in accounts:
    if a["app"] == "Payments":
        roles_by_user[a["user_id"]].add(a["role"])

findings = []

def add(user_id, app, rule, detail):
    findings.append({
        "user_id": user_id,
        "app": app,
        "rule": rule,
        "severity": SEVERITY[rule],
        "detail": detail,
        "recommended_action": ACTIONS[rule],
    })

for a in accounts:
    uid, app = a["user_id"], a["app"]
    enabled = a["enabled"] == "TRUE"
    hr_row = hr.get(uid)

    # Rule 1: orphaned account, no HR record
    if hr_row is None:
        add(uid, app, "orphan", "No matching HR record")
        continue

    # Rule 2: leaver with an enabled account
    if hr_row["status"] == "Terminated" and enabled:
        days = days_since(hr_row["termination_date"])
        add(uid, app, "leaver_enabled",
            f"Terminated {days} days ago; account still enabled; last login {a['last_login']}")

    # Rule 3: dormant, enabled account with no recent login
    if enabled and days_since(a["last_login"]) > DORMANT_DAYS:
        add(uid, app, "dormant",
            f"Last login {days_since(a['last_login'])} days ago")

    # Rule 4: excess admin outside IT
    if app == "AdminConsole" and a["role"] == "Admin" and enabled and hr_row["department"] != "IT":
        add(uid, app, "excess_admin", f"Admin role in {hr_row['department']}")

# Rule 5: segregation of duties, once per user rather than once per account row
for uid, roles in roles_by_user.items():
    if {"Vendor_Create", "Payment_Approve"} <= roles:
        add(uid, "Payments", "sod_conflict",
            "Holds both Vendor_Create and Payment_Approve")

# Deduplicate identical findings that can come from duplicate account rows
seen = set()
unique = []
for f in findings:
    key = (f["user_id"], f["app"], f["rule"])
    if key not in seen:
        seen.add(key)
        unique.append(f)
findings = unique

def severity_rank(f):
    return (0 if f["severity"] == "high" else 1, f["rule"], f["user_id"])

findings.sort(key=severity_rank)

with open(os.path.join(OUT, "findings.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(findings[0].keys()))
    w.writeheader()
    w.writerows(findings)

# Summary
counts = Counter(f["rule"] for f in findings)
per_user = Counter(f["user_id"] for f in findings)
flagged_users = len(per_user)
total_accounts = len(accounts)
high = sum(1 for f in findings if f["severity"] == "high")

with open(os.path.join(OUT, "summary.md"), "w") as f:
    f.write("# Access review summary\n\n")
    f.write(f"As of {AS_OF.isoformat()} (synthetic data).\n\n")
    f.write(f"- Accounts reviewed: {total_accounts}\n")
    f.write(f"- Findings: {len(findings)} ({high} high severity)\n")
    f.write(f"- Users with at least one finding: {flagged_users}\n\n")
    f.write("## Findings by rule\n\n| Rule | Count | Severity |\n|---|---|---|\n")
    for rule in SEVERITY:
        f.write(f"| {rule} | {counts.get(rule, 0)} | {SEVERITY[rule]} |\n")
    f.write("\n## Top-risk users (most findings)\n\n| User | Findings | Rules |\n|---|---|---|\n")
    for uid, n in per_user.most_common(10):
        rules = ", ".join(sorted({f["rule"] for f in findings if f["user_id"] == uid}))
        f.write(f"| {uid} | {n} | {rules} |\n")

# Evaluation against the planted answer key (outside the audit itself)
key = read_csv("answer_key.csv") if os.path.exists(os.path.join(DATA, "answer_key.csv")) else []
planted = {(k["user_id"], k["app"], k["rule"]) for k in key}
detected = {(f["user_id"], f["app"], f["rule"]) for f in findings}

with open(os.path.join(OUT, "evaluation.md"), "w") as f:
    f.write("# Evaluation against planted issues\n\n")
    f.write("The answer key was generated with the data. These numbers show the rules find the\n")
    f.write("planted issues. They do not prove accuracy on real company data.\n\n")
    f.write("| Rule | Planted | Detected | True positives | Precision | Recall |\n")
    f.write("|---|---|---|---|---|---|\n")
    for rule in SEVERITY:
        if rule == "dormant":
            continue  # no planted dormant accounts; checked separately below
        p = {x for x in planted if x[2] == rule}
        d = {x for x in detected if x[2] == rule}
        tp = len(p & d)
        precision = tp / len(d) if d else float("nan")
        recall = tp / len(p) if p else float("nan")
        f.write(f"| {rule} | {len(p)} | {len(d)} | {tp} | {precision:.2f} | {recall:.2f} |\n")
    dormant_found = sum(1 for x in detected if x[2] == "dormant")
    f.write(f"\nDormant rule: {dormant_found} findings. Not planted, so not scored against the key. "
            "The rule uses the 90-day threshold directly, so it is verified by construction, not by an independent check.\n")
    extra = {x for x in detected - planted if x[2] != "dormant"}
    f.write(f"\nNon-dormant findings not in the answer key: {len(extra)}\n")
    for x in sorted(extra)[:20]:
        f.write(f"- {x[0]} / {x[1]} / {x[2]}\n")

print(f"accounts={total_accounts} findings={len(findings)} high={high} users_flagged={flagged_users}")
print(dict(counts))
