import os
import mimetypes
from io import BytesIO
from django.core.files.base import File, ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from django.utils.encoding import filepath_to_uri
from .models import StoredFile


@deconstructible
class DatabaseStorage(Storage):
    """
    Custom storage backend that stores files in the database.
    This allows for scalable file storage without filesystem dependencies.
    """

    def _open(self, name, mode='rb'):
        """
        Retrieve a file from the database.
        """
        try:
            stored_file = StoredFile.objects.get(name=name)
            return ContentFile(stored_file.content)
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(f"File not found: {name}")

    def _save(self, name, content):
        """
        Save a file to the database.
        """
        # Read the file content
        if hasattr(content, 'read'):
            file_content = content.read()
        else:
            file_content = content

        # Determine content type
        content_type, _ = mimetypes.guess_type(name)
        if not content_type:
            content_type = 'application/octet-stream'

        # Get file size
        if isinstance(file_content, bytes):
            size = len(file_content)
        else:
            size = len(file_content.encode())

        # Check if file already exists and update or create
        stored_file, created = StoredFile.objects.update_or_create(
            name=name,
            defaults={
                'content': file_content,
                'size': size,
                'content_type': content_type,
            }
        )

        return name

    def delete(self, name):
        """
        Delete a file from the database.
        """
        try:
            stored_file = StoredFile.objects.get(name=name)
            stored_file.delete()
        except StoredFile.DoesNotExist:
            pass

    def exists(self, name):
        """
        Check if a file exists in the database.
        """
        return StoredFile.objects.filter(name=name).exists()

    def size(self, name):
        """
        Return the size of a file.
        """
        try:
            stored_file = StoredFile.objects.get(name=name)
            return stored_file.size
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(f"File not found: {name}")

    def url(self, name):
        """
        Return the URL for accessing the file.
        """
        if name is None:
            return name
        return filepath_to_uri(f'/media/{name}')

    def get_available_name(self, name, max_length=None):
        """
        Return a filename that's free on the target storage system.
        """
        dir_name, file_name = os.path.split(name)
        file_root, file_ext = os.path.splitext(file_name)
        
        # If file doesn't exist, return the original name
        if not self.exists(name):
            return name
        
        # Otherwise, append a number to make it unique
        count = 1
        while self.exists(name):
            name = os.path.join(dir_name, f"{file_root}_{count}{file_ext}")
            count += 1
            if max_length and len(name) > max_length:
                raise ValueError(f"Filename too long: {name}")
        
        return name

    def get_created_time(self, name):
        """
        Return the creation time of a file.
        """
        try:
            stored_file = StoredFile.objects.get(name=name)
            return stored_file.created_at
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(f"File not found: {name}")

    def get_modified_time(self, name):
        """
        Return the last modified time of a file.
        """
        try:
            stored_file = StoredFile.objects.get(name=name)
            return stored_file.updated_at
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(f"File not found: {name}")

    def listdir(self, path):
        """
        List the contents of the specified path.
        """
        # Get all files that start with the path
        files = StoredFile.objects.filter(name__startswith=path)
        
        directories = set()
        file_names = []
        
        for stored_file in files:
            # Remove the path prefix
            relative_name = stored_file.name[len(path):].lstrip('/')
            
            # Check if this is a file in a subdirectory
            if '/' in relative_name:
                # It's in a subdirectory, add the directory name
                dir_name = relative_name.split('/')[0]
                directories.add(dir_name)
            else:
                # It's a file in this directory
                file_names.append(relative_name)
        
        return list(directories), file_names
