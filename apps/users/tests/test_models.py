import pytest
from django.contrib.auth import get_user_model

User = get_user_model()

@pytest.mark.django_db
class TestUserModel:
    def test_create_user(self):
        user = User.objects.create_user(email="test@example.com", password="password123")
        assert user.email == "test@example.com"
        assert user.check_password("password123")
        assert not user.is_staff
        assert not user.is_superuser
        # By default our create_user might set is_active=True but we rely on verify
        assert user.is_active

    def test_create_superuser(self):
        user = User.objects.create_superuser(email="admin@example.com", password="password123")
        assert user.is_staff
        assert user.is_superuser
        assert user.is_active

    def test_string_representation(self):
        user = User.objects.create_user(email="test@example.com", password="password123")
        assert str(user) == "test@example.com"
