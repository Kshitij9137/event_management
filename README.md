# EventHub: Event Management and Registration Platform

A Django application for organizations to create events, build public landing pages,
configure dynamic registration forms, manage ticket capacity, and export participants.

**Live demo:** [https://event-management-3eay.onrender.com](https://event-management-3eay.onrender.com)


## Features

- Email-based organization signup, login and logout
- Event CRUD, publishing, cancellation and registration controls
- Three-step event creation, multi-image galleries and promotional video links
- Landing-page customization with eight section types
- Classic and modern landing-page templates with drag-and-drop ordering
- Dynamic registration forms with image uploads and field limits
- Free tickets with event and category capacity limits
- Public event pages, signed QR PDF tickets and confirmation emails
- Participant search, filters, pagination, details and CSV export
- Registration chart and staff-only site administration/takedown panel
- Formula-injection protection in CSV exports

## Tech stack

| Area | Choice |
|---|---|
| Backend | Django 5.2 and Python |
| Frontend | Django templates, Bootstrap 5 and vanilla JavaScript |
| Database | SQLite locally; PostgreSQL through `DATABASE_URL` in production |
| Images | Django storage locally; Cloudinary in production |
| Private registration uploads | Protected local filesystem storage |
| Static files | WhiteNoise |
| Email | Console locally; SMTP or Resend in production |

## Architecture

| App | Responsibility |
|---|---|
| `accounts` | Organization accounts and authentication |
| `events` | Events, ticket categories, dashboard and ownership checks |
| `builder` | Landing pages, sections and registration fields |
| `registrations` | Public registration, capacity logic, participants and CSV |
| `siteadmin` | Staff-only event overview and public-page takedown controls |

## Database schema

```mermaid
erDiagram
    ORGANIZATION ||--o{ EVENT : owns
    EVENT ||--|| LANDING_PAGE : has
    LANDING_PAGE ||--o{ PAGE_SECTION : contains
    EVENT ||--o{ REGISTRATION_FIELD : defines
    EVENT ||--o{ TICKET_CATEGORY : offers
    EVENT ||--o{ REGISTRATION : receives
    EVENT ||--o{ EVENT_IMAGE : galleries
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
        bool is_taken_down
        string promo_video_url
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
        int min_value
        int max_value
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
    EVENT_IMAGE {
        int id PK
        int event_id FK
        string image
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
| `SITE_URL` | Public base URL used in ticket emails |
| `PRIVATE_UPLOAD_ROOT` | Private registration-image storage directory |

## Production deployment

The live application is hosted on Render at
[event-management-3eay.onrender.com](https://event-management-3eay.onrender.com).
It uses the `my-first-project` Neon PostgreSQL project on its `production` branch.
Cloudinary is configured for public event media, and Resend is configured for
transactional email. Render environment variables hold the production settings;
connection strings, API keys, and other secrets must not be committed to Git.

Render builds and starts the Django service with:

```text
pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
gunicorn config.wsgi:application
```

The demo organization and sample event have been seeded in the production
database, and a Django superuser has been created. The live flow has been tested
for event publishing, image upload, visitor registration, confirmation email,
ticket PDF download, and CSV export. Keep the administrator credentials private;
do not add them to this README.

## Demo credentials

The `seed_demo` command uses these defaults unless `DEMO_EMAIL` or
`DEMO_PASSWORD` is set:

| Account | Email | Password |
|---|---|---|
| Demo organization | `demo@example.com` | `DemoPass123!` |

Run `python manage.py seed_demo` to create this account and sample event. These
are public demo credentials; do not reuse them for an administrator account.

To grant a trusted organization staff access to `/siteadmin/`, use:

```powershell
python manage.py shell -c "from accounts.models import Organization; u=Organization.objects.get(email='staff@example.com'); u.is_staff=True; u.save(update_fields=['is_staff'])"
```

## Features skipped or partially implemented

- The platform has a staff-only administration panel for event takedown and platform-wide registration visibility, but organization activation/deactivation controls are not included.
- Stripe and other payment flows are intentionally omitted because all event registrations are free.

## Assumptions and known limitations

- Registration is free; no payment flow is included.
- One email can register once per event; email addresses are lower-cased.
- Event and ticket-category limits both apply; the lower remaining amount is enforced.
- A ticket category with registrations cannot be deleted.
- Custom answer content is stored as JSON and is not searchable.
- Registration form images are limited to JPG/PNG/WEBP and 2 MB, and are served through owner-authorized downloads. Configure `PRIVATE_UPLOAD_ROOT` on a persistent private volume in production; these files are deliberately not stored in public Cloudinary media.
- Staff accounts must have Django's `is_staff` flag to access `/siteadmin/`.
- Signed QR ticket links expire after 30 days. Set `SITE_URL` to the public HTTPS origin before sending production emails.
- CSV values beginning with `=`, `+`, `-`, `@`, tab or carriage return receive an apostrophe.
- The live demo needs external PostgreSQL, Cloudinary and email configuration.

## Concurrency

Registration runs in `transaction.atomic()` and locks event/ticket rows.
SQLite serializes writes and database-lock errors are reported as a friendly retry message.
PostgreSQL is recommended for concurrent production traffic.
