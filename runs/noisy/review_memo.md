# Access review memo

As of 2026-12-06.

- Accounts reviewed: 1577
- Findings: 120 (29 high severity)
- Users with at least one finding: 97

## Findings by rule

| Rule | Count | Severity |
|---|---|---|
| orphan | 8 | high |
| leaver_enabled | 12 | high |
| sod_conflict | 6 | high |
| excess_admin | 3 | high |
| dormant | 91 | medium |

## Priority actions (high severity first)

- **E0456 / AdminConsole / excess_admin**: Admin role in Operations. Confirm the business need for admin rights outside IT; downgrade if unjustified.
- **E0005 / VPN / leaver_enabled**: Terminated 120 days ago; still enabled; last login 2026-08-20. Disable the account now; review logins after the termination date.
- **E0167 / Email / leaver_enabled**: Terminated 143 days ago; still enabled; last login 2026-08-05. Disable the account now; review logins after the termination date.
- **E0252 / CRM / leaver_enabled**: Terminated 127 days ago; still enabled; last login 2026-08-12. Disable the account now; review logins after the termination date.
- **E0280 / CRM / leaver_enabled**: Terminated 231 days ago; still enabled; last login 2026-05-02. Disable the account now; review logins after the termination date.
- **E0287 / VPN / leaver_enabled**: Terminated 98 days ago; still enabled; last login 2026-09-06. Disable the account now; review logins after the termination date.
- **E0348 / Email / leaver_enabled**: Terminated 345 days ago; still enabled; last login 2026-01-02. Disable the account now; review logins after the termination date.
- **E0416 / CRM / leaver_enabled**: Terminated 167 days ago; still enabled; last login 2026-06-29. Disable the account now; review logins after the termination date.
- **E0425 / VPN / leaver_enabled**: Terminated 239 days ago; still enabled; last login 2026-04-30. Disable the account now; review logins after the termination date.
- **E0456 / Payments / sod_conflict**: Holds both Vendor_Create and Payment_Approve. Remove one conflicting role or add a documented compensating control.
- **E0349 / AdminConsole / excess_admin**: Admin role in Operations. Confirm the business need for admin rights outside IT; downgrade if unjustified.
- **E0396 / AdminConsole / excess_admin**: Admin role in Sales. Confirm the business need for admin rights outside IT; downgrade if unjustified.
- **E0006 / VPN / leaver_enabled**: Terminated 102 days ago; still enabled; last login 2026-09-08. Disable the account now; review logins after the termination date.
- **E0253 / Email / leaver_enabled**: Terminated 79 days ago; still enabled; last login 2026-10-04. Disable the account now; review logins after the termination date.
- **E0307 / VPN / leaver_enabled**: Terminated 28 days ago; still enabled; last login 2026-11-24. Disable the account now; review logins after the termination date.
- **E0359 / VPN / leaver_enabled**: Terminated 46 days ago; still enabled; last login 2026-10-24. Disable the account now; review logins after the termination date.
- **contractor_01 / CRM / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_02 / ERP / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_03 / VPN / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_04 / Payments / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_05 / ERP / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_06 / VPN / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_07 / VPN / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **contractor_08 / CRM / orphan**: No matching HR record. Confirm owner; disable the account if there is no active business need.
- **E0288 / Payments / sod_conflict**: Holds both Vendor_Create and Payment_Approve. Remove one conflicting role or add a documented compensating control.

## Open questions for access owners

- Are any flagged admin or SoD roles covered by an approved exception? Record it before closing the finding.
- Did any leaver log in after their termination date? If so, escalate to security.
- Are dormant accounts service accounts that need an owner, not disablement?

## Suppressed by approved exceptions

33 findings were suppressed by approved, unexpired exceptions. They are listed in suppressed.csv as audit evidence.
