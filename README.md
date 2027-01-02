<p align="center">
  <img src="docs/assets/readme/ltf-logo.png" alt="Luxembourg Taekwondo Federation" width="280">
</p>

<h1 align="center">LTF Dojang Hub</h1>

<p align="center">
  The Luxembourg Taekwondo Federation desk for clubs: members, licenses, billing, and more.
</p>

<p align="center">
  <a href="https://app.ltkdf.org">Live app</a>
  &nbsp;·&nbsp;
  <a href="docs/user-manual/README.md">User manuals</a>
  &nbsp;·&nbsp;
  <a href="CHANGELOG.md">Changelog</a>
  &nbsp;·&nbsp;
  <a href="docs/demo-environment.md">Demo environment</a>
</p>

<p align="center">
  <a href="https://github.com/Faustino-CIMA/ltf-dojang-hub/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faustino-CIMA/ltf-dojang-hub/ci.yml?branch=develop&label=CI" alt="CI status"></a>
  <img src="https://img.shields.io/badge/version-0.13.1-C8102E" alt="Version 0.13.1">
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white" alt="Python 3.13">
  <img src="https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white" alt="Django 6.1">
  <img src="https://img.shields.io/badge/Next.js-16.4-333333?logo=nextdotjs&logoColor=white" alt="Next.js 16.4">
  <img src="https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL 18">
  <img src="https://img.shields.io/badge/Redis-8-DC382D?logo=redis&logoColor=white" alt="Redis 8">
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" alt="Docker Compose">
</p>

<p align="center">
  <img src="docs/assets/readme/members.webp" alt="Members list in the demo environment. The clubs and people are fictional." width="860">
</p>

<p align="center"><sub>Demo environment. Fictional clubs and members, from the user manual.</sub></p>

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/calendar.webp" alt="Event calendar in the demo environment. Fictional data.">
      <br><sub>Event calendar</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/designer.webp" alt="Licence card designer in the demo environment. Fictional data.">
      <br><sub>Licence card designer</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/invoices.webp" alt="Club invoices in the demo environment. Fictional data.">
      <br><sub>Invoices</sub>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/committee.webp" alt="Club committee in the demo environment. Fictional data.">
      <br><sub>Committee</sub>
    </td>
  </tr>
</table>

## Features

| | | |
| --- | --- | --- |
| 👥 **Members and onboarding** Club rosters, adult and child join, and the signed enrolment form. | 🪪 **Licences and the card designer** Licence types, print jobs, and a two-sided card designer. | 💳 **Billing** Orders, invoices, credit notes, and Stripe checkout. |
| 🏛️ **Club management** Committees, families, fees, and the club profile. | 📅 **Event calendar** Dates, venues, and who can see each event. | 🌐 **Four languages** English, French, German, and Luxembourgish. |
| 📄 **PDFs** Invoices, credit notes, enrolment forms, and licence cards. | ⚖️ **Disciplinary** Case workflow, license suspension and revocation, open-ended bans, sanctions that follow the person, club committee document access, and a public license check. | |

## Tech stack

