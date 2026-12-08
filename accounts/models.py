from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import OrganizationManager


class Organization(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    org_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True)
    logo = models.ImageField(upload_to="organizations/", blank=True, null=True)
    description = models.TextField(blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["org_name"]

    objects = OrganizationManager()

    def __str__(self):
        return self.org_name
