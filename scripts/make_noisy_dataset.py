"""Build a noisier dataset with false-positive traps, from the clean synthetic data.

Traps (each one looks like an issue but is legitimate, or is a case that must still be flagged):
  1. Service accounts with no HR record            -> orphan false positives, approved
  2. SoD conflicts with an approved exception      -> suppress
  3. SoD conflict with an EXPIRED exception        -> must still flag
  4. Excess admin with an approved exception       -> suppress
  5. Employees on approved leave (dormant)         -> dormant false positives, approved
  6. Employees on leave with no exception          -> must still flag

Outputs in data/noisy/:
  hr_feed.csv, app_access.csv, exceptions.csv, trap_manifest.csv (expected outcome per trap)
Seeded so the output is reproducible. Synthetic data only.
"""
import csv
import os
import random
from datetime import date, timedelta

AS_OF = date(2026, 12, 6)
random.seed(7)

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "data")
OUT = os.path.join(SRC, "noisy")
os.makedirs(OUT, exist_ok=True)


def read(name):
    with open(os.path.join(SRC, name), newline="") as f:
        return list(csv.DictReader(f))


hr = read("hr_feed.csv")
acc = read("app_access.csv")
key = read("answer_key.csv")

hr_by_id = {r["employee_id"]: r for r in hr}
planted = {(r["user_id"], r["rule"]) for r in key}
planted_users = {u for u, _ in planted}
exceptions = []
manifest = []  # user_id, app, rule, expected (suppress|flag), trap


def exc(user, app, rule, approved_by, reason, expires):
    exceptions.append({"user_id": user, "app": app, "rule": rule, "approved_by": approved_by,
                       "reason": reason, "expires_on": expires})


# 1. Service accounts: no HR record, but legitimate
for n in range(1, 11):
    uid = f"svc_batch_{n:02d}"
    last = AS_OF - timedelta(days=random.randint(0, 20))
    acc.append({"user_id": uid, "app": "ERP", "role": "Service", "enabled": "TRUE",
                "last_login": last.isoformat()})
    exc(uid, "ERP", "orphan", "IT Operations", "Service account for nightly batch jobs", "2027-06-30")
    manifest.append((uid, "ERP", "orphan", "suppress", "service account"))

# 2 and 3. SoD: four approved, one with an expired approval, the rest unapproved
sod_users = [u for u, r in sorted(planted) if r == "sod_conflict"]
for u in sod_users[:4]:
    exc(u, "Payments", "sod_conflict", "Controller", "Compensating control: dual approval over $10k", "2027-06-30")
    manifest.append((u, "Payments", "sod_conflict", "suppress", "approved SoD exception"))
u_expired = sod_users[4]
exc(u_expired, "Payments", "sod_conflict", "Controller", "Approval expired before review", "2026-06-30")
manifest.append((u_expired, "Payments", "sod_conflict", "flag", "expired exception"))
for u in sod_users[5:]:
    manifest.append((u, "Payments", "sod_conflict", "flag", "unapproved SoD"))

# 4. Excess admin: three approved, three unapproved
admin_users = [u for u, r in sorted(planted) if r == "excess_admin"]
for u in admin_users[:3]:
    exc(u, "AdminConsole", "excess_admin", "CIO", "Temporary admin for system migration", "2027-03-31")
    manifest.append((u, "AdminConsole", "excess_admin", "suppress", "approved admin exception"))
for u in admin_users[3:]:
    manifest.append((u, "AdminConsole", "excess_admin", "flag", "unapproved admin"))

# 5 and 6. Employees on leave: active, not planted, with accounts that have gone quiet
candidates = [r["employee_id"] for r in hr
              if r["status"] == "Active" and r["employee_id"] not in planted_users
              and r["department"] != "IT"]
on_leave = random.sample(candidates, 8)
for uid in on_leave:
    for a in acc:
        if a["user_id"] == uid and a["enabled"] == "TRUE":
            a["last_login"] = (AS_OF - timedelta(days=150)).isoformat()
for uid in on_leave[:5]:
    exc(uid, "*", "dormant", "HR and manager", "Approved extended leave, returns in 2027", "2027-06-30")
    manifest.append((uid, "*", "dormant", "suppress", "approved leave"))
for uid in on_leave[5:]:
    manifest.append((uid, "*", "dormant", "flag", "on leave with no approval"))


def write(name, rows, fields):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


write("hr_feed.csv", hr, ["employee_id", "department", "status", "termination_date"])
write("app_access.csv", acc, ["user_id", "app", "role", "enabled", "last_login"])
write("exceptions.csv", exceptions,
      ["user_id", "app", "rule", "approved_by", "reason", "expires_on"])
write("trap_manifest.csv",
      [{"user_id": u, "app": a, "rule": r, "expected": e, "trap": t} for u, a, r, e, t in manifest],
      ["user_id", "app", "rule", "expected", "trap"])

print(f"accounts={len(acc)} exceptions={len(exceptions)} traps={len(manifest)} "
      f"suppress={sum(1 for m in manifest if m[3]=='suppress')} flag={sum(1 for m in manifest if m[3]=='flag')}")
