"""Access review agent: a repeatable pipeline for any pair of exports.

Pipeline steps:
  1. load      read the HR feed and application-access export
  2. validate  check required columns and date formats; stop with a clear error if broken
  3. evaluate  apply the five access rules (same logic as scripts/audit.py)
  4. prioritize rank findings by severity, then by how many rules hit one user
  5. report    write findings.csv and review_memo.md for the access owner

Usage:
  python3 agent/access_review_agent.py --hr data/hr_feed.csv \
      --access data/app_access.csv --out runs/example --as-of 2026-12-06

Standard library only. Uses no network and sends no data anywhere.
"""
import argparse
import csv
import os
import sys
from collections import Counter, defaultdict
from datetime import date

DORMANT_DAYS = 90
HR_COLUMNS = ["employee_id", "department", "status", "termination_date"]
ACCESS_COLUMNS = ["user_id", "app", "role", "enabled", "last_login"]
SEVERITY = {
    "orphan": "high", "leaver_enabled": "high", "sod_conflict": "high",
    "excess_admin": "high", "dormant": "medium",
}
ACTIONS = {
    "orphan": "Confirm owner; disable the account if there is no active business need.",
    "leaver_enabled": "Disable the account now; review logins after the termination date.",
    "sod_conflict": "Remove one conflicting role or add a documented compensating control.",
    "excess_admin": "Confirm the business need for admin rights outside IT; downgrade if unjustified.",
    "dormant": "Disable, or get owner justification; flag for the next access review.",
}


def log(step, message):
    print(f"[{step}] {message}")


def parse_date(value, field, row_no, errors):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        errors.append(f"row {row_no}: {field} must be YYYY-MM-DD, got {value!r}")
        return None


def load_csv(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or [], list(reader)


def validate(hr_path, access_path):
    """Return (hr_rows, access_rows) or exit with a readable error list."""
    errors = []
    hr_cols, hr_rows = load_csv(hr_path)
    acc_cols, acc_rows = load_csv(access_path)
    for name, cols, required in (("HR feed", hr_cols, HR_COLUMNS), ("access export", acc_cols, ACCESS_COLUMNS)):
        missing = [c for c in required if c not in cols]
        if missing:
            errors.append(f"{name} is missing columns: {', '.join(missing)}")
    if errors:
        return None, None, errors
    for i, row in enumerate(hr_rows, start=2):
        if row["status"] == "Terminated" and not row["termination_date"]:
            errors.append(f"HR row {i}: terminated employee has no termination_date")
        elif row["termination_date"]:
            parse_date(row["termination_date"], "termination_date", i, errors)
    for i, row in enumerate(acc_rows, start=2):
        if row["enabled"] not in ("TRUE", "FALSE"):
            errors.append(f"access row {i}: enabled must be TRUE or FALSE, got {row['enabled']!r}")
        parse_date(row["last_login"], "last_login", i, errors)
    return hr_rows, acc_rows, errors


def evaluate(hr_rows, acc_rows, as_of):
    hr = {r["employee_id"]: r for r in hr_rows}
    findings = []
    seen = set()

    def add(user, app, rule, detail):
        key = (user, app, rule)
        if key in seen:
            return
        seen.add(key)
        findings.append({
            "user_id": user, "app": app, "rule": rule,
            "severity": SEVERITY[rule], "detail": detail,
            "recommended_action": ACTIONS[rule],
        })

    payments_roles = defaultdict(set)
    for a in acc_rows:
        if a["app"] == "Payments":
            payments_roles[a["user_id"]].add(a["role"])

    for a in acc_rows:
        user, app = a["user_id"], a["app"]
        enabled = a["enabled"] == "TRUE"
        last = date.fromisoformat(a["last_login"])
        days_idle = (as_of - last).days
        hr_row = hr.get(user)
        if hr_row is None:
            add(user, app, "orphan", "No matching HR record")
            continue
        if hr_row["status"] == "Terminated" and enabled:
            term = date.fromisoformat(hr_row["termination_date"])
            add(user, app, "leaver_enabled",
                f"Terminated {(as_of - term).days} days ago; still enabled; last login {a['last_login']}")
        if enabled and days_idle > DORMANT_DAYS:
            add(user, app, "dormant", f"Last login {days_idle} days ago")
        if app == "AdminConsole" and a["role"] == "Admin" and enabled and hr_row["department"] != "IT":
            add(user, app, "excess_admin", f"Admin role in {hr_row['department']}")

    for user, roles in payments_roles.items():
        if {"Vendor_Create", "Payment_Approve"} <= roles:
            add(user, "Payments", "sod_conflict", "Holds both Vendor_Create and Payment_Approve")
    return findings


EXCEPTION_COLUMNS = ["user_id", "app", "rule", "approved_by", "reason", "expires_on"]


def load_exceptions(path):
    """Read approved exceptions. app may be '*' to cover every app for that user and rule."""
    cols, rows = load_csv(path)
    missing = [c for c in EXCEPTION_COLUMNS if c not in cols]
    if missing:
        raise ValueError(f"exceptions file is missing columns: {', '.join(missing)}")
    for i, row in enumerate(rows, start=2):
        try:
            date.fromisoformat(row["expires_on"])
        except ValueError:
            raise ValueError(f"exceptions row {i}: expires_on must be YYYY-MM-DD, got {row['expires_on']!r}")
        if not row["approved_by"].strip():
            raise ValueError(f"exceptions row {i}: approved_by is required")
    return rows


def apply_exceptions(findings, exceptions, as_of):
    """Split findings into (kept, suppressed). Only approved, unexpired exceptions suppress."""
    kept, suppressed = [], []
    for f in findings:
        match = next((e for e in exceptions
                      if e["user_id"] == f["user_id"] and e["rule"] == f["rule"]
                      and e["app"] in ("*", f["app"])
                      and as_of <= date.fromisoformat(e["expires_on"])), None)
        if match:
            suppressed.append({**f, "approved_by": match["approved_by"],
                               "reason": match["reason"], "expires_on": match["expires_on"]})
        else:
            kept.append(f)
    return kept, suppressed


def prioritize(findings):
    per_user = Counter(f["user_id"] for f in findings)
    for f in findings:
        f["user_findings"] = per_user[f["user_id"]]
    return sorted(findings, key=lambda f: (
        0 if f["severity"] == "high" else 1, -f["user_findings"], f["rule"], f["user_id"]))


def report(findings, accounts, out_dir, as_of):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "findings.csv"), "w", newline="") as f:
        fields = ["user_id", "app", "rule", "severity", "detail", "recommended_action"]
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(findings)

    counts = Counter(f["rule"] for f in findings)
    users = {f["user_id"] for f in findings}
    high = sum(1 for f in findings if f["severity"] == "high")
    with open(os.path.join(out_dir, "review_memo.md"), "w") as f:
        f.write(f"# Access review memo\n\nAs of {as_of.isoformat()}.\n\n")
        f.write(f"- Accounts reviewed: {accounts}\n")
        f.write(f"- Findings: {len(findings)} ({high} high severity)\n")
        f.write(f"- Users with at least one finding: {len(users)}\n\n")
        f.write("## Findings by rule\n\n| Rule | Count | Severity |\n|---|---|---|\n")
        for rule in SEVERITY:
            f.write(f"| {rule} | {counts.get(rule, 0)} | {SEVERITY[rule]} |\n")
        f.write("\n## Priority actions (high severity first)\n\n")
        top = [x for x in findings if x["severity"] == "high"][:25]
        if not top:
            f.write("No high-severity findings.\n")
        for x in top:
            f.write(f"- **{x['user_id']} / {x['app']} / {x['rule']}**: {x['detail']}. {x['recommended_action']}\n")
        f.write("\n## Open questions for access owners\n\n")
        f.write("- Are any flagged admin or SoD roles covered by an approved exception? Record it before closing the finding.\n")
        f.write("- Did any leaver log in after their termination date? If so, escalate to security.\n")
        f.write("- Are dormant accounts service accounts that need an owner, not disablement?\n")
    return counts, len(users), high


