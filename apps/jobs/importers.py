import csv
import io
from datetime import datetime
from django.utils import timezone
from asgiref.sync import sync_to_async
from .models import JobApplication
from .services import JobParser

class CSVImporter:
    """
    Handles importing JobApplications from a CSV file.
    Expected headers based on 'Bewerbungen - Sheet1.csv':
    Company, Title, Applied, Date, Response, Salary indication, Location, URL, URL 2
    """
    
    MAPPING = {
        'Company': 'company',
        'Title': 'title',
        'Applied': 'is_applied',
        'Date': 'applied_date',
        'Response': 'is_rejected',
        'Salary indication': 'salary_indication',
        'Location': 'location',
        'URL': 'url',
    }
    
    # Indicators in the Response column that mean rejection
    REJECTION_INDICATORS = [
        '👎',           # Thumbs down emoji
        'rejected',     # Text variations
        'rejection',
        'no',
        'declined',
        'closed',
        'expired',
    ]

    def __init__(self, user, fetch_metadata=False):
        self.user = user
        self.fetch_metadata = fetch_metadata
        self.parser = JobParser() if fetch_metadata else None
        self.stats = {
            'created': 0,
            'skipped': 0,
            'errors': 0,
            'updated': 0,
            'details': []
        }

    async def import_from_file(self, file_data):
        # Read the file content (expecting string or text-mode file)
        # If it's bytes, decode it
        if isinstance(file_data, bytes):
            content = file_data.decode('utf-8')
        elif hasattr(file_data, 'read'):
            content = file_data.read()
            if isinstance(content, bytes):
                content = content.decode('utf-8')
        else:
            content = str(file_data)

        reader = csv.DictReader(io.StringIO(content))
        
        # Convert reader to list to iterate async cleanly (though not strictly necessary)
        rows = list(reader)
        
        for i, row in enumerate(rows):
            try:
                await self._import_row(row, i + 1)
            except Exception as e:
                self.stats['errors'] += 1
                self.stats['details'].append(f"Error in row {i + 1}: {str(e)}")
        
        return self.stats

    async def _import_row(self, row, line_num):
        # Extract data based on mapping
        data = {}
        for csv_header, model_field in self.MAPPING.items():
            val = row.get(csv_header, '').strip()
            
            if model_field == 'is_applied':
                # Convert 'y'/'n' or similar to boolean
                data[model_field] = val.lower() in ['y', 'yes', 'true', '1']
            elif model_field == 'is_rejected':
                # Check if the response value indicates rejection
                if val:
                    # Check against rejection indicators (case-insensitive)
                    val_lower = val.lower()
                    data[model_field] = any(
                        indicator.lower() in val_lower 
                        for indicator in self.REJECTION_INDICATORS
                    )
                else:
                    data[model_field] = False
            elif model_field == 'applied_date':
                if val:
                    try:
                        # Attempt common date formats
                        for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%m/%d/%Y'):
                            try:
                                data[model_field] = datetime.strptime(val, fmt).date()
                                break
                            except ValueError:
                                continue
                    except Exception:
                        data[model_field] = None
                else:
                    data[model_field] = None
            else:
                data[model_field] = val

        # Basic validation
        if not data.get('company') or not data.get('title'):
            self.stats['skipped'] += 1
            self.stats['details'].append(f"Skipped row {line_num}: Missing Company or Title.")
            return

        # Use URL or Company+Title for duplicate detection
        url = data.get('url')
        company = data.get('company')
        title = data.get('title')

        # Check if already exists for this user
        # Using sync_to_async for ORM checks until we are sure about async ORM support fully
        # (Though JobApplication.objects.filter(...).aexists() exists in newer Django)
        existing_obj = None
        
        # Try to find by URL first
        if url:
            try:
                existing_obj = await JobApplication.objects.filter(user=self.user, url=url).afirst()
            except AttributeError:
                # Fallback for older Django if afirst missing
                existing_obj = await sync_to_async(JobApplication.objects.filter(user=self.user, url=url).first)()
        
        # If not found by URL, try Company + Title
        if not existing_obj:
            try:
                existing_obj = await JobApplication.objects.filter(user=self.user, company=company, title=title).afirst()
            except AttributeError:
                existing_obj = await sync_to_async(JobApplication.objects.filter(user=self.user, company=company, title=title).first)()

        if existing_obj:
            if self.fetch_metadata and url:
                # Refresh metadata logic
                updated = await self._update_metadata(existing_obj, url)
                if updated:
                    self.stats['updated'] += 1
                    # self.stats['details'].append(f"Updated metadata for duplicates: {title}")
                else:
                    self.stats['skipped'] += 1
            else:
                self.stats['skipped'] += 1
            return

        # Fetch metadata for NEW items if enabled
        if self.fetch_metadata and url:
            try:
                # We can't await inside the dict creation easily, so fetch first
                # print(f"Fetching metadata for new item: {url}")
                metadata = await self.parser.parse(url)
                
                # Merge metadata into data if data is missing fields
                # Mapping from parser keys to model keys
                # Parser keys: title, company, location, salary_indication, company_logo, linkedin_url, twitter_url
                for key in ['company_logo', 'linkedin_url', 'twitter_url', 'salary_indication', 'location']:
                    if metadata.get(key) and not data.get(key):
                        data[key] = metadata[key]
                
            except Exception as e:
                # Log but proceed with creation
                print(f"Metadata fetch failed for {url}: {e}")

        # Create the application
        # await JobApplication.objects.acreate(...)
        try:
            await JobApplication.objects.acreate(user=self.user, **data)
        except AttributeError:
            await sync_to_async(JobApplication.objects.create)(user=self.user, **data)
            
        self.stats['created'] += 1

    async def _update_metadata(self, obj, url):
        """
        Updates metadata for an existing object if fields are missing.
        Returns True if anything was updated.
        """
        needs_update = False
        
        # Check if we are missing any key metadata
        missing_fields = []
        for field in ['company_logo', 'linkedin_url', 'twitter_url', 'salary_indication', 'location']:
            val = getattr(obj, field)
            if not val: # If empty/None
                missing_fields.append(field)
        
        if not missing_fields:
            return False
            
        try:
            # print(f"Updating metadata for existing: {url}, missing: {missing_fields}")
            metadata = await self.parser.parse(url)
            
            for field in missing_fields:
                if metadata.get(field):
                    setattr(obj, field, metadata[field])
                    needs_update = True
            
            if needs_update:
                try:
                    await obj.asave()
                except AttributeError:
                    await sync_to_async(obj.save)()
                    
        except Exception as e:
            print(f"Metadata update failed for {url}: {e}")
            return False
            
        return needs_update
