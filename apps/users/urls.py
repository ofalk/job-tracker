from django.urls import path
from .views import RegisterView, CustomLoginView, VerifyEmailView, HelperLogoutView, CustomPasswordChangeView, ResendVerificationEmailView, ProfileView, CVDeleteView

app_name = "users"

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", CustomLoginView.as_view(), name="login"),
    path("logout/", HelperLogoutView.as_view(), name="logout"),
    path("verify/<path:token>/", VerifyEmailView.as_view(), name="verify_email"),
    path("resend-verification/", ResendVerificationEmailView.as_view(), name="resend_verification"),
    path("password_change/", CustomPasswordChangeView.as_view(), name="password_change"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("cv/<int:pk>/delete/", CVDeleteView.as_view(), name="delete_cv"),
]
