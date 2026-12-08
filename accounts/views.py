from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import SignupForm


def signup(request):
    if request.user.is_authenticated:
        return redirect("events:dashboard")

    if request.method == "POST":
        form = SignupForm(request.POST, request.FILES)
        if form.is_valid():
            organization = form.save()
            login(request, organization)
            messages.success(
                request, "Welcome! Your organization account is ready."
            )
            return redirect("events:dashboard")
    else:
        form = SignupForm()

    return render(
        request,
        "form_page.html",
        {
            "title": "Create your organization account",
            "submit_label": "Sign up",
            "form": form,
        },
    )
