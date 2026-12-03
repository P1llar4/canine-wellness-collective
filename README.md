# Canine Wellness Collective — v11.1

**Unified project and portfolio repository** | Local development release | Production launch not verified

This project combines a canine wellness website, e-commerce and education platform with project governance and business architecture. The original v11.1 source release is included in this upload package. A fresh isolated local smoke test passed 17/17 HTTP checks; that does not establish production readiness or verified payment and email integrations.

## Professional wins and evidence

- [Canine Wellness Collective platform](evidence/platform-development/README.md)
- [Integrated project governance](evidence/project-governance/README.md)
- [Requirements engineering and quality planning](evidence/requirements-quality/README.md)
- [Integrated project performance baseline](evidence/performance-baseline/README.md)
- [Digital business architecture](evidence/business-architecture/README.md)

- [Local smoke-test results](evidence/platform-development/smoke-test.md)
- [Repository consolidation record](docs/consolidation/README.md)
- [Public-release privacy and security notes](docs/security-review.md)
- [Outstanding original project records](docs/project-management/README.md)

> The project planning counts and approval status remain self-reported/unreconciled. The app prints the administrator password at startup: correct this before production deployment. Do not publish runtime data, real credentials or private business records.

---

## Original application documentation (v11.1)

Version 11 turns the local wellness platform into a deployable commerce/account starter with optional Stripe and SMTP connections while preserving the article CMS, wellness assessment, marketplace, commerce tooling, supplier integrations, product research, marketing studio, Academy, and memberships from earlier versions.

## What is new in Version 11

- Direct website checkout page driven by Website-channel SKUs from Commerce Command Center.
- Customer order records with inventory reservation, payment state, fulfillment state, and tracking.
- Optional Stripe Checkout for direct orders.
- Optional Stripe subscription checkout for Plus and Premium memberships.
- Verified Stripe webhook handler with replay protection.
- Email verification tokens with 24-hour expiry.
- Password-reset tokens with 60-minute expiry.
- Optional SMTP delivery for verification/reset email.
- Development-only verification/reset links when SMTP is not configured.
- Development-only simulated payments when `PAYMENTS_MODE=dev`.
- Persistent database/media paths configurable through environment variables.
- Production-mode `Secure` cookies and HSTS header.
- Health-check endpoint.
- Dockerfile, Render deployment blueprint, environment template, and deployment guide.

## Start locally

From the project directory:

```powershell
python server.py
```

For a stable administrator password:

```powershell
$env:WELLNESS_PASSWORD="use-a-long-unique-password"
python server.py
```

To test checkout without charging a card:

```powershell
$env:WELLNESS_PASSWORD="use-a-long-unique-password"
$env:PAYMENTS_MODE="dev"
python server.py
```

Development payment mode never calls a payment provider and is disabled automatically as a simulation path when `ENVIRONMENT=production`.

## Localhost links

| Area | URL |
|---|---|
| Main website | http://localhost:8000/ |
| Member account | http://localhost:8000/account |
| Direct checkout | http://localhost:8000/checkout |
| Wellness assessment | http://localhost:8000/assessment |
| Affiliate/product marketplace | http://localhost:8000/shop |
| Article CMS | http://localhost:8000/admin |
| Product Studio | http://localhost:8000/shop-admin |
| Commerce Command Center | http://localhost:8000/commerce |
| Supplier Integration Studio | http://localhost:8000/integrations |
| Product Intelligence Studio | http://localhost:8000/research |
| Marketing Automation Studio | http://localhost:8000/marketing |
| Wellness Academy | http://localhost:8000/academy |
| Academy Studio | http://localhost:8000/academy-admin |
| Membership Studio | http://localhost:8000/member-admin |
| Health check | http://localhost:8000/healthz |

All protected administrator pages use the same `WELLNESS_PASSWORD` for this version. Members have separate email/password accounts.

## Direct checkout setup

The checkout catalog is intentionally empty until you add sellable SKUs.

1. Open Commerce Command Center.
2. Create or edit a SKU.
3. Set `channel` to `Website`.
4. Set a sellable type such as Dropship, Wholesale, or Digital.
5. Enter retail price, shipping, and stock where applicable.
6. For a Dropship SKU, assign an approved supplier.
7. Open `/checkout`.

