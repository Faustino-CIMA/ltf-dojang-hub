# LTF Dojang Hub — Project Context

Authoritative product history lives in `CHANGELOG.md`, `docs/releases/`, and `docs/user-manual/`. This file keeps only domain invariants and workflow decisions that code and CI cannot infer on their own.

## Architecture & Stack
- Backend: Django + Django REST Framework (`backend/`), PostgreSQL 18, Redis + Celery worker/beat sharing the backend image.
- Frontend: Next.js App Router + React + TypeScript + Tailwind (`frontend/`), localized in `en`, `fr`, `de`, and `lb` (`frontend/src/messages/`). Emails and PDFs remain in English and Luxembourgish.
- Deployment: Docker containers via Coolify (`app.ltkdf.org`). Local live bind-mounts belong in gitignored `docker-compose.override.yml`, never in production compose files.

## Domain Invariants
- **Entitlements vs. licenses**: Never call a software/module entitlement a "license". Licenses belong to Taekwondo members; software access is a module entitlement redeemed via signed `LTF1.*` product codes (additive).
- **Finance & invoicing**:
  - Batch license orders create one `Order` and one grouped `Invoice`.
  - Stripe uses `invoice_number` (not `order_number`) as the payment reference.
  - Club Admin payments do not require an extra consent prompt.
  - Club-to-member invoices use the club letterhead; federation license invoices use the federation letterhead.
  - Club-fee invoices never activate federation licenses.
  - A family invoice is one club order: the printed recipient may be a parent/guardian, while the ledger member remains a family member, and the printed name/address are snapshotted onto the invoice at issue time. An all-minor family without a chosen recipient cannot be issued.
  - All financial, license, and grade history records are immutable and audited.
- **Responsive UI sizing**: Shared controls and tables use the CSS custom-property tokens in `ltf_theme.css` (`--control-height`, `--table-row-height`, `--control-padding-x`, `--checkbox-border`) with `@media (pointer: coarse)` overrides rather than hardcoded pixel heights.

## Workflow Notes
- Day-to-day work lands on feature branches off the active development branch; releases are merged to `main` and tagged separately.
- Keep `CHANGELOG.md` and `README.md` aligned when shipping user-facing features or release milestones.
