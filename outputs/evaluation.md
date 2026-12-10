# Evaluation against planted issues

The answer key was generated with the data. These numbers show the rules find the
planted issues. They do not prove accuracy on real company data.

| Rule | Planted | Detected | True positives | Precision | Recall |
|---|---|---|---|---|---|
| orphan | 8 | 8 | 8 | 1.00 | 1.00 |
| leaver_enabled | 12 | 12 | 12 | 1.00 | 1.00 |
| sod_conflict | 10 | 10 | 10 | 1.00 | 1.00 |
| excess_admin | 6 | 6 | 6 | 1.00 | 1.00 |

Dormant rule: 80 findings. Not planted, so not scored against the key. The rule uses the 90-day threshold directly, so it is verified by construction, not by an independent check.

Non-dormant findings not in the answer key: 0
