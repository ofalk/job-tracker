import pytest
from django.contrib.auth import get_user_model
from apps.jobs.models import JobApplication

User = get_user_model()

@pytest.mark.django_db
class TestJobApplicationModel:
    def test_job_defaults(self):
        user = User.objects.create_user(email="jobtest@example.com", password="password")
        job = JobApplication.objects.create(
            user=user,
            url="http://example.com/job",
            company="Acme Corp",
            title="Engineer"
        )
        assert not job.is_applied
        assert job.applied_date is None
        assert not job.is_rejected
        assert str(job) == "Engineer at Acme Corp"

    def test_auto_applied_date(self):
        user = User.objects.create_user(email="jobtest@example.com", password="password")
        job = JobApplication.objects.create(
            user=user,
            url="http://example.com/job",
            company="Acme Corp",
            title="Engineer",
            is_applied=True
        )
        assert job.applied_date is not None