Affiliate SKUs do not enter direct checkout.

## Email verification and password recovery

New accounts start unverified. Direct orders and paid membership checkout require verified email.

Development mode:
- if SMTP is absent, verification/reset links appear in the local UI and terminal.

Production mode:
- development links are not exposed;
- configure SMTP or members will not receive verification/reset links.

See `.env.example` for SMTP variables.

## Stripe

Stripe is optional. Without Stripe, direct checkout can still be exercised in explicit local development mode.

Required for real order checkout:
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `PUBLIC_BASE_URL`

Required for subscriptions:
- `STRIPE_PLUS_PRICE_ID`
- `STRIPE_PREMIUM_PRICE_ID`

Webhook path:

```text
/api/payments/stripe/webhook
```

Version 11 handles completed checkout sessions and subscription update/deletion events. It does **not** automatically issue Stripe refunds.

## Customer order workflow

```text
Website SKU
   ↓
Member adds product to cart
   ↓
Email verification required
   ↓
Order created + physical stock reserved
   ↓
Stripe Checkout OR development simulation
   ↓
Paid order → Processing
   ↓
Membership Studio can record tracking
   ↓
Shipped → Delivered
```

If Stripe session creation fails, the newly created unpaid order is cancelled and reserved inventory is restored.

## Production environment

Use `.env.example` as the variable reference. Do not commit real secrets.

Version 11 supports:
- `ENVIRONMENT`
- `HOST`
- `PORT`
- `PUBLIC_BASE_URL`
- `WELLNESS_PASSWORD`
- `WELLNESS_DB_PATH`
- `WELLNESS_MEDIA_DIR`
- `PAYMENTS_MODE`
- Stripe variables
- SMTP variables

See `DEPLOYMENT.md` for Docker and hosting details.

## Data migration from Version 10

Back up Version 10 first. Copy the old `wellness.db` into Version 11 or point `WELLNESS_DB_PATH` at a copy. Version 11 adds its new tables and email-verification columns during startup.

Existing Version 10 members are treated as verified during migration so prior accounts are not unexpectedly locked out. Newly registered Version 11 accounts require verification.

Also migrate the old `media` directory if it contains uploaded images.

## Current limitations

- The app still uses SQLite and Python's built-in threaded HTTP server. It is appropriate as a lightweight launch/development architecture, not a high-scale commerce backend.
- Taxes are not calculated automatically.
- Shipping-rate shopping is not connected to carriers.
- Stripe refunds are not automated.
- No Amazon SP-API or eBay live order synchronization is enabled without credentials/integration work.
- SMTP delivery depends on the mail server you configure.
- Password reset and email verification are token-based but do not include advanced abuse/rate-limit infrastructure yet.
- Full legal/privacy/terms/cookie documentation for a public commerce launch is not included.

## Files added in Version 11

- `checkout.py` — customer orders, inventory reservation, subscriptions.
- `payments.py` — optional Stripe Checkout/webhook integration.
- `security.py` — verification/reset tokens and SMTP delivery.
- `checkout.html` — direct-sale cart and membership checkout.
- `reset.html` — password-reset screen.
- `Dockerfile`
- `render.yaml`
- `.env.example`
- `.gitignore`
- `.dockerignore`
- `DEPLOYMENT.md`
- `VERSION`

## Version 11.1 — Launch Command Center

Open `http://localhost:8000/launch` and sign in with the same administrator password used by the other Studios.

The Launch Command Center combines automatic readiness checks with manual launch gates. Automatic checks inspect the current runtime and database for production mode, HTTPS public URL, persistent storage settings, Stripe, SMTP, approved suppliers, launch SKUs, published articles/courses, lead magnets, and analytics configuration. Manual gates cover branding, domain choice, test purchases, refund workflow, margin validation, fulfillment testing, affiliate approvals, legal policies, customer support, search-engine setup, SEO review, backups, and other items that should never be marked complete automatically.

The readiness score is weighted. Critical requirements are surfaced separately, and the dashboard classifies the current state as Foundation incomplete, Internal testing, Soft-launch candidate, or Public launch ready.

Optional readiness environment variable:

```text
ANALYTICS_ID=
```

The Command Center also stores a target launch date, brand name, production domain, support email, launch owner, evidence URLs, and task notes in SQLite.
