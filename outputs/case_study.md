# Identity Lifecycle and Access Review Auditor: Case Study

## Problem
Enterprises accumulate access they should not have: former employees with enabled accounts, orphaned accounts with no owner, unused accounts, people who can both create a vendor and approve payments to that vendor, and non-IT staff holding admin rights. Access reviews are often manual and slow.

## Approach
I built a Python audit (standard library only, no paid tools) that joins an HR feed to an application-access export and applies five rules: orphan, leaver_enabled, sod_conflict, excess_admin, and dormant (no login in more than 90 days). Each finding includes a recommended action, so the output is a remediation list, not just a flag.

## Data
Synthetic only: 500 employees (about 10 percent terminated in the last year) and 1,567 application accounts across six apps. The generator planted 36 known issues (12 leavers with enabled accounts, 8 orphans, 10 segregation-of-duties conflicts, 6 excess admins) so the rules could be checked against an answer key.

## Results (synthetic data)
- 116 findings across 100 users, 36 of them high severity.
- The four planted-issue rules matched the answer key: all 36 planted issues were detected, with no false positives on those rules.
- The dormant rule flagged 80 accounts. It was not planted, so it is verified by construction, not by an independent check.

## What this does and does not show
- It shows the rules work as designed on data built to contain the issues.
- It does not show accuracy on a real company's data. Real reviews need context such as approved exceptions, role changes, and service accounts.

## Next steps
- Add an exceptions file for approved admin and SoD cases.
- Test on a second, noisier synthetic dataset with false-positive traps (for example, a recent transfer).
- Build a shareable demo page from the summary and findings.

## Resume bullet (use only after the demo is live)
Built a Python identity governance audit that flags orphaned, leaver, segregation-of-duties, excess-admin, and dormant access across 1,567 synthetic accounts, with a remediation action for each of 116 findings.
