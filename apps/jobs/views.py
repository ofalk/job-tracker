from django.views.generic import (
    ListView,
    CreateView,
    UpdateView,
    DeleteView,
    View,
    FormView,
)
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.contrib import messages
from asgiref.sync import async_to_sync
from .models import JobApplication
from .forms import JobApplicationForm, CSVImportForm
from .services import JobParser
from .compare import extract_text_from_cv, compare_job_to_cv
from apps.users.models import CV
from .importers import CSVImporter


class JobListView(LoginRequiredMixin, ListView):
    model = JobApplication
    template_name = "jobs/job_list.html"
    context_object_name = "jobs"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().filter(user=self.request.user)
        status = self.request.GET.get("status")
        return filter_jobs(queryset, status)


def filter_jobs(queryset, status):
    if status == "applied":
        queryset = queryset.filter(is_applied=True)
    elif status == "todo":
        queryset = queryset.filter(is_applied=False)
    elif status == "rejected":
        queryset = queryset.filter(is_rejected=True)
    elif status == "overdue":
        from django.utils import timezone
        from datetime import timedelta

        threshold = timezone.now().date() - timedelta(days=14)
        queryset = queryset.filter(
            is_applied=True, is_rejected=False, applied_date__lt=threshold
        )
    return queryset

    def get_template_names(self):
        if self.request.htmx:
            return ["jobs/partials/job_list_rows.html"]
        return ["jobs/job_list.html"]


class JobCreateView(LoginRequiredMixin, CreateView):
    model = JobApplication
    form_class = JobApplicationForm
    template_name = "jobs/job_form.html"
    success_url = reverse_lazy("jobs:list")

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class JobUpdateView(LoginRequiredMixin, UpdateView):
    model = JobApplication
    form_class = JobApplicationForm
    template_name = "jobs/job_form.html"
    success_url = reverse_lazy("jobs:list")

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)


class JobDeleteView(LoginRequiredMixin, DeleteView):
    model = JobApplication
    success_url = reverse_lazy("jobs:list")

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)


from django.core.cache import cache
import threading
import uuid
import time
from asgiref.sync import async_to_sync


class ParseUrlView(LoginRequiredMixin, View):
    def get(self, request):
        url = request.GET.get("url")
        if not url:
            return HttpResponse("")

        task_id = str(uuid.uuid4())

        # Initial status
        status_msg = "Step 1/3: Starting background parser..."
        cache.set(
            f"parse_progress_{task_id}", {"status": status_msg, "complete": False}, 300
        )

        # Start the parser in a background thread
        thread = threading.Thread(
            target=self._run_parser, args=(url, task_id, request.user)
        )
        thread.daemon = True
        thread.start()

        # Return initial status with a poll trigger
        poll_url = f"/jobs/parse-status/{task_id}/"

        # Pre-render the waiting state
        from .forms import JobApplicationForm

        initial_form = JobApplicationForm(initial={"url": url})
        metadata_html = render_to_string(
            "jobs/partials/job_metadata_fields.html",
            {"form": initial_form},
            request=request,
        )

        return HttpResponse(f"""
            <div id="url-status" hx-swap-oob="true" class="form-text text-primary" 
                 hx-get="{poll_url}" hx-trigger="load delay:500ms" hx-swap="none">
                <span class="spinner-border spinner-border-sm me-2" role="status"></span>{status_msg}
            </div>
            <div id="job-metadata">
                <div class="alert alert-info py-2">Auto-filling details... please wait.</div>
                {metadata_html}
            </div>
        """)

    def _run_parser(self, url, task_id, user):
        parser = JobParser()

        from asgiref.sync import sync_to_async

        async def progress_callback(msg):
            await sync_to_async(cache.set)(
                f"parse_progress_{task_id}", {"status": msg, "complete": False}, 300
            )

        try:
            # We need to run the async parse in a sync-friendly way
            data = async_to_sync(parser.parse)(url, progress_callback)
            cache.set(
                f"parse_progress_{task_id}",
                {"status": "Complete", "complete": True, "data": data, "url": url},
                300,
            )
        except Exception as e:
            cache.set(
                f"parse_progress_{task_id}",
                {"status": f"Error: {str(e)}", "complete": True, "error": str(e)},
                300,
            )


