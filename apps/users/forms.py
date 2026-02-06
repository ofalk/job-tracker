from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import get_user_model

User = get_user_model()

class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})

class CustomAuthenticationForm(AuthenticationForm):
    pass

class ResendVerificationEmailForm(forms.Form):
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "Enter your email address"})
    )

from .models import CV

class CVUploadForm(forms.ModelForm):
    class Meta:
        model = CV
        fields = ["file"]
        widgets = {
            "file": forms.FileInput(attrs={"class": "form-control"})
        }
