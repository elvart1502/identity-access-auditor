# Project 4: Identity Lifecycle and Access Review Auditor

**One-sentence pitch:** I built a Python audit that flags orphaned, leaver, dormant, segregation-of-duties, and excess-admin access across a synthetic enterprise, with a remediation plan for each finding.

**Budget:** $0. Python standard library only, synthetic data, no company or real personal data.

**Why this project:** Matches the Palo Alto Networks identity consultant role (identity governance, lifecycle, access reviews, Python scripting) and the Deloitte CIAM role (identity lifecycle, documentation, test plans).

## Problem
Companies accumulate access they should not have. Former employees keep accounts enabled, unused accounts stay active, and people hold conflicting permissions, such as creating a vendor and approving payments to that vendor.

## Scope
- Synthetic HR feed of 500 employees (about 10 percent terminated in the last year).
- Synthetic application-access export across six apps (ERP, Payments, CRM, Email, VPN, AdminConsole).
- Planted issues with known answers, so the audit can be checked.

## Rules
| Rule | Logic | Severity |
|---|---|---|
| orphan | Account has no matching HR record | high |
| leaver_enabled | HR says terminated, account still enabled | high |
| sod_conflict | Same user holds Vendor_Create and Payment_Approve | high |
| excess_admin | AdminConsole Admin role held outside IT | high |
| dormant | Enabled account with no login in more than 90 days | medium |

## Deliverables
1. `scripts/generate_data.py`: builds the synthetic data and a hidden answer key.
2. `scripts/audit.py`: runs the rules and writes findings.
3. `outputs/findings.csv`: one row per finding, with a recommended action.
4. `outputs/summary.md`: counts by rule and the top-risk accounts.
5. `outputs/evaluation.md`: rule results checked against the planted answer key.
6. A case-study write-up, one resume bullet, and a shareable demo.
7. A five-question interview quiz, then the interview study guide.

## Honest limits
- Results are on synthetic data. The evaluation shows the rules find the planted issues. It does not prove accuracy on a real company's data.
- Rules are simple and deterministic. Real reviews need context, such as approved exceptions and job changes.
- Dormant detection is checked by construction, since the planted data uses the same 90-day threshold.
