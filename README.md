# EventHub: Event Management and Registration Platform

A Django application for organizations to create events, build public landing pages,
configure dynamic registration forms, manage ticket capacity, and export participants.

**Live demo:** Add your deployed URL here.

**Demo video:** Add your Loom or YouTube link here.

## Features

- Email-based organization signup, login and logout
- Event CRUD, publishing, cancellation and registration controls
- Landing-page customization with eight section types
- Dynamic registration forms with nine field types
- Free tickets with event and category capacity limits
- Public event pages and confirmation emails
- Participant search, filters, pagination, details and CSV export
- Formula-injection protection in CSV exports

## Tech stack

| Area | Choice |
|---|---|
| Backend | Django 5.2 and Python |
| Frontend | Django templates, Bootstrap 5 and vanilla JavaScript |
| Database | SQLite locally; PostgreSQL through `DATABASE_URL` in production |
| Images | Django storage locally; Cloudinary in production |
| Static files | WhiteNoise |
| Email | Console locally; SMTP or Resend in production |

## Architecture

| App | Responsibility |
|---|---|
| `accounts` | Organization accounts and authentication |
| `events` | Events, ticket categories, dashboard and ownership checks |
| `builder` | Landing pages, sections and registration fields |
| `registrations` | Public registration, capacity logic, participants and CSV |

## Database schema

```mermaid
erDiagram
    ORGANIZATION ||--o{ EVENT : owns
    EVENT ||--|| LANDING_PAGE : has
    LANDING_PAGE ||--o{ PAGE_SECTION : contains
    EVENT ||--o{ REGISTRATION_FIELD : defines
    EVENT ||--o{ TICKET_CATEGORY : offers
    EVENT ||--o{ REGISTRATION : receives
    TICKET_CATEGORY ||--o{ REGISTRATION : chosen

    ORGANIZATION {
        int id PK
        string email UK
        string org_name
    }
    EVENT {
        int id PK
        int organization_id FK
        string name
        string slug UK
        string status
        date event_date
        int max_registrations
    }
    TICKET_CATEGORY {
        int id PK
        int event_id FK
        string name
        int quantity
    }
    LANDING_PAGE {
        int id PK
        int event_id FK
        string primary_color
        string font_family
    }
    PAGE_SECTION {
        int id PK
        int landing_page_id FK
        string section_type
        json content
        int position
    }
    REGISTRATION_FIELD {
        int id PK
        int event_id FK
        string label
        string field_type
        bool is_required
        json options
    }
    REGISTRATION {
        int id PK
        int event_id FK
        int ticket_category_id FK
        string registration_id UK
        string participant_name
        string participant_email
        json answers
    }
```

Constraints include unique participant email per event and unique ticket name per event.
Registration answers are saved as JSON together with their labels.

## Run locally

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
python manage.py test
```

Generate a secret key:

```powershell
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

## Environment variables

Copy `.env.example` to `.env`. `DATABASE_URL` empty uses SQLite. Without email settings,
confirmation emails print to the terminal.

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django signing and encryption key |
| `DEBUG` | Set `True` locally and `False` in production |
| `ALLOWED_HOSTS` | Comma-separated allowed hostnames |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated HTTPS origins |
| `DATABASE_URL` | PostgreSQL or SQLite database URL |
| `EMAIL_HOST` / credentials | Optional SMTP email |
| `RESEND_API_KEY` | Optional Resend API email |
| `DEFAULT_FROM_EMAIL` | Confirmation email sender |
| `CLOUDINARY_URL` | Persistent image storage |

## Demo credentials

| Role | Email | Password |
|---|---|---|
| Organization | `demo@example.com` | `DemoPass123!` |

Run `python manage.py seed_demo` to create this account and sample event.

## Assumptions and known limitations

- Registration is free; no payment flow is included.
- One email can register once per event; email addresses are lower-cased.
- Event and ticket-category limits both apply; the lower remaining amount is enforced.
- A ticket category with registrations cannot be deleted.
- Custom answer content is stored as JSON and is not searchable.
- CSV values beginning with `=`, `+`, `-`, `@`, tab or carriage return receive an apostrophe.
- The live demo needs external PostgreSQL, Cloudinary and email configuration.

## Concurrency

Registration runs in `transaction.atomic()` and locks event/ticket rows.
SQLite serializes writes and database-lock errors are reported as a friendly retry message.
PostgreSQL is recommended for concurrent production traffic.