| Layer | What it is |
| --- | --- |
| Frontend | Next.js 16 on Node 26 |
| API | Django 6.1 and Django REST framework, Python 3.13 |
| Database | PostgreSQL 18 |
| Jobs and cache | Celery, Redis 8 |
| Packaging | Docker Compose |
| Hosting | Coolify, live at [app.ltkdf.org](https://app.ltkdf.org) |

## Architecture

```mermaid
flowchart LR
  browser[Browser]
  web[Next.js frontend]
  api[Django API]
  jobs[Celery worker and beat]
  db[(PostgreSQL)]
  cache[(Redis)]
  host[Coolify]

  browser --> web
  web --> api
  api --> db
  api --> cache
  jobs --> cache
  jobs --> db
  host --> web
  host --> api
  host --> jobs
```

## Contents

- [Branches](#branches)
- [Release notes](#release-notes)
- [CI](#ci-github-actions)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start-docker-first)
- [Demo accounts](#demo-accounts)
- [Verify install](#verify-install)
- [Docker notes](#docker-notes-beginner-friendly)
- [Deploy](#deploy-dokploy)
- [Screenshots](#screenshots)
- [Project structure](#project-structure)
- [Environment variables](#environment-variables)
- [Finance module](#finance-module-setup-stripe--webhooks--celery)
- [Licence card runbook](#license-card-operations-runbook)
- [Migrations](#migrations-and-role-rename-notes)
- [Local development](#local-development-optional)
- [Tests](#tests)
- [History tracking](#history-tracking-api-license--grade)
- [Profile pictures](#profile-picture-upload--editing)
- [MVP features](#mvp-features-current)
- [Contributing](#contributing)
- [Troubleshooting](#troubleshooting)

## Branches

Day-to-day work happens on `develop`. `main` receives a release when that release is merged there. The live app deploys `develop`. GitHub Actions runs on push and pull requests to `develop`, `main`, and `next-major` (`.github/workflows/ci.yml`).

## Release Notes

The displayed version is **0.13.1** (2026-11-03): the user manual for 0.13.0, with recaptured screenshots, the language menu, and rebuilt PDFs in four languages. Notes for a GitHub release are in `docs/releases/v0.13.1.md`.

- See `CHANGELOG.md` **0.13.1** for this version, **0.13.0** for setup, teams, desks, and languages, **0.12.0** for membership billing, **0.11.0** for club management, **0.10.0** for the event calendar, and **0.4.0** for the UI refresh and license-card designer.
- The last published GitHub release tag is `v0.13.0` (2026-11-03). Version 0.13.1 is recorded on `develop`. Merging it to `main` and creating the tag are separate steps.
- Architecture note: `docs/LTF-License-Manager-Modular-Extension.docx`.
- User manuals (EN, DE, FR, LB): `docs/user-manual/` (PDFs plus rebuild sources). See `docs/user-manual/README.md`. Those manuals describe 0.13.0, with the 0.13.1 screenshot and language-menu pass.
- Demo environment (a second app, fictional data only): `docs/demo-environment.md`. Never seed the live server.

## CI (GitHub Actions)

Automated CI runs on push and pull requests to `develop`, `main`, and `next-major`:
- Backend: migrations, Django checks, and test suite
- Frontend: lint and production build
- Workflow file: `.github/workflows/ci.yml`

## Prerequisites

<details>
<summary>Prerequisites</summary>

Required:
- Git
- Docker Desktop (Windows/macOS) or Docker Engine (Linux)
- Docker Compose v2 (`docker compose` command)

Download links:
- Git (Windows): https://git-scm.com/download/win
- Git (macOS): https://git-scm.com/download/mac
- Docker Desktop (Windows): https://www.docker.com/products/docker-desktop/
- Docker Desktop (macOS): https://www.docker.com/products/docker-desktop/

Optional for local (non-Docker) development:
- Python 3.13+
- Node 26+

Windows (WSL) notes:
- Use WSL2 with a Linux distro (Ubuntu recommended).
- Install Docker Desktop and enable WSL integration.

Quick install scripts (optional):
- Windows: `scripts/install-prereqs.bat`
- macOS: `scripts/install-prereqs-macos.sh`
- Linux: `scripts/install-prereqs-linux.sh`

</details>

## Quick Start (Docker-first)

<details>
<summary>Quick Start (Docker-first)</summary>

1. Clone the repo and enter the folder:

```
git clone https://github.com/Faustino-CIMA/ltf-dojang-hub.git
cd ltf-dojang-hub
```

2. Copy env template and adjust if needed:

```
cp .env.example .env
```

3. Build and start all services (production-like containers):

```
docker compose up --build
```

4. Apply migrations:

```
docker compose exec backend python manage.py migrate
```

5. Create Django superuser (ops console login). `createsuperuser` sets `is_superuser`; that is what opens the frontend ops console, not the federation role:

```
docker compose exec backend python manage.py createsuperuser
```

6. Open:
- Backend API: `http://localhost:8000/`
- Swagger docs: `http://localhost:8000/api/docs/`
- Frontend: `http://localhost:3000/`
- Ops Modules (superuser): `http://localhost:3000/en/dashboard/ops/settings`

On startup the backend runs `ensure_module_keys`. If `MODULE_CODE_PUBLIC_KEY` and `MODULE_CODE_PRIVATE_KEY` are unset, that creates one signing key in the database for this install. It does not print the key and it does not replace a key that already exists. Back up the database; that backup is the backup of the key.

Open **Ops → Settings → Modules**, mint a code (Club management, Event calendar, or Preview), then redeem that `LTF1.…` value. The install id shown above the field is not a product code. Each code **adds** modules; it does not turn off modules you already have. Then assign per-club modules to a club.

The same mint is available from the shell:

```
docker compose exec backend python manage.py mint_module_code --modules club_management,event_calendar
```

Set `MODULE_CODE_PUBLIC_KEY` alone only when someone else signs codes for this server. Do not call a product code a license.

</details>

## Demo accounts

<details>
<summary>Demo accounts</summary>

The live server holds real clubs and members, including minors. Do not run the demo seed on it, and do not point a demo login at the production database.

The demo is a second app with its own empty Postgres database and only fictional data. Step-by-step Coolify instructions, the environment variables, and how to wipe and reseed are in [`docs/demo-environment.md`](docs/demo-environment.md).

`seed_demo_data` and `seed_demo_accounts` both refuse to run unless `DEMO_MODE=true`. They also refuse when the database already contains a club or member that is not marked as demo data, unless you pass `--force-demo` together with `DEMO_MODE`. Even then they do not modify those rows. They are not part of container startup, so a redeploy does not change passwords.

The fictional logins are `demo_ltf_admin`, `demo_ltf_finance`, `demo_club_admin`, `demo_club_finance`, `demo_coach`, and `demo_member`. Each other demo club also gets `demo_club_admin_<slug>` (`moselle`, `red_lion`, `three_acorns`, `valley`). Club finance is a club admin: the app has no separate club-finance role. Passwords come from `DEMO_LTF_ADMIN_PASSWORD`, `DEMO_LTF_FINANCE_PASSWORD`, `DEMO_CLUB_ADMIN_PASSWORD`, `DEMO_CLUB_FINANCE_PASSWORD`, `DEMO_COACH_PASSWORD`, `DEMO_MEMBER_PASSWORD`, and `DEMO_CLUB_ADMIN_<SLUG>_PASSWORD` for the extra club admins, or are printed once when an account is created. Do not commit the values.

</details>

## Verify Install

<details>
<summary>Verify Install</summary>

Check services:
```
docker compose ps
```

Quick smoke checks:
```
curl http://localhost:8000/api/schema/
curl http://localhost:3000/
```

</details>

## Docker Notes (beginner-friendly)

<details>
<summary>Docker Notes (beginner-friendly)</summary>

Docker runs each part of the app in its own isolated container, so you do not have to install Python, Node, Postgres, or Redis on your machine. The `docker-compose.yml` file is the recipe that tells Docker which containers to start, how they talk to each other, and which ports are exposed on your laptop.

Key ideas (plain English):
- A **container** is a mini‑computer with just the app and its dependencies.
- **Images** are the blueprints, **containers** are running copies.
- **Ports** are how you access a container from your browser (for example `3000` for the frontend).
- **Volumes** store data on your machine so it is not lost when containers restart.

Common Docker commands you will use:
- Start everything: `docker compose up --build`
- Stop everything: `docker compose down`
- See running containers: `docker compose ps`
- View logs: `docker compose logs -f backend` (or `frontend`, `db`, `redis`, `worker`, `beat`)
- Run a command inside a container: `docker compose exec backend python manage.py migrate`

Traefik routing (optional):
- Base `docker-compose.yml` is Traefik-agnostic (safe for Dokploy without external network coupling).
- Use Traefik labels via override file when needed:
```
docker compose -f docker-compose.yml -f docker-compose.traefik.yml up -d --build
```

PgBouncer pooling (optional):
- Use the PgBouncer override to add a pooled Postgres hop for backend/worker/beat.
- Startup command:
```
docker compose -f docker-compose.yml -f docker-compose.pgbouncer.yml up -d --build
```
- This profile switches Django DB host to `pgbouncer` and sets `DJANGO_DB_CONN_MAX_AGE=0`.

What the services are:
- `frontend`: Next.js UI (accessible at `http://localhost:3000/`). UI changes need `docker compose up -d --build frontend` because the image has no source volume.
- `backend`: Django API (accessible at `http://localhost:8000/`). Superuser ops console is `/{locale}/dashboard/ops`.
- `db`: PostgreSQL database (data stored in a volume)
- `redis`: Redis message broker/cache
- `worker`: Celery background jobs (runs tasks like invoice emails). Shares the `ltf-license-manager-backend` image with backend and beat.
- `beat`: Celery scheduler (runs periodic jobs like license expiry reconciliation). Same image as backend/worker.

Important volumes:
- `postgres_data`: keeps your database data between restarts.
- `redis_data`: keeps Redis data between restarts (AOF enabled).
- `staticfiles_data`: stores collected static files from Django.
- `mediafiles_data`: stores uploaded member media files (profile pictures).
- Backend, worker, and beat use the built image (Coolify/VPS). Frontend message catalogs are copied into the image at `/app/i18n_frontend`. For local live code, add mounts in a gitignored `docker-compose.override.yml`.

Compose user mapping (Linux):
- `LOCAL_UID` and `LOCAL_GID` map container user permissions to your host user.
- Defaults are `1000:1000`; if your host user is different, set both in `.env`.

If Docker fails to start:
- Reboot Docker Desktop (Windows/macOS) or restart the Docker daemon (Linux).
- Check port conflicts (see Troubleshooting below).

</details>

## Deploy (Dokploy)

<details>
<summary>Deploy (Dokploy)</summary>

Use this short runbook to reduce cold-boot false negatives and proxy/routing surprises on Dokploy.

1. Required env values (minimum):
- `DJANGO_ALLOWED_HOSTS`
- `CSRF_TRUSTED_ORIGINS`
- `CORS_ALLOWED_ORIGINS`
- `DJANGO_SECURE_USE_X_FORWARDED_PROTO=True`
- `DJANGO_SECURE_SSL_REDIRECT=True`
- `DJANGO_SESSION_COOKIE_SECURE=True`
- `DJANGO_CSRF_COOKIE_SECURE=True`
- `DJANGO_SECURE_HSTS_SECONDS` / `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` / `DJANGO_SECURE_HSTS_PRELOAD`
- `NEXT_PUBLIC_API_URL` and `FRONTEND_BASE_URL`

2. Startup commands:
```
docker compose -f docker-compose.yml config
docker compose -f docker-compose.yml -f docker-compose.traefik.yml config
docker compose up -d --build
```

3. Health verification:
```
docker compose ps
curl -fsS http://localhost:8000/api/health/
curl -fsS http://localhost:3000/
```

4. Service logs (last 15 minutes):
```
docker compose logs --since=15m backend frontend worker beat
```

5. Basic restart/rollback procedure:
- Restart app tier only:
```
docker compose up -d --build backend frontend worker beat
```
- Roll back to a known good revision:
```
git checkout <known-good-sha>
docker compose up -d --build --force-recreate backend frontend worker beat
```
- After rollback, rerun the health verification commands above.

6. After a production deploy, run `python manage.py refresh_lu_addresses` once on the backend. The monthly job on the morning of the 6th does the same refresh. Card-checkout return URLs follow the production rules in Environment Variables (`FRONTEND_BASE_URL`, `STRIPE_CHECKOUT_SUCCESS_URL`, `STRIPE_CHECKOUT_CANCEL_URL`).

</details>

## Screenshots

<details>
<summary>Screenshots</summary>

Docker services (containers running):
![Docker services showing ltf-license-manager containers running](docs/screenshots/docker-desktop-containers.png)
_Caption: `docker compose ps` output with all core services running (backend, frontend, db, redis, worker)._

Terminal (Compose start + status):
![Terminal output showing docker compose up and docker compose ps](docs/screenshots/docker-compose-terminal.png)
_Caption: Example terminal output for building and checking running containers._

</details>

## Project Structure

```
/backend          Django + DRF API
/frontend         Next.js App Router UI
/infra            Infrastructure scaffolding for deployment-related assets
/docs/user-manual Multilingual user manuals (EN, DE, FR, LB): PDFs, Markdown sources, and rebuild tools
```

## Environment Variables

<details>
<summary>Environment Variables</summary>

See `.env.example` for required settings.
Note: `.env.example` is tracked in git, `.env` is ignored.

Key value for email verification links:
- `FRONTEND_BASE_URL` (default `http://localhost:3000`)
- `FRONTEND_DEFAULT_LOCALE` (default `en`)

Media uploads (profile pictures):
- `MEDIA_URL` (default `/media/`)
- `MEDIA_ROOT` (default `/app/media` in Docker)
- `DATA_UPLOAD_MAX_MEMORY_SIZE` (default `10485760` bytes / 10 MB)
- `FILE_UPLOAD_MAX_MEMORY_SIZE` (default `10485760` bytes / 10 MB)
- `CARD_FONT_ASSET_MAX_BYTES` (default `5242880` bytes / 5 MB, font uploads for License Card v2)
- `CARD_IMAGE_ASSET_MAX_BYTES` (default `8388608` bytes / 8 MB, image uploads for License Card v2)

Stripe + payments:
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_API_VERSION` (default `2026-01-28.clover`)
- `STRIPE_CHECKOUT_SUCCESS_URL` (session id is appended automatically if missing)
- `STRIPE_CHECKOUT_CANCEL_URL`

Production Stripe return URLs, using `https://app.ltkdf.org` as the live example:
- `FRONTEND_BASE_URL` is the site origin only: `https`, no trailing slash, and no `/en` or `/lb`. Example: `https://app.ltkdf.org`.
- `STRIPE_CHECKOUT_SUCCESS_URL` is `https://app.ltkdf.org/checkout/success?session_id={CHECKOUT_SESSION_ID}`.
- `STRIPE_CHECKOUT_CANCEL_URL` is `https://app.ltkdf.org/checkout/cancel`.
- `{CHECKOUT_SESSION_ID}` stays as those characters, braces included. Stripe replaces that token. Do not percent-encode the braces, and do not put a locale segment in the path.

Luxembourg addresses after deploy:
- Run `python manage.py refresh_lu_addresses` once on the backend so street lookup uses the official register. A monthly job also runs on the morning of the 6th. Until the table is filled, lookup falls back to the previous search.

SEPA (bank details on invoice emails):
- `INVOICE_SEPA_BENEFICIARY`
- `INVOICE_SEPA_IBAN`
- `INVOICE_SEPA_BIC`
- `INVOICE_SEPA_REMITTANCE_PREFIX`

Email (Resend):
- `RESEND_API_KEY`
- `RESEND_FROM_EMAIL`

Celery + Redis:
- `CELERY_BROKER_URL` (default `redis://redis:6379/0`)
- `CELERY_RESULT_BACKEND` (default `redis://redis:6379/1`)
- `REDIS_URL` (used for general cache/queues)
- `CELERY_PRINT_JOB_QUEUE` (default `print_jobs`, dedicated queue for print execution)
- `CELERY_PRINT_JOB_SOFT_TIME_LIMIT_SECONDS` (default `300`)
- `CELERY_PRINT_JOB_TIME_LIMIT_SECONDS` (default `360`)

Performance:
- `DJANGO_DB_CONN_MAX_AGE` (default `60`)
- `DJANGO_DB_CONN_HEALTH_CHECKS` (default `True`)
- `DJANGO_DB_CONNECT_TIMEOUT` (default `5`)
- `DJANGO_DB_STATEMENT_TIMEOUT_MS` (default `15000`)
- `DJANGO_DB_USE_PGBOUNCER` (default `False`; when `True`, startup `statement_timeout` option is skipped for PgBouncer compatibility)
- `POSTGRES_MAX_CONNECTIONS` (default `300`, container-level Postgres setting)
- `POSTGRES_SHARED_BUFFERS` (default `256MB`)
- `POSTGRES_EFFECTIVE_CACHE_SIZE` (default `768MB`)
- `POSTGRES_WORK_MEM` (default `8MB`)
- `POSTGRES_MAINTENANCE_WORK_MEM` (default `64MB`)
- `POSTGRES_LOG_MIN_DURATION_STATEMENT_MS` (default `750`, logs slow SQL statements in Postgres container logs)
- `DJANGO_CACHE_URL` (optional; set to Redis for shared cache across Gunicorn workers)
- `GUNICORN_WORKERS` (default `4`)
- `GUNICORN_THREADS` (default `2`)
- `GUNICORN_TIMEOUT` (default `120`)
- `API_PAGINATION_DEFAULT_PAGE_SIZE` (default `50`, used when `page` is requested)
- `API_PAGINATION_MAX_PAGE_SIZE` (default `200`)
- `PGBOUNCER_POOL_MODE` (default `transaction`, when using PgBouncer override)
- `PGBOUNCER_MAX_CLIENT_CONN` (default `500`)
- `PGBOUNCER_DEFAULT_POOL_SIZE` (default `50`)
- `PGBOUNCER_RESERVE_POOL_SIZE` (default `10`)
- `DASHBOARD_OVERVIEW_CACHE_TTL_SECONDS` (default `20`, short server-side cache for overview endpoints)
- `STRIPE_RECONCILE_BATCH_LIMIT` (default `50`, limits per-run Stripe reconciliation workload)
- `CELERY_RECONCILE_PENDING_STRIPE_INTERVAL_SECONDS` (default `120`, fallback Stripe polling interval)
- `CELERY_ACTIVATE_ELIGIBLE_LICENSES_MINUTE` (default `17`, hourly license activation minute offset)
- `CELERY_RECONCILE_EXPIRED_LICENSES_HOUR` (default `3`, daily expired-license reconciliation hour)
- `CELERY_RECONCILE_EXPIRED_LICENSES_MINUTE` (default `11`, daily expired-license reconciliation minute)

Encryption:
- `FERNET_KEYS` (optional, comma-separated keys for encrypted fields)
- If the variable is omitted or blank, the app derives one key from `DJANGO_SECRET_KEY`. Set your own key only when you mean to replace that one. Keep the previous key in the list until older rows have been saved again.

Product codes (not member licenses):
- Leave `MODULE_CODE_PUBLIC_KEY` and `MODULE_CODE_PRIVATE_KEY` unset. Startup runs `ensure_module_keys` and stores one signing key in the database. Back up the database to keep it.
- Set `MODULE_CODE_PUBLIC_KEY` alone when another party signs codes for this server. Minting stays off.
- Set both only to bring an existing keypair from another server. Those values override the database key.

</details>

## Finance Module Setup (Stripe + Webhooks + Celery)

<details>
<summary>Finance Module Setup (Stripe + Webhooks + Celery)</summary>

Stripe configuration:
- Set `STRIPE_SECRET_KEY` and `STRIPE_API_VERSION` in `.env`.
- Set `STRIPE_WEBHOOK_SECRET` to the signing secret for your Stripe webhook endpoint.
- Set `STRIPE_CHECKOUT_SUCCESS_URL` and `STRIPE_CHECKOUT_CANCEL_URL` to the frontend origin: `https`, no trailing slash, and no `/en` or `/lb`. On the live site that origin is `https://app.ltkdf.org`. Keep `{CHECKOUT_SESSION_ID}` as literal braces in the success URL. The same rules are under Environment Variables above.
- Club Admin checkout flow does not require an extra consent prompt; consent enforcement is handled in backend policy and user consent state.
- Finance access: LTF Finance has full access to orders/invoices/audit logs; LTF Admin can only perform fallback actions (confirm payment or activate licenses).

- Invoices do not include a QR code. The header shows the logo, the issuer's name and address, the email and website, and the issuer's default bank account. Other payment methods stay on the invoice email and the pay screens. A download saves the PDF under the invoice number, issuer, recipient, and issue date. Invoice and credit-note PDFs print a centred page number. On a multi-page invoice the last-page totals sit above that number, and earlier pages use the space that used to be reserved for the footer.
- Invoice, reminder, credit note, and order emails group identical items into one table row with quantity, unit price, and total. A credit note lists the credited amount. Bank-transfer instructions stay on an unpaid invoice and a payment reminder.
- The LTF Finance invoices list marks invoices that have a credit note and those that still owe a refund. Filters isolate those invoices. On the invoice page, credit notes, payments, and refunds sit above the line items.
- LTF Finance keeps approved and declined license cancellation requests on the cancellations list. Credit notes have their own Finance list, and Club Admin has the same list for that club's member invoices.

Webhook processing:
- The Stripe webhook endpoint expects a valid signature and then dispatches work to Celery.
- Make sure the `worker` and `beat` services are running: `docker compose up -d worker beat`.

Stripe CLI testing (optional):
- Install Stripe CLI: https://stripe.com/docs/stripe-cli
- Login: `stripe login`
- Forward webhooks to local backend:
```
stripe listen --forward-to localhost:8000/api/stripe/webhook/
```
- Trigger a test event:
```
stripe trigger checkout.session.completed
```

Finance API quick reference:
- `POST /api/stripe/webhook/` (Stripe events; signature required)
- `GET /api/payments/` (LTF Finance, read-only; supports `invoice_id`/`order_id` filters)
- `GET /api/invoices/{id}/pdf/` (invoice PDF)
- `GET /api/license-prices/` and `POST /api/license-prices/` (LTF Finance/Admin)
- `GET /api/club-orders/` and `GET /api/club-invoices/` (Club Admin scoped endpoints)
- `POST /api/license-cancellations/` (LTF Admin or Club Admin; groups billed licenses by invoice)
- `POST /api/license-cancellations/{id}/approve/` and `/decline/` (LTF Finance; one partial credit note, then revoke)
- `GET /api/invoices/` (LTF Finance; supports `credit=with_credit_note` and `credit=refund_due`)
- `GET /api/license-cancellations/?status=pending|approved|declined|all` (LTF Finance)
- `GET /api/credit-notes/` (LTF Finance) and `GET /api/club-credit-notes/` (Club Admin, own club member invoices)

Celery + Redis:
- `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` must point to Redis.
- Redis must be running for background jobs (invoice emails, webhook processing).
- `beat` runs periodic jobs (for example daily expired-license reconciliation).
- Worker should consume both default and print queues (compose default: `celery,print_jobs`).

Print artifact lifecycle:
- Prune old print-job PDFs safely:
  - Dry run: `docker compose exec backend python manage.py prune_print_job_artifacts --days 30 --dry-run`
  - Apply: `docker compose exec backend python manage.py prune_print_job_artifacts --days 30`

</details>

## License Card Operations Runbook

<details>
<summary>License Card Operations Runbook</summary>

Role split:
- LTF Admin: manages templates/versions, dual-side designer payloads, simulation previews, and can execute/retry/cancel any print job.
- Club Admin: can execute/retry/cancel own-club print jobs, preview or download the PDF, delete a draft, succeeded, failed, or cancelled own-club job, and view own-club print history. A queued or running job has to be cancelled before it can be deleted. LTF Admin can do the same for any club's job.

### License Card v2.1.2 Quick Usage (v0.3.6)

LTF Admin flow:
1. Open `/{locale}/dashboard/ltf/license-cards`.
2. Create or select a template, then open the designer.
3. Build both `front` and `back` sides, run side-aware previews (`preview-data`, live simulation HTML, card/sheet PDF), then publish.
4. Validate print behavior from the print-jobs page (`execute -> preview or download PDF -> history`). Printer profiles live in Settings.

Club Admin flow:
1. Open `/{locale}/dashboard/club/print-jobs`.
2. Confirm a succeeded job can be previewed and downloaded, and that delete asks for confirmation.

v0.3.6 Printer profiles (user-owned) notes:
- Printer profiles are owner-scoped: each user (LTF Admin or Club Admin) sees and manages only their own profiles.
- LTF Admin: full CRUD at `/{locale}/dashboard/ltf/settings?tab=printers`. Club Admin: manage profiles at `/{locale}/dashboard/club/settings?tab=printers`. The old addresses redirect there.
- Offsets (`x_offset_mm`, `y_offset_mm`) are applied only in the final PDF; designer canvas and live simulation are unchanged.
- Sheet preview and print execution apply the selected `printer_profile` offsets in final PDF rendering.
- LP798 geometry and sheet-slot placement remain locked (`85.00x55.00`, margins/gaps `15/10/15` and `10/0`) with guide neutrality preserved.
- Multi-image asset reliability and simulation/PDF parity remain stable.

Primary API workflow:
- Template manager/designer:
  - `POST /api/card-templates/`
  - `POST /api/card-template-versions/`
  - `PATCH /api/card-template-versions/{id}/`
  - `POST /api/card-template-versions/{id}/publish/`
  - `POST /api/card-templates/{id}/clone/`
  - `POST /api/card-templates/{id}/set-default/`
- Preview endpoints:
  - `POST /api/card-template-versions/{id}/preview-data/`
  - `POST /api/card-template-versions/{id}/preview-card-pdf/`
  - `POST /api/card-template-versions/{id}/preview-sheet-pdf/` (supports `printer_profile_id`)
  - `POST /api/card-template-versions/{id}/preview-card-html/` (live simulation payload)
- Printer profiles:
  - `GET/POST /api/printer-profiles/`
- Print jobs:
  - `POST /api/print-jobs/`
  - `POST /api/print-jobs/{id}/execute/`
  - `POST /api/print-jobs/{id}/retry/`
  - `POST /api/print-jobs/{id}/cancel/`
  - `DELETE /api/print-jobs/{id}/`
  - `GET /api/print-jobs/{id}/pdf/`
  - `GET /api/print-jobs/{id}/history/`
- Designer asset libraries (LTF Admin):
  - `GET/POST /api/card-font-assets/`
  - `GET/POST /api/card-image-assets/`

License Card v2 behavior notes:
- `design_payload` supports dual-side structure under `sides.front` and `sides.back`.
- Preview requests support `side` (`front` or `back`) and return side-aware metadata (`active_side`, `available_sides`, `side_summary`).
- List/filter on print jobs supports `status`, `club_id`, `template_version_id`, `requested_by_id`, `created_from`, `created_to`, and `q`.
- SVG hardening for card image assets:
  - `.svg` uploads are sanitized server-side with a strict allowlist before storage.
  - Allowed SVG tags are limited to drawing primitives and gradients (`svg`, `g`, `path`, `rect`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `defs`, `linearGradient`, `radialGradient`, `stop`, `clipPath`).
  - Event handlers, script-capable tags, dangerous protocols (`javascript:`, `file:`, `vbscript:`), and external resource references are blocked.
  - Render pipeline image sources reject dangerous schemes and non-image `data:` payloads.
  - No additional environment variables are required for this hardening path.

Operational checks:
- Keep runtime schema current: `docker compose exec backend python manage.py migrate`
- Recreate app services after updates so runtime processes load new code/queue args:
  - `docker compose up -d --force-recreate backend worker`
- Verify worker queue binding includes print queue:
  - `docker compose top worker`
  - expected command contains `-Q celery,print_jobs`

Rollout and rollback checklists:
- See `docs/license-card-rollout-rollback-checklists.md`

</details>

## Migrations and Role Rename Notes

<details>
<summary>Migrations and Role Rename Notes</summary>

If you have existing users from earlier versions:
- A legacy role value `nma_admin` is automatically normalized to `ltf_admin` by a migration.
- Run migrations after upgrading: `docker compose exec backend python manage.py migrate`.
- Disciplinary settings, cases, and the `disciplinary` desk arrive in `disciplinary.0001_initial` and `accounts.0017_disciplinary_desk`. Case workflow fields and notice kinds arrive in `disciplinary.0002_disciplinaryappeal_replacement_count_and_more` and `members.0040_remove_adminnotice_one_open_admin_notice_per_member_kind_and_more`. The `suspended` license status arrives in `licenses.0073_license_suspended_status`. Open-ended bans, the subject SSN key, and case history arrive in `disciplinary.0003_open_ended_ban_and_ssn_key`. Existing cases receive the SSN key in `disciplinary.0004_backfill_subject_ssn_key`. Deploy runs migrate. Restart beat so it picks up `reactivate-disciplinary-suspensions-daily`. No extra Coolify command is required.
- After migrating, verify any admin/finance users still have the correct role in the admin UI.

Recommended host alignment (prevents CORS errors):
- Keep frontend and backend on the same host (use either `localhost` or `127.0.0.1` consistently).
- Example `.env` values:

```
FRONTEND_BASE_URL=http://127.0.0.1:3000
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

Ports used:
- `3000` (Frontend)
- `8000` (Backend API)
- `5432` (PostgreSQL)
- `6379` (Redis)

</details>

## Local Development (optional)

<details>
<summary>Local Development (optional)</summary>

Backend:

```
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Frontend:

```
cd frontend
npm install
npm run dev
```

Note: Local dev uses the Next.js dev server and Django dev server. Docker compose uses production-style `gunicorn` and `next start`.

</details>

## Tests

<details>
<summary>Tests</summary>

Backend:

```
docker compose exec backend python manage.py test
```

License card focused backend verification:

```
docker compose exec backend python manage.py test --keepdb --noinput licenses.test_cards
```

Frontend:

```
cd frontend
npm test -- --runInBand
```

Profile picture focused frontend tests:

```
cd frontend
npm test -- --runInBand src/components/profile-photo/profile-photo-manager.test.tsx src/lib/club-admin-api.test.ts
```

or in Docker:

```
docker compose run --rm frontend npm test -- --runInBand
```

</details>

## History Tracking API (License + Grade)

<details>
<summary>History Tracking API (License + Grade)</summary>

Member history endpoints:
- `GET /api/members/{id}/history/` (combined license + grade history)
- `GET /api/members/{id}/license-history/` (each event includes the license's current `license_status`, start date, and end date)
- `GET /api/members/{id}/grade-history/`
- `POST /api/members/{id}/promote-grade/` (Club Admin / Coach)
- `PATCH /api/members/{id}/grade-history/{history_id}/` (Club Admin / Coach)
- `DELETE /api/members/{id}/grade-history/{history_id}/` (Club Admin / Coach)

Role access:
- Member: own history only
- Club Admin / Coach: own-club members
- LTF Admin: all members
- LTF Finance: financially relevant license history only (order/payment-linked), grade history denied

GDPR notes:
- `GET /api/auth/data-export/` now includes `license_history`, `grade_history`, and `profile_photo`
- `DELETE /api/auth/data-delete/` anonymizes grade history free text/proof fields and clears stored profile picture files before user deletion

Audit + immutability:
- `License` uses `django-simple-history` (`HistoricalLicense`) for field-level change history
- `LicenseHistoryEvent` is an append-only business timeline
- `GradePromotionHistory` is managed from the Grades section (add, edit, delete). Direct model `delete()` stays blocked; the API delete path removes a mistaken entry and syncs the member’s current belt rank from the latest remaining promotion. Official grades are the standard Kup / Poom / Dan list only.

</details>

## Profile Picture Upload + Editing

<details>
<summary>Profile Picture Upload + Editing</summary>

Backend endpoints:
- `GET /api/members/{id}/profile-picture/` (current image metadata + URLs)
- `POST /api/members/{id}/profile-picture/` (multipart upload)
- `DELETE /api/members/{id}/profile-picture/`
- `GET /api/members/{id}/profile-picture/download/`

Role access:
- Member: own profile picture
- Club Admin: own-club members
- LTF Admin: all members
- LTF Finance: read-only (no upload/delete)

Validation + processing:
- Accepted upload inputs: JPEG, PNG, HEIC/HEIF (input), max 10 MB by default
- Processed output is sanitized and stored as JPEG with thumbnail generation
- Minimum processed resolution: `945x1181` (8x10 print-ready target)
- Explicit photo consent checkbox is required on upload
- If a member account exists, user-level consent must be granted before photo storage

Frontend UX:
- Drag-and-drop upload, file picker, and camera capture (`accept=\"image/*\" capture`)
- Fixed 8:10 crop with zoom/drag and live preview
- Optional client-side background removal + solid color replacement
- Library note: npm alias is used so imports stay `@imgly/background-removal-js` while resolving to IMGLY's published package

GDPR:
- `GET /api/auth/data-export/` now includes `profile_photo` metadata and download reference
- `DELETE /api/auth/data-delete/` clears stored profile picture files and metadata before user deletion

</details>

## MVP Features (current)

<details>
<summary>MVP Features (current)</summary>

- Role-based authentication (LTF admin, LTF finance, club admin, coach, member)
- Core models: Club, Member, License, LicenseType
- Email verification + password reset flow
- Club admin management (LTF assigns, limits per club)
- License type management (LTF-managed)
- Finance module: orders, invoices, Stripe checkout, audit logs (finance-only access)
- License history timeline (one row per license, current status; immutable events + django-simple-history)
- Grade promotion history timeline with member current grade sync
- Profile picture upload/edit flow (drag-drop, camera, 8:10 crop, optional client-side background removal)
- CSV import for clubs and members with mapping + preview. Club data import matches a social security number through `ssn_key` and refuses a date of birth that does not match the number.
- GDPR endpoints: consent, data export, data delete
- i18n scaffolding (English + Luxembourgish)

</details>

## Contributing

- Use conventional commits: `feat:`, `fix:`, `docs:`, `chore:`

## Troubleshooting

<details>
<summary>Troubleshooting</summary>

- **Missing `.env`**: Create it from `.env.example` and ensure values are set.
- **Port conflicts**: Stop services using ports 3000/8000/5432/6379 or change ports in `docker-compose.yml`.
- **LAN/mobile login issues (`DisallowedHost` / CORS)**: for local dev, keep `DJANGO_ALLOW_ALL_HOSTS_IN_DEBUG=True` and restart backend. Frontend API requests now remap loopback API URLs (`localhost`/`127.0.0.1`) to the browser hostname, so phone access via `http://<your-lan-ip>:3000` can call `http://<your-lan-ip>:8000` without hardcoding IPs. If using `CORS_ALLOWED_ORIGIN_REGEXES`, separate multiple patterns with semicolons (`;`) or use a JSON array.
- **Debug log mount**: Docker mounts `.cursor/` into backend/worker for runtime debug logs. Keep it unless you remove debug logging.
- **Database not ready**: Wait for `docker compose ps` to show healthy, or restart with `docker compose restart db`.
- **Stuck migrations**: `docker compose down -v` to reset volumes (data loss), then `docker compose up --build`.
- **Celery Beat schedule file**: `backend/celerybeat-schedule` is generated locally; keep it out of git.
- **makemigrations permission denied in Docker**: run `python backend/manage.py makemigrations` locally or add the migration file in the repo, then run `docker compose exec backend python manage.py migrate`.
- **`traefik-public` network not found**: either create it manually (`docker network create traefik-public`) or deploy with base compose only (without `docker-compose.traefik.yml`) and use Dokploy domain routing UI.

</details>
