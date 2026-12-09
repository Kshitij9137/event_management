# Event Management

Django application for organizations to manage events, landing pages,
registration forms, ticket categories, and public participant registration.

## Run locally

1. Activate the project virtual environment.
2. Set `SECRET_KEY` and `DEBUG=True` in `.env` (see `.env.example`).
3. Apply migrations and start the development server:

   ```powershell
   python manage.py migrate
   python manage.py runserver
   ```

Sign up at `/accounts/signup/`.

## Phase 2 assumptions

- `RegistrationField.system_key` identifies the default name and email fields.
  The first phone field supplies `participant_phone`.
- List-style landing-page section content is stored under `{"entries": [...]}`.
- Ticket categories use `on_delete=RESTRICT`; deleting an event still cascades
  through all of its registrations.
