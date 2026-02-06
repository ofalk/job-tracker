from django import forms
from .models import JobApplication


class JobApplicationForm(forms.ModelForm):
    class Meta:
        model = JobApplication
        fields = [
            "url",
            "company",
            "title",
            "salary_indication",
            "location",
            "is_remote",
            "description",
            "requirements",
            "skills",
            "company_logo",
            "linkedin_url",
            "twitter_url",
            "is_applied",
            "is_rejected",
            "comments",
        ]
        widgets = {
            "url": forms.URLInput(
                attrs={
                    "class": "form-control",
                    "hx-get": "/jobs/parse-url/",
                    "hx-trigger": "change",
                    "hx-target": "#job-metadata",
                    "hx-swap": "innerHTML",
                    "hx-indicator": "#url-spinner",
                }
            ),
            "company": forms.TextInput(attrs={"class": "form-control"}),
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "salary_indication": forms.TextInput(attrs={"class": "form-control"}),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "requirements": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "skills": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Python, Django, React...",
                }
            ),
            "company_logo": forms.URLInput(attrs={"class": "form-control"}),
            "linkedin_url": forms.URLInput(attrs={"class": "form-control"}),
            "twitter_url": forms.URLInput(attrs={"class": "form-control"}),
            "comments": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_applied": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_rejected": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_remote": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class CSVImportForm(forms.Form):
    csv_file = forms.FileField(
        label="Select CSV file",
        help_text="Upload a .csv file exported from your spreadsheet.",
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".csv"}),
    )
    fetch_metadata = forms.BooleanField(
        required=False,
        label="Automatically fetch logos and social links",
        help_text="This will visit each URL to extract metadata. Processing will take significantly longer.",
        initial=True,
    )
