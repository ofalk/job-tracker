import os
from django.core.management.base import BaseCommand
from django.conf import settings
from apps.core.models import StoredFile
from apps.core.storage import DatabaseStorage


class Command(BaseCommand):
    help = 'Migrate existing media files from filesystem to database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be migrated without actually migrating',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No files will be migrated'))
        
        media_root = settings.MEDIA_ROOT
        
        if not os.path.exists(media_root):
            self.stdout.write(self.style.WARNING(f'Media directory does not exist: {media_root}'))
            return
        
        migrated_count = 0
        error_count = 0
        skipped_count = 0
        
        # Walk through all files in media directory
        for root, dirs, files in os.walk(media_root):
            for filename in files:
                file_path = os.path.join(root, filename)
                
                # Get relative path from media root
                relative_path = os.path.relpath(file_path, media_root)
                
                # Check if file already exists in database
                if StoredFile.objects.filter(name=relative_path).exists():
                    self.stdout.write(
                        self.style.WARNING(f'Skipping (already in DB): {relative_path}')
                    )
                    skipped_count += 1
                    continue
                
                try:
                    if not dry_run:
                        # Read file content
                        with open(file_path, 'rb') as f:
                            content = f.read()
                        
                        # Determine content type
                        import mimetypes
                        content_type, _ = mimetypes.guess_type(filename)
                        if not content_type:
                            content_type = 'application/octet-stream'
                        
                        # Create StoredFile entry
                        StoredFile.objects.create(
                            name=relative_path,
                            content=content,
                            size=len(content),
                            content_type=content_type,
                        )
                        
                        self.stdout.write(
                            self.style.SUCCESS(f'Migrated: {relative_path} ({len(content)} bytes)')
                        )
                    else:
                        file_size = os.path.getsize(file_path)
                        self.stdout.write(
                            self.style.SUCCESS(f'Would migrate: {relative_path} ({file_size} bytes)')
                        )
                    
                    migrated_count += 1
                    
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error migrating {relative_path}: {str(e)}')
                    )
                    error_count += 1
        
        # Summary
        self.stdout.write('\n' + '='*60)
        if dry_run:
            self.stdout.write(self.style.SUCCESS(f'Would migrate: {migrated_count} files'))
        else:
            self.stdout.write(self.style.SUCCESS(f'Successfully migrated: {migrated_count} files'))
        self.stdout.write(self.style.WARNING(f'Skipped (already in DB): {skipped_count} files'))
        if error_count > 0:
            self.stdout.write(self.style.ERROR(f'Errors: {error_count} files'))
        
        if not dry_run and migrated_count > 0:
            self.stdout.write('\n' + self.style.WARNING(
                'Files have been migrated to the database. '
                'You can now safely delete the files from the media directory if desired.'
            ))
