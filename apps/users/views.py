from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.views.generic import CreateView, TemplateView, View
from django.urls import reverse_lazy, reverse
from django.shortcuts import redirect, render
from django.utils.html import format_html
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import HttpResponseRedirect

from .forms import CustomUserCreationForm, CustomAuthenticationForm, ResendVerificationEmailForm
from .services import EmailVerificationService

User = get_user_model()

class CustomLoginView(LoginView):
    form_class = CustomAuthenticationForm
    template_name = "users/login.html"
    
    def form_valid(self, form):
        user = form.get_user()
        if not user.is_email_verified:
            url = reverse("users:resend_verification") + f"?email={user.email}"
            message = format_html(
                "Please verify your email address before logging in. <a href='{}'>Resend verification email</a>",
                url
            )
            messages.error(self.request, message)
            return self.form_invalid(form)
        return super().form_valid(form)

class HelperLogoutView(LogoutView):
    next_page = reverse_lazy("users:login")

class CustomPasswordChangeView(PasswordChangeView):
    template_name = "users/password_change.html"
    success_url = reverse_lazy("jobs:list")

    def form_valid(self, form):
        messages.success(self.request, "Password changed successfully.")
        return super().form_valid(form)

class RegisterView(CreateView):
    form_class = CustomUserCreationForm
    template_name = "users/register.html"
    success_url = reverse_lazy("users:login")
    
    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.is_active = True # User handles auth via is_email_verified check
        self.object.save()
        
        EmailVerificationService.send_verification_email(self.object, self.request)
        messages.success(self.request, "Registration successful. Please check your email to verify your account.")
        return HttpResponseRedirect(self.get_success_url())

class VerifyEmailView(View):
    def get(self, request, token):
        user_id = EmailVerificationService.verify_token(token)
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                if not user.is_email_verified:
                    user.is_email_verified = True
                    user.save()
                    messages.success(request, "Email verified successfully! You can now log in.")
                else:
                    messages.info(request, "Email already verified.")
            except User.DoesNotExist:
                messages.error(request, "Invalid user.")
        else:
            messages.error(request, "Invalid or expired verification link.")
            
        return redirect("users:login")

class ResendVerificationEmailView(View):
    template_name = "users/resend_verification.html"
    form_class = ResendVerificationEmailForm

    def get(self, request):
        email = request.GET.get("email", "")
        form = self.form_class(initial={"email": email})
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        form = self.form_class(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            try:
                user = User.objects.get(email=email)
                if not user.is_email_verified:
                    EmailVerificationService.send_verification_email(user, request)
                    pass
            except User.DoesNotExist:
                # To prevent user enumeration, we show the same success message
                # regardless of whether the account exists
                pass
            
            # Consistently show this message to prevent enumeration
            messages.success(request, "If an account exists with this email and is not verified, a verification link has been sent.")
            return redirect("users:login")
        
        return render(request, self.template_name, {"form": form})

from django.contrib.auth.mixins import LoginRequiredMixin
from .models import CV
from .forms import CVUploadForm

class ProfileView(LoginRequiredMixin, View):
    template_name = "users/profile.html"

    def get(self, request):
        form = CVUploadForm()
        cvs = request.user.cvs.all()
        return render(request, self.template_name, {"form": form, "cvs": cvs})

    def post(self, request):
        form = CVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            cv = form.save(commit=False)
            cv.user = request.user
            cv.save()
            messages.success(request, "CV uploaded successfully.")
            return redirect("users:profile")
        
        cvs = request.user.cvs.all()
        return render(request, self.template_name, {"form": form, "cvs": cvs})

class CVDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        try:
            cv = CV.objects.get(pk=pk, user=request.user)
            cv.delete()
            messages.success(request, "CV deleted successfully.")
        except CV.DoesNotExist:
            messages.error(request, "CV not found.")
        return redirect("users:profile")
