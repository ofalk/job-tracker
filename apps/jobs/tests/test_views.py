import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.jobs.models import JobApplication

User = get_user_model()

@pytest.mark.django_db
class TestJobViews:
    @pytest.fixture
    def user(self):
        user = User.objects.create_user(email="jobview@example.com", password="password")
        user.is_email_verified = True
        user.save()
        return user

    @pytest.fixture
    def client_logged_in(self, client, user):
        client.force_login(user)
        return client

    def test_job_list_login_required(self, client):
        url = reverse("jobs:list")
        response = client.get(url)
        assert response.status_code == 302
        assert reverse("users:login") in response.url

    def test_job_list_shows_only_own_jobs(self, client_logged_in, user):
        other_user = User.objects.create_user(email="other@example.com", password="password")
        
        my_job = JobApplication.objects.create(user=user, company="My Company", title="Dev", url="http://example.com/1")
        other_job = JobApplication.objects.create(user=other_user, company="Other Company", title="Dev", url="http://example.com/2")
        
        url = reverse("jobs:list")
        response = client_logged_in.get(url)
        
        assert response.status_code == 200
        assert my_job in response.context["object_list"]
        assert other_job not in response.context["object_list"]

    def test_job_create(self, client_logged_in, user):
        url = reverse("jobs:create")
        data = {
            "url": "http://example.com/new",
            "company": "New Corp",
            "title": "New Job",
        }
        response = client_logged_in.post(url, data)
        assert response.status_code == 302 # Success redirect
        
        assert JobApplication.objects.filter(user=user, company="New Corp").exists()

    def test_job_update_own(self, client_logged_in, user):
        job = JobApplication.objects.create(user=user, company="My Company", title="Dev", url="http://example.com/1")
        url = reverse("jobs:update", kwargs={"pk": job.pk})
        
        response = client_logged_in.post(url, {
            "url": job.url,
            "company": "Updated Company",
            "title": job.title,
        })
        assert response.status_code == 302
        
        job.refresh_from_db()
        assert job.company == "Updated Company"

    def test_job_update_other_forbidden(self, client_logged_in):
        other_user = User.objects.create_user(email="other@example.com", password="password")
        other_job = JobApplication.objects.create(user=other_user, company="Other Company", title="Dev", url="http://example.com/2")
        
        url = reverse("jobs:update", kwargs={"pk": other_job.pk})
        response = client_logged_in.get(url)
        
        # Depending on implementation, this returns 404 (queryset filtering) or 403.
        # Standard ListView/UpdateView with get_queryset filtered by user usually returns 404 for objects not in queryset.
        # Standard ListView/UpdateView with get_queryset filtered by user usually returns 404 for objects not in queryset.
        assert response.status_code == 404

    def test_bulk_delete(self, client_logged_in, user):
        job1 = JobApplication.objects.create(user=user, company="Company 1", title="Dev", url="http://example.com/1")
        job2 = JobApplication.objects.create(user=user, company="Company 2", title="Dev", url="http://example.com/2")
        job3 = JobApplication.objects.create(user=user, company="Company 3", title="Dev", url="http://example.com/3")
        
        # Another user's job
        other_user = User.objects.create_user(email="other2@example.com", password="password")
        other_job = JobApplication.objects.create(user=other_user, company="Other", title="Dev", url="http://example.com/4")
        
        url = reverse("jobs:bulk_delete")
        data = {
            "job_ids": [job1.pk, job2.pk, other_job.pk] # Try to delete own jobs and someone else's
        }
        
        response = client_logged_in.post(url, data)
        assert response.status_code == 302
        
        assert not JobApplication.objects.filter(pk=job1.pk).exists()
        assert not JobApplication.objects.filter(pk=job2.pk).exists()
        assert JobApplication.objects.filter(pk=job3.pk).exists() # Should remain
        assert JobApplication.objects.filter(pk=job3.pk).exists() # Should remain
        assert JobApplication.objects.filter(pk=other_job.pk).exists() # Should remain (security check) 

    def test_bulk_delete_all_pages(self, client_logged_in, user):
        # Create 3 jobs for user: 2 'applied', 1 'todo'
        JobApplication.objects.create(user=user, company="C1", title="D1", is_applied=True)
        JobApplication.objects.create(user=user, company="C2", title="D2", is_applied=True)
        job_todo = JobApplication.objects.create(user=user, company="C3", title="D3", is_applied=False)
        
        url = reverse("jobs:bulk_delete")
        
        # Simulate selecting all pages with status='applied'
        data = {
            "select_all_pages": "true",
            "status": "applied"
        }
        
        response = client_logged_in.post(url, data)
        assert response.status_code == 302
        
        # Should delete the 2 applied jobs, keep the todo job
        assert JobApplication.objects.filter(user=user, is_applied=True).count() == 0
        assert JobApplication.objects.filter(user=user, is_applied=False).count() == 1
        assert JobApplication.objects.filter(pk=job_todo.pk).exists() 
