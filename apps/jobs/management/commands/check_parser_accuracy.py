from django.core.management.base import BaseCommand
from apps.jobs.models import JobApplication
from apps.jobs.services import JobParser
from apps.core.services.llm import LLMFactory
import asyncio
import json

class Command(BaseCommand):
    help = 'Checks if the parser correctly parses all URLs in the database - for testing/debugging purpose only'

    def handle(self, *args, **options):
        # We need an event loop for async parser
        loop = asyncio.get_event_loop()
        loop.run_until_complete(self.check_urls())

    async def check_urls(self):
        jobs = JobApplication.objects.exclude(url__isnull=True).exclude(url='')
        total = await jobs.acount()
        self.stdout.write(f"Checking {total} jobs...")
        
        parser = JobParser()
        results = []
        
        async for job in jobs:
            self.stdout.write(f"\nProcessing: {job.title} ({job.company})")
            self.stdout.write(f"URL: {job.url}")
            
            try:
                # 1. Parse fresh data
                parsed_data = await parser.parse(job.url)
                
                # 2. Compare with DB data using LLM
                match_score, explanation = self.compare_with_llm(job, parsed_data)
                
                # 3. Output result
                status = "✅ MATCH" if match_score >= 8 else "❌ MISMATCH"
                self.stdout.write(f"Result: {status} (Score: {match_score}/10)")
                self.stdout.write(f"Explanation: {explanation}")
                
                results.append({
                    'id': job.id,
                    'url': job.url,
                    'db_title': job.title,
                    'parsed_title': parsed_data.get('title'),
                    'score': match_score,
                    'explanation': explanation
                })
                
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Error parsing {job.url}: {e}"))
                results.append({'id': job.id, 'url': job.url, 'error': str(e)})

        # Summary
        self.stdout.write("\n" + "="*30)
        self.stdout.write("SUMMARY")
        self.stdout.write("="*30)
        passed = len([r for r in results if r.get('score', 0) >= 8])
        self.stdout.write(f"Total: {total}")
        self.stdout.write(f"Passed: {passed}")
        self.stdout.write(f"Failed: {total - passed}")

    def compare_with_llm(self, job, parsed_data):
        provider = LLMFactory.get_provider()
        
        prompt = f"""
        Compare the Database Record with the Newly Parsed Data for a job application.
        Rate the match on a scale of 1-10 (10 being perfect match).
        Ignore minor formatting differences (e.g. "Manager" vs "Manager (m/f/d)").
        
        Database Record:
        - Title: {job.title}
        - Company: {job.company}
        - Location: {job.location}
        
        Newly Parsed Data:
        - Title: {parsed_data.get('title')}
        - Company: {parsed_data.get('company')}
        - Location: {parsed_data.get('location')}
        
        Return VALID JSON:
        {{
            "score": <int>,
            "explanation": "<short text, escape any double quotes>"
        }}
        """
        
        response = ""
        try:
            response = provider.chat([{"role": "user", "content": prompt}])
            
            # Robust JSON extraction
            import re
            # 1. Try to find JSON block between ```json and ```
            json_match = re.search(r'```json\s*({.*?})\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # 2. Try to find the first outer-most JSON object
                # Greedy match from first { to last }
                json_match = re.search(r'(\{.*\})', response, re.DOTALL)
                if json_match:
                    json_str = json_match.group(1)
                else:
                    json_str = response.replace('```json', '').replace('```', '').strip()
                
            data = json.loads(json_str)
            return data.get('score', 0), data.get('explanation', 'No explanation')
        except Exception as e:
            # Clean up response for display (first 200 chars)
            short_resp = response.replace('\n', ' ')[:200]
            return 0, f"Comparison Error: {e} | Raw Resp: {short_resp}..."