class ParseStatusView(LoginRequiredMixin, View):
    def get(self, request, task_id):
        progress = cache.get(f"parse_progress_{task_id}")

        if not progress:
            return HttpResponse("")

        if not progress.get("complete"):
            # Still working, return current status and trigger another poll
            status_msg = progress.get("status", "Processing...")
            poll_url = f"/jobs/parse-status/{task_id}/"
            return HttpResponse(f"""
                <div id="url-status" hx-swap-oob="true" class="form-text text-primary" 
                     hx-get="{poll_url}" hx-trigger="load delay:1s" hx-swap="none">
                    <span class="spinner-border spinner-border-sm me-2" role="status"></span>{status_msg}
                </div>
            """)

        # Task complete!
        error_message = progress.get("error")
        data = progress.get("data", {})
        url = progress.get("url", "")

        initial = {
            "company": data.get("company", ""),
            "title": data.get("title", ""),
            "salary_indication": data.get("salary_indication", ""),
            "location": data.get("location", ""),
            "description": data.get("description", ""),
            "requirements": data.get("requirements", ""),
            "skills": data.get("skills", ""),
            "is_remote": data.get("is_remote", False),
            "created_at": data.get("created_at", ""),
            "url": url,
        }
        from .forms import JobApplicationForm

        form = JobApplicationForm(initial=initial)

        final_html = render_to_string(
            "jobs/partials/job_metadata_fields.html",
            {"data": data, "form": form, "error": error_message},
            request=request,
        )

        status_text = (
            "Parsing complete. Fields populated."
            if not error_message
            else f"Parsing failed: {error_message}"
        )

        return HttpResponse(f"""
            <div id="url-status" hx-swap-oob="true" class="form-text">{status_text} <span class="ms-2"><a href="#" onclick="this.parentElement.parentElement.innerHTML='Paste the job link to auto-fill details (where possible).'">Reset</a></span></div>
            <div id="job-metadata" hx-swap-oob="true">{final_html}</div>
        """)


class JobImportView(LoginRequiredMixin, FormView):
    template_name = "jobs/import_applications.html"
    form_class = CSVImportForm
    success_url = reverse_lazy("jobs:list")

    def form_valid(self, form):
        fetch_metadata = form.cleaned_data.get("fetch_metadata", False)
        importer = CSVImporter(self.request.user, fetch_metadata=fetch_metadata)

        try:
            # Run the async import synchronously
            # Note: For large files with metadata fetching, this might time out.
            # Ideally this should be a background task (Celery/Huey).
            stats = async_to_sync(importer.import_from_file)(
                self.request.FILES["csv_file"]
            )

            message = f"Import complete: {stats['created']} created, {stats['updated']} updated, {stats['skipped']} skipped."

            if stats["errors"] > 0:
                message += f" {stats['errors']} errors encountered."
                messages.warning(self.request, message)
                for detail in stats["details"][:10]:  # Limit details in message
                    messages.error(self.request, detail)
                if len(stats["details"]) > 10:
                    messages.error(
                        self.request,
                        f"...and {len(stats['details']) - 10} more errors.",
                    )
            else:
                messages.success(self.request, message)

        except Exception as e:
            messages.error(self.request, f"Import failed: {str(e)}")

        return super().form_valid(form)


class JobBulkDeleteView(LoginRequiredMixin, View):
    def post(self, request):
        select_all_pages = request.POST.get("select_all_pages") == "true"

        if select_all_pages:
            # Delete all matching the current filter
            queryset = JobApplication.objects.filter(user=request.user)
            status = request.POST.get("status")
            jobs_to_delete = filter_jobs(queryset, status)
            count = jobs_to_delete.count()
            deleted_count, _ = jobs_to_delete.delete()
            msg = f"Successfully deleted all {deleted_count} application(s)."
        else:
            # Delete specific IDs
            job_ids = request.POST.getlist("job_ids")
            if job_ids:
                jobs_to_delete = JobApplication.objects.filter(
                    id__in=job_ids, user=request.user
                )
                deleted_count, _ = jobs_to_delete.delete()
                msg = f"Successfully deleted {deleted_count} application(s)."
            else:
                deleted_count = 0
                msg = "No applications selected for deletion."

        if deleted_count > 0:
            messages.success(request, msg)
        else:
            if select_all_pages:
                messages.info(request, "No applications found to delete.")
            else:
                messages.warning(request, msg)

        return redirect("jobs:list")


class JobCompareView(LoginRequiredMixin, View):
    template_name = "jobs/job_compare.html"

    def get(self, request, pk):
        job = get_object_or_404(JobApplication, pk=pk, user=request.user)
        cvs = request.user.cvs.all()
        selected_cv_id = request.GET.get("cv_id")

        context = {
            "job": job,
            "cvs": cvs,
            "selected_cv_id": int(selected_cv_id) if selected_cv_id else None,
            "comparison": None,
        }
        return render(request, self.template_name, context)

    def post(self, request, pk):
        job = get_object_or_404(JobApplication, pk=pk, user=request.user)
        cvs = request.user.cvs.all()
        selected_cv_id = request.POST.get("cv_id")

        comparison = None
        if not selected_cv_id:
            messages.error(request, "Please select a CV to compare.")
        else:
            try:
                cv = CV.objects.get(pk=selected_cv_id, user=request.user)
                cv_text = extract_text_from_cv(cv.file)
                if not cv_text.strip():
                    raise ValueError("Selected CV contains no readable text.")
                comparison = compare_job_to_cv(job, cv_text)
            except CV.DoesNotExist:
                messages.error(request, "Selected CV was not found.")
            except Exception as exc:
                messages.error(request, f"Comparison failed: {exc}")

        context = {
            "job": job,
            "cvs": cvs,
            "selected_cv_id": int(selected_cv_id) if selected_cv_id else None,
            "comparison": comparison,
        }
        return render(request, self.template_name, context)
