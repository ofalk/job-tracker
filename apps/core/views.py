from django.shortcuts import redirect
from django.views.generic import TemplateView
from django.views import View
from django.http import HttpResponse, Http404
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import StoredFile

class HomeView(TemplateView):
    template_name = "core/home.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("jobs:list")
        return super().dispatch(request, *args, **kwargs)


class ServeFileView(LoginRequiredMixin, View):
    """
    Serve files from the database.
    Requires authentication to prevent unauthorized access.
    """
    
    def get(self, request, path):
        try:
            stored_file = StoredFile.objects.get(name=path)
            
            # Create HTTP response with file content
            response = HttpResponse(
                stored_file.content,
                content_type=stored_file.content_type
            )
            
            # Add content-disposition header for downloads
            filename = path.split('/')[-1]
            response['Content-Disposition'] = f'inline; filename="{filename}"'
            response['Content-Length'] = stored_file.size
            
            return response
            
        except StoredFile.DoesNotExist:
            raise Http404("File not found")

