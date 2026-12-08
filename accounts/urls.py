from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm

app_name = "accounts"

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path(
        "login/",
        LoginView.as_view(
            authentication_form=LoginForm,
            template_name="form_page.html",
            redirect_authenticated_user=True,
            extra_context={"title": "Log in", "submit_label": "Log in"},
        ),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
]
