from io import BytesIO
from django.test import TestCase
from django.core.files.base import ContentFile
from apps.core.storage import DatabaseStorage
from apps.core.models import StoredFile


class DatabaseStorageTest(TestCase):
    """Test the DatabaseStorage backend."""

    def setUp(self):
        self.storage = DatabaseStorage()

    def test_save_and_open_file(self):
        """Test saving and opening a file."""
        content = b"Test file content"
        name = "test_files/test.txt"
        
        # Save the file
        saved_name = self.storage.save(name, ContentFile(content))
        self.assertEqual(saved_name, name)
        
        # Verify it exists
        self.assertTrue(self.storage.exists(name))
        
        # Open and read the file
        file_obj = self.storage.open(name)
        read_content = file_obj.read()
        self.assertEqual(read_content, content)

    def test_file_size(self):
        """Test getting file size."""
        content = b"Test content with some length"
        name = "test_files/size_test.txt"
        
        self.storage.save(name, ContentFile(content))
        size = self.storage.size(name)
        self.assertEqual(size, len(content))

    def test_delete_file(self):
        """Test deleting a file."""
        content = b"File to delete"
        name = "test_files/delete_me.txt"
        
        self.storage.save(name, ContentFile(content))
        self.assertTrue(self.storage.exists(name))
        
        self.storage.delete(name)
        self.assertFalse(self.storage.exists(name))

    def test_url_generation(self):
        """Test URL generation for files."""
        name = "test_files/url_test.txt"
        url = self.storage.url(name)
        self.assertEqual(url, f"/media/{name}")

    def test_duplicate_filename_handling(self):
        """Test that duplicate filenames are handled correctly."""
        content1 = b"First file"
        content2 = b"Second file"
        name = "test_files/duplicate.txt"
        
        # Save first file
        saved_name1 = self.storage.save(name, ContentFile(content1))
        self.assertEqual(saved_name1, name)
        
        # Save second file with same name
        saved_name2 = self.storage.save(name, ContentFile(content2))
        self.assertNotEqual(saved_name2, name)
        self.assertTrue(saved_name2.startswith("test_files/duplicate_"))
        
        # Both files should exist
        self.assertTrue(self.storage.exists(saved_name1))
        self.assertTrue(self.storage.exists(saved_name2))

    def test_content_type_detection(self):
        """Test that content type is correctly detected."""
        content = b"PDF content"
        name = "test_files/document.pdf"
        
        self.storage.save(name, ContentFile(content))
        
        stored_file = StoredFile.objects.get(name=name)
        self.assertEqual(stored_file.content_type, "application/pdf")

    def test_timestamps(self):
        """Test that created_at and updated_at timestamps are set."""
        content = b"Timestamped file"
        name = "test_files/timestamps.txt"
        
        self.storage.save(name, ContentFile(content))
        
        stored_file = StoredFile.objects.get(name=name)
        self.assertIsNotNone(stored_file.created_at)
        self.assertIsNotNone(stored_file.updated_at)

    def test_nonexistent_file_operations(self):
        """Test operations on non-existent files."""
        name = "test_files/nonexistent.txt"
        
        # Should not exist
        self.assertFalse(self.storage.exists(name))
        
        # Opening should raise FileNotFoundError
        with self.assertRaises(FileNotFoundError):
            self.storage.open(name)
        
        # Getting size should raise FileNotFoundError
        with self.assertRaises(FileNotFoundError):
            self.storage.size(name)
        
        # Deleting non-existent file should not raise error
        self.storage.delete(name)  # Should pass silently
