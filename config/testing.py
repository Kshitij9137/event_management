import datetime

from accounts.models import Organization
from events.models import Event


def make_org(email="a@test.com", name="Org A"):
    return Organization.objects.create_user(
        email=email,
        password="StrongPass123!",
        org_name=name,
    )


def make_event(org, **overrides):
    data = {
        "organization": org,
        "name": "Tech Fest",
        "description": "Test event",
        "event_date": datetime.date.today() + datetime.timedelta(days=10),
        "start_time": datetime.time(10, 0),
        "end_time": datetime.time(12, 0),
        "venue": "Main Hall",
        "organizer_name": "Org",
        "contact_email": "o@test.com",
        "max_registrations": 10,
    }
    data.update(overrides)
    return Event.objects.create(**data)
