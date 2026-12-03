# Version 11 deployment guide

Version 11 can run locally or inside a Docker host. It remains a lightweight SQLite application intended for a small initial audience; high-volume production use should eventually move to a managed database and a framework/server designed for larger concurrent traffic.

## Local production-like run

Set a permanent administrator password and bind to your local machine:

```powershell
$env:WELLNESS_PASSWORD="use-a-long-unique-password"
$env:PAYMENTS_MODE="dev"
python server.py
```

`PAYMENTS_MODE=dev` is only for local testing. It is automatically rejected as a simulation path when `ENVIRONMENT=production`.

## Docker

```bash
docker build -t canine-wellness-v11 .
docker run --rm -p 8000:8000 \
  -e WELLNESS_PASSWORD='replace-me' \
  -e PUBLIC_BASE_URL='http://localhost:8000' \
  -v cwc-data:/var/data \
  -e WELLNESS_DB_PATH='/var/data/wellness.db' \
  -e WELLNESS_MEDIA_DIR='/var/data/media' \
  canine-wellness-v11
```

## Stripe

Set these environment variables only in the hosting provider's secret manager:

- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_PLUS_PRICE_ID`
- `STRIPE_PREMIUM_PRICE_ID`
- `PUBLIC_BASE_URL`

Configure the Stripe webhook destination as:

`https://YOUR-DOMAIN/api/payments/stripe/webhook`

The implementation supports checkout-session completion for direct website orders and Plus/Premium subscription activation. Refund issuance is **not** automated in Version 11; fulfillment status changes do not call Stripe's refund API.

## Email verification and password reset

Configure SMTP:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USER`
- `SMTP_PASSWORD`
- `SMTP_FROM`
- `SMTP_USE_TLS=1`

Without SMTP, development mode prints verification/reset URLs in the terminal and returns them to the local UI. Production mode never exposes development links.

## Persistent data

Persist both:

- the path configured by `WELLNESS_DB_PATH`
- the directory configured by `WELLNESS_MEDIA_DIR`

Back them up together. A database backup without uploaded media is incomplete.

## Security requirements before public launch

Use HTTPS, a long unique administrator password, secret-manager environment variables, a persistent disk, a real SMTP account, and Stripe webhook verification. Do not enable `PAYMENTS_MODE=dev` on a public host.