def main(argv=None):
    p = argparse.ArgumentParser(description="Access review agent")
    p.add_argument("--hr", required=True, help="HR feed CSV")
    p.add_argument("--access", required=True, help="application-access CSV")
    p.add_argument("--out", required=True, help="output folder")
    p.add_argument("--as-of", default="2026-12-06", help="review date, YYYY-MM-DD")
    p.add_argument("--exceptions", help="optional approved-exceptions CSV")
    args = p.parse_args(argv)

    try:
        as_of = date.fromisoformat(args.as_of)
    except ValueError:
        print(f"--as-of must be YYYY-MM-DD, got {args.as_of!r}", file=sys.stderr)
        return 2

    log("load", f"HR feed: {args.hr}; access export: {args.access}")
    hr_rows, acc_rows, errors = validate(args.hr, args.access)
    log("validate", "failed" if errors else f"ok ({len(hr_rows)} employees, {len(acc_rows)} accounts)")
    if errors:
        for e in errors[:20]:
            print(f"  - {e}", file=sys.stderr)
        print("Stopped: fix the input files and run again.", file=sys.stderr)
        return 1

    findings = evaluate(hr_rows, acc_rows, as_of)
    log("evaluate", f"{len(findings)} findings across five rules")
    suppressed = []
    if args.exceptions:
        try:
            exceptions = load_exceptions(args.exceptions)
        except ValueError as e:
            print(f"Stopped: {e}", file=sys.stderr)
            return 1
        findings, suppressed = apply_exceptions(findings, exceptions, as_of)
        log("exceptions", f"{len(exceptions)} listed; suppressed {len(suppressed)} findings with a valid approval")
        if suppressed:
            os.makedirs(args.out, exist_ok=True)
            with open(os.path.join(args.out, "suppressed.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(suppressed[0].keys()), extrasaction="ignore")
                w.writeheader()
                w.writerows(suppressed)
    findings = prioritize(findings)
    log("prioritize", "sorted high severity first, then by findings per user")
    counts, users, high = report(findings, len(acc_rows), args.out, as_of)
    if suppressed:
        with open(os.path.join(args.out, "review_memo.md"), "a") as f:
            f.write("\n## Suppressed by approved exceptions\n\n")
            f.write(f"{len(suppressed)} findings were suppressed by approved, unexpired exceptions. "
                    "They are listed in suppressed.csv as audit evidence.\n")
    log("report", f"wrote {args.out}/findings.csv and review_memo.md ({high} high severity, {users} users)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
