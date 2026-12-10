"""Generate a synthetic HR feed and application-access export with planted issues.

Outputs (in ../data):
  hr_feed.csv        employees: id, department, status, termination_date
  app_access.csv     accounts: user_id, app, role, enabled, last_login
  answer_key.csv     planted issues the audit should find (used only for evaluation)

Everything is synthetic. Seeded so results are reproducible.
"""
import csv
import os
import random
from datetime import date, timedelta

random.seed(42)

AS_OF = date(2026, 12, 6)
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
os.makedirs(DATA, exist_ok=True)

DEPTS = {
    "Finance": 0.15, "IT": 0.15, "HR": 0.08, "Sales": 0.22,
    "Operations": 0.25, "Legal": 0.05, "Marketing": 0.10,
}
APPS = ["ERP", "Payments", "CRM", "Email", "VPN", "AdminConsole"]
N_EMPLOYEES = 500
N_LEAVERS_STILL_ENABLED = 12
N_ORPHANS = 8
N_SOD_USERS = 10
N_EXCESS_ADMIN = 6

employees = []
for i in range(1, N_EMPLOYEES + 1):
    dept = random.choices(list(DEPTS), weights=list(DEPTS.values()))[0]
    terminated = random.random() < 0.10
    term_date = AS_OF - timedelta(days=random.randint(1, 365)) if terminated else None
    employees.append({
        "employee_id": f"E{i:04d}",
        "department": dept,
        "status": "Terminated" if terminated else "Active",
        "termination_date": term_date.isoformat() if term_date else "",
    })

active = [e for e in employees if e["status"] == "Active"]
terminated = [e for e in employees if e["status"] == "Terminated"]

accounts = []
answer_key = []

def add_account(user_id, app, role, enabled, last_login):
    accounts.append({
        "user_id": user_id,
        "app": app,
        "role": role,
        "enabled": "TRUE" if enabled else "FALSE",
        "last_login": last_login.isoformat(),
    })

def random_login(max_days_ago=200):
    return AS_OF - timedelta(days=random.randint(0, max_days_ago))

# Normal accounts for active employees
for e in active:
    uid = e["employee_id"]
    n_apps = random.randint(2, 4)
    for app in random.sample(APPS[:5], n_apps):  # AdminConsole handled separately
        role = random.choice({
            "ERP": ["Viewer", "Editor"],
            "Payments": ["Viewer"],
            "CRM": ["User", "Manager"],
            "Email": ["User"],
            "VPN": ["User"],
        }[app])
        # ~8% of normal accounts are naturally dormant
        last = random_login(400) if random.random() < 0.08 else random_login(60)
        add_account(uid, app, role, True, last)
    if e["department"] == "IT" and random.random() < 0.5:
        add_account(uid, "AdminConsole", "Admin", True, random_login(30))

# Terminated employees: accounts normally disabled, last login before termination
for e in terminated:
    uid = e["employee_id"]
    term = date.fromisoformat(e["termination_date"])
    for app in random.sample(APPS[:5], random.randint(1, 3)):
        role = "Viewer" if app == "ERP" else "User"
        add_account(uid, app, role, False, term - timedelta(days=random.randint(1, 30)))

# Planted issue 1: leavers whose accounts were never disabled
leavers_planted = random.sample(terminated, N_LEAVERS_STILL_ENABLED)
for e in leavers_planted:
    uid = e["employee_id"]
    term = date.fromisoformat(e["termination_date"])
    app = random.choice(["Email", "VPN", "CRM"])
    # Logins after termination make this a stronger signal
    last = min(AS_OF, term + timedelta(days=random.randint(1, 20)))
    add_account(uid, app, "User", True, last)
    answer_key.append((uid, app, "leaver_enabled"))

# Planted issue 2: orphaned accounts with no HR record
for n in range(1, N_ORPHANS + 1):
    uid = f"contractor_{n:02d}"
    app = random.choice(APPS[:5])
    add_account(uid, app, "User", True, random_login(120))
    answer_key.append((uid, app, "orphan"))

# Planted issue 3: segregation-of-duties conflicts (vendor create + payment approve)
sod_candidates = [e for e in active if e["department"] in ("Finance", "Operations")]
for e in random.sample(sod_candidates, N_SOD_USERS):
    uid = e["employee_id"]
    add_account(uid, "Payments", "Vendor_Create", True, random_login(30))
    add_account(uid, "Payments", "Payment_Approve", True, random_login(30))
    answer_key.append((uid, "Payments", "sod_conflict"))

# Planted issue 4: admin rights held outside IT
non_it = [e for e in active if e["department"] != "IT"]
for e in random.sample(non_it, N_EXCESS_ADMIN):
    uid = e["employee_id"]
    add_account(uid, "AdminConsole", "Admin", True, random_login(30))
    answer_key.append((uid, "AdminConsole", "excess_admin"))

def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

write_csv(os.path.join(DATA, "hr_feed.csv"), employees,
          ["employee_id", "department", "status", "termination_date"])
write_csv(os.path.join(DATA, "app_access.csv"), accounts,
          ["user_id", "app", "role", "enabled", "last_login"])
with open(os.path.join(DATA, "answer_key.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["user_id", "app", "rule"])
    w.writerows(answer_key)

print(f"employees={len(employees)} active={len(active)} terminated={len(terminated)}")
print(f"accounts={len(accounts)} planted_issues={len(answer_key)}")
