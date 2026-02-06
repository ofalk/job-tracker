from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _
from libravatar import libravatar_url
from .managers import CustomUserManager

class CustomUser(AbstractUser):
    username = None
    email = models.EmailField(_('email address'), unique=True)
    
    # Email verification fields
    is_email_verified = models.BooleanField(default=False)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email

    def get_avatar_url(self, size=80):
        """Return the Libravatar URL for the user's email."""
        if self.email:
             return libravatar_url(email=self.email, size=size, default="mm")
        return libravatar_url(email="", size=size, default="mm")

class CV(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="cvs")
    file = models.FileField(upload_to="cvs/")
    filename = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.filename and self.file:
            self.filename = self.file.name
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.filename} ({self.created_at.strftime('%Y-%m-%d')})"

    class Meta:
        ordering = ["-created_at"]
