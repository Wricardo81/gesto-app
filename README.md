# BitsAgenda OS

**Scheduling, business management and WhatsApp booking — Engenharia de Bits**

![Python](https://img.shields.io/badge/Python-CI%203.14-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1)
![PWA](https://img.shields.io/badge/PWA-Frontend-5A0FC8)
[![Historical CI](https://img.shields.io/badge/Historical%20CI-226%20passed-brightgreen)](https://github.com/Wricardo81/gesto-app/actions/runs/36425324543)

[Engenharia de Bits](https://engenhariadebits.com.br) · [Português](#resumo-em-português)

## Overview

BitsAgenda OS is a SaaS scheduling and business management project developed by Engenharia de Bits. Its public September 2026 snapshot demonstrates a layered Python backend, a web frontend with Progressive Web App assets, business management modules and a WhatsApp booking pipeline.

This README describes the public `master` snapshot at `044b753679e1fb2af7b244d5f59f8a361e30be4f`, not the latest commercial development version. The repository name `gesto-app` is retained for historical continuity. The older `main` branch contains an earlier implementation.

## Technical highlights

- Scheduling, availability, blocked time slots, cancellation rules and waiting lists.
- Customer management and CRM interaction components.
- Professional and service management, commissions and payout components.
- Tenant access, operational users, branding and subscription management components.
- WhatsApp booking assistant, webhook processing, outbound messaging and durable outbox components.
- Stripe and Mercado Pago billing integration components.
- JWT authentication, observability middleware and automated regression tests.
- PWA manifest, service worker, offline page and desktop/mobile screenshot assets.

These are modules identified in the public source inventory; their presence does not establish production availability or complete end-to-end coverage.

## Architecture

```mermaid
flowchart TD
    UI[Web frontend / PWA] --> API[FastAPI routers]
    API --> S[Business services]
    S --> R[Repositories / SQLAlchemy models]
    R --> DB[(PostgreSQL)]
    S --> W[WhatsApp booking and outbox]
    S --> B[Billing integration components]
    API --- O[Observability middleware]
    T[Pytest / GitHub Actions] -. regression checks .-> API
```

Logical module view; not a verified production deployment topology.

## Technology stack

| Layer | Technology |
| --- | --- |
| Backend | Python, FastAPI, Uvicorn |
| Persistence | SQLAlchemy, PostgreSQL drivers, Alembic |
| Configuration | Pydantic, Pydantic Settings, python-dotenv |
| Authentication | PyJWT, Passlib, bcrypt |
| Frontend | HTML, CSS, JavaScript, PWA |
| Testing | Pytest, GitHub Actions (Python 3.14) |
| Deployment configuration | Render cron, Netlify frontend |

## Repository structure

```text
backend/
  routers/       HTTP interface modules
  services/      Business logic and integrations
  repositories/  Persistence operations
  middleware/    Observability
  migrations/    Alembic configuration and revisions
  scripts/       Operational and database scripts
  tests/         Automated tests
frontend/        Web pages, styles, scripts and PWA assets
docs/            Technical notes
tools/           PWA asset generation
.github/         Backend CI workflow
```

The reference snapshot contains 160 tracked files, including 117 backend files, 33 frontend files, 30 test files and 15 Alembic revision scripts (18 files in the migrations directory overall).

## Public frontend assets

The repository includes [desktop](frontend/screenshots/desktop-wide.png) and [mobile](frontend/screenshots/mobile-narrow.png) PWA screenshot assets. They are provided as repository references, not verified current production screenshots.

## Local development

Use an isolated clone of `master`, a Python 3.14 environment matching CI, and a dedicated disposable development database. Never reuse production credentials or run operational scripts against a production database.

From PowerShell:

```powershell
git clone --branch master https://github.com/Wricardo81/gesto-app.git bitsagenda-public
Set-Location bitsagenda-public\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

These are environment preparation commands, not a validated complete startup procedure. Review the settings, database configuration, migration history and deployment notes before starting the application or running tests. Dependency installation and local startup were not independently reproduced during this documentation audit.

## Configuration

The public `backend/.env.example` lists the following configuration names. Keep real values private and review the template before using it.

| Purpose | Variables |
| --- | --- |
| Database | `DATABASE_URL`, `DATABASE_DIRECT_URL` |
| Authentication | `JWT_SECRET_KEY` |
| Browser access | `CORS_ORIGINS` |
| SaaS administration | `SAAS_ADMIN_EMAIL`, `SAAS_ADMIN_PASSWORD_HASH` |
| Trial | `TRIAL_DIAS_PADRAO`, `TRIAL_LIMITE_AGENDAMENTOS` |
| Stripe | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_MENSAL`, `STRIPE_PRICE_TRIMESTRAL`, `STRIPE_PRICE_ANUAL` |
| Mercado Pago | `MERCADO_PAGO_ACCESS_TOKEN`, `MERCADO_PAGO_NOTIFICATION_URL`, `MERCADO_PAGO_WEBHOOK_SECRET` |

This list reflects the example file, not an exhaustive runtime configuration contract. Do not commit real secrets, tokens, password hashes or database connection credentials.

## Automated tests and evidence

The historical workflow uses Python 3.14, installs dependencies, compiles critical modules and runs two separate pytest commands from the backend directory:

```powershell
python -m pytest tests/test_settings_jwt_contract.py -q
python -m pytest tests --ignore=tests/test_settings_jwt_contract.py -q
```

Review the [workflow](.github/workflows/backend-tests.yml) for its environment setup before reproducing these commands locally.

| Evidence | Result |
| --- | --- |
| [PR #1](https://github.com/Wricardo81/gesto-app/pull/1) | CRM, booking assistant and WhatsApp pipeline integration |
| [PR #2](https://github.com/Wricardo81/gesto-app/pull/2) | WhatsApp pipeline hardening |
| [CI run 36425324543](https://github.com/Wricardo81/gesto-app/actions/runs/36425324543) | Success, 6 + 220 passed; warnings present |
| Tested head | `f4b25329ecce95152104cfb04455716865061fef` |
| Reference master | `044b753679e1fb2af7b244d5f59f8a361e30be4f` |

The tested head and reference master share the same Git tree (`3b5ef1dd173e66bf514caf938fd0b8d5eab48942`). The result is historical evidence from September 28, 2026, not a new test run or a coverage percentage.

## Deployment references

- [Backend deployment](DEPLOY_BACKEND.md)
- [Frontend deployment](DEPLOY_FRONTEND.md)
- [WhatsApp outbox deployment](DEPLOY_OUTBOX_WHATSAPP.md)
- [Roles, permissions and commissions](docs/sprint-4-perfis-permissoes-comissoes.md)

The public snapshot includes Render cron configuration and a Netlify frontend publish directory. External hosting settings and active deployment branches were not verified.

## Current scope and limitations

- This is a historical public snapshot, not the latest commercial codebase.
- No fresh dependency vulnerability audit, full secret scan, load test or production certification is claimed.
- Payment and WhatsApp provider integrations were not independently exercised against live services.
- Historical test success does not prove complete tenant isolation, authorization or security.
- The repository has no declared open-source license in the audited metadata. Public visibility does not grant unrestricted reuse rights.

## Resumo em português

O **BitsAgenda OS** é um projeto SaaS de gestão de agendamentos da Engenharia de Bits. A versão pública de setembro de 2026 apresenta backend Python/FastAPI em camadas, frontend PWA, módulos de CRM, gestão de profissionais, comissões, fila de espera, cobrança e componentes de automação de agendamentos pelo WhatsApp.

O snapshot de referência possui 160 arquivos, 30 arquivos de testes e 15 scripts de revisão Alembic. A CI histórica registrou 226 testes aprovados em duas execuções da suíte, com avisos. O resultado não representa uma nova execução nem certificação de produção.

A branch `main` preserva a implementação inicial; esta documentação descreve a versão pública de referência em `master`. A evolução comercial posterior não está representada neste inventário.

## Author

**Wildson Ricardo Santos** — Engenharia de Bits

[GitHub](https://github.com/Wricardo81) · [Engenharia de Bits](https://engenhariadebits.com.br)
