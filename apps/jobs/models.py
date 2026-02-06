from django.db import models
from django.conf import settings
from django.utils import timezone

class JobApplication(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications")
    url = models.URLField(max_length=500, # Allow long URLs
        help_text="URL to the job description"
    )
    company = models.CharField(max_length=255, help_text="Company Name")
    title = models.CharField(max_length=255, help_text="Job Title")
    salary_indication = models.CharField(max_length=255, blank=True, null=True, help_text="Salary Metadata")
    location = models.CharField(max_length=255, blank=True, null=True, help_text="Location")
    
    # Status
    is_applied = models.BooleanField(default=False, verbose_name="Applied")
    applied_date = models.DateField(blank=True, null=True, verbose_name="Applied on")
    
    is_rejected = models.BooleanField(default=False, verbose_name="Rejected")
    
    comments = models.TextField(blank=True, verbose_name="Comments/Notes")
    
    # Extra Metadata
    company_logo = models.URLField(max_length=500, blank=True, null=True, help_text="Company Logo URL")
    linkedin_url = models.URLField(max_length=500, blank=True, null=True, help_text="LinkedIn URL")
    twitter_url = models.URLField(max_length=500, blank=True, null=True, help_text="Twitter/X URL")
    
    description = models.TextField(blank=True, null=True, help_text="Job Description")
    requirements = models.TextField(blank=True, null=True, help_text="Key Requirements/Expectations")
    skills = models.TextField(blank=True, null=True, help_text="Comma-separated list of skills")
    is_remote = models.BooleanField(default=False, verbose_name="Remote")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def save(self, *args, **kwargs):
        if self.is_applied and not self.applied_date:
            self.applied_date = timezone.now().date()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} at {self.company}"

    class Meta:
        ordering = ["-updated_at"]
