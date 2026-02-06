import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core import mail
from apps.users.services import EmailVerificationService

User = get_user_model()

@pytest.mark.django_db
class TestAuthenticationViews:
    def test_register_view_get(self, client):
        url = reverse("users:register")
        response = client.get(url)
        assert response.status_code == 200
        assert "users/register.html" in [t.name for t in response.templates]

    def test_register_view_post_success(self, client):
        url = reverse("users:register")
        data = {
            "email": "newuser@example.com",
            "password1": "strong_password_123",
            "password2": "strong_password_123"
        }
        response = client.post(url, data)
        # Should redirect to login
        assert response.status_code == 302
        assert response.url == reverse("users:login")
        
        # Check user created
        user = User.objects.get(email="newuser@example.com")
        assert user is not None
        assert not user.is_email_verified # Should be false by default until verified
        
        # Check email sent
        assert len(mail.outbox) == 1
        assert "Verify your email address" in mail.outbox[0].subject

    def test_login_view(self, client):
        user = User.objects.create_user(email="login@example.com", password="password")
        user.is_email_verified = True # Must be verified to login
        user.save()
        
        url = reverse("users:login")
        response = client.post(url, {"username": "login@example.com", "password": "password"})
        assert response.status_code == 302
        assert response.url == reverse("jobs:list")

    def test_login_unverified_blocked(self, client):
        user = User.objects.create_user(email="unverified@example.com", password="password")
        # is_email_verified False by default in our logic? Check model default.
        # Assuming False based on previous context, but let's ensure:
        user.is_email_verified = False
        user.save()
        
        url = reverse("users:login")
        response = client.post(url, {"username": "unverified@example.com", "password": "password"})
        assert response.status_code == 200 # Should reload page with error
        content = response.content.decode()
        assert "Please verify your email address" in content
        # Check that the link includes the email parameter
        assert f"{reverse('users:resend_verification')}?email=unverified@example.com" in content

    def test_email_verification_success(self, client):
        user = User.objects.create_user(email="verify@example.com", password="password")
        token = EmailVerificationService.generate_token(user.id)
        
        url = reverse("users:verify_email", kwargs={"token": token})
        response = client.get(url)
        
        assert response.status_code == 302
        assert response.url == reverse("users:login")
        
        user.refresh_from_db()
        assert user.is_email_verified

    def test_password_change(self, client):
        user = User.objects.create_user(email="change@example.com", password="old_password")
        user.is_email_verified = True
        user.save()
        client.force_login(user)
        
        url = reverse("users:password_change")
        response = client.post(url, {
            "old_password": "old_password",
            "new_password1": "new_password_123",
            "new_password2": "new_password_123",
        })
        
        assert response.status_code == 302
        assert response.url == reverse("jobs:list")
        
        user.refresh_from_db()
        assert user.check_password("new_password_123")

    def test_resend_verification_email(self, client):
        # 1. Test GET request renders template
        url = reverse("users:resend_verification")
        response = client.get(url)
        assert response.status_code == 200
        assert "users/resend_verification.html" in [t.name for t in response.templates]

        # 1b. Test GET request with email parameter prefills form
        response = client.get(url + "?email=test@example.com")
        assert response.status_code == 200
        content = response.content.decode()
        assert 'value="test@example.com"' in content

        # 2. Test POST with unverified user sends email
        user = User.objects.create_user(email="resend@example.com", password="password")
        user.is_email_verified = False
        user.save()
        
        # Clear outbox from creation (if any, though create_user doesn't send it via service automatically unless used via view)
        mail.outbox = []
        
        response = client.post(url, {"email": "resend@example.com"})
        
        # Should redirect to login with success message
        assert response.status_code == 302
        assert response.url == reverse("users:login")
        
        # Check email sent
        assert len(mail.outbox) == 1
        assert "Verify your email address" in mail.outbox[0].subject

        # 3. Test POST with verified user (should not send email, but show success/info)
        user.is_email_verified = True
        user.save()
        mail.outbox = []
        
        response = client.post(url, {"email": "resend@example.com"})
        assert response.status_code == 302
        assert len(mail.outbox) == 0 # Should NOT send email

        # 4. Test POST with non-existent user (should not crash, show success)
        mail.outbox = []
        response = client.post(url, {"email": "nonexistent@example.com"})
        assert response.status_code == 302
        assert len(mail.outbox) == 0
