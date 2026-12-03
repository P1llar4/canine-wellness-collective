# Public-source review and release limitations

## Review performed

The recovered v11.1 source archive contains 38 files. Text files were checked for likely real emails, telephone numbers, identifying names, local personal paths, common key/token formats and literal passwords. The flagged password strings are documentation placeholders. `.env.example` uses empty values for Stripe and SMTP secrets. The puppy-play infographic was visually inspected and has no metadata fields reported by Pillow. No runtime SQLite database, media directory or live credentials were included in the original archive. This is a limited review, not a guarantee that no sensitive information exists.

## Changes in this package

The original executable Python/HTML/JS application files are preserved. README, `.gitignore` and `.dockerignore` are expanded for portfolio indexing and to exclude common private runtime files. The original README is retained in `docs/upstream/README-v11.1.md`.

## Known launch blockers

- `server.py` prints the administrator password at startup, even with production mode enabled. Remove that logging before deployment; if it has been logged to a shared host, rotate the password.
- Do not expose development verification/reset links or simulated payments to the public. Configure production mode, HTTPS and an external secret manager.
- Use an empty or synthetic-data SQLite database for demonstrations. Never upload live customer/member/order data, tokens, email logs, supplier credentials or media.
- The source's built-in HTTP server and SQLite architecture are not a high-scale production deployment. Follow the original deployment guide and complete full authorization, payment, abuse/rate-limit, recovery and operational tests before launch.

Only local route reachability and one unauthenticated API rejection were checked. No live Stripe or SMTP connection was exercised.
