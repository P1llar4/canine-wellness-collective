# Local smoke test — v11.1

Fresh isolated SQLite database; loopback only; payment mode disabled; no SMTP or Stripe credentials.

Health response: `{"ok": true, "version": "11.1", "environment": "development"}`

| Route | Expected | Observed | Result |
|---|---:|---:|---|
| `/` | 200 | 200 | PASS |
| `/assessment` | 200 | 200 | PASS |
| `/shop` | 200 | 200 | PASS |
| `/academy` | 200 | 200 | PASS |
| `/account` | 200 | 200 | PASS |
| `/checkout` | 200 | 200 | PASS |
| `/admin` | 200 | 200 | PASS |
| `/shop-admin` | 200 | 200 | PASS |
| `/commerce` | 200 | 200 | PASS |
| `/integrations` | 200 | 200 | PASS |
| `/research` | 200 | 200 | PASS |
| `/marketing` | 200 | 200 | PASS |
| `/academy-admin` | 200 | 200 | PASS |
| `/member-admin` | 200 | 200 | PASS |
| `/launch` | 200 | 200 | PASS |
| `/healthz` | 200 | 200 | PASS |
| `/api/launch` | 401 | 401 | PASS |

Passed: 17/17. HTTP reachability and one unauthenticated access check only; not end-to-end commerce, authorization, security or production validation.
