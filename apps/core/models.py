from django.db import models


class StoredFile(models.Model):
    """Model to store file content in the database."""
    
    name = models.CharField(max_length=500, unique=True, db_index=True)
    content = models.BinaryField()
    size = models.IntegerField()
    content_type = models.CharField(max_length=100, default='application/octet-stream')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name
