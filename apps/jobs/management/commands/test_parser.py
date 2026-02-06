from django.core.management.base import BaseCommand
from apps.jobs.services import JobParser
import json

class Command(BaseCommand):
    help = 'Test JobParser against a list of URLs'

    def handle(self, *args, **options):
        import asyncio
        asyncio.run(self.async_handle())

    async def async_handle(self):
        urls = [
            # ... (keeping existing URLs)
            "https://www.stepstone.at/stellenangebote--Head-of-Sales-Alps-w-m-x-Wien-Talentor-Austria-GmbH--962499-inline.html",
            # ...
        ]
        # Restoring the actual list from the file for precision
        urls = [
            "https://www.stepstone.at/stellenangebote--Head-of-Sales-Alps-w-m-x-Wien-Talentor-Austria-GmbH--962499-inline.html",
            "https://jobs.infineon.com/careers/job/563808969136901",
            "https://jobs.infineon.com/careers/job/563808969174434",
            "https://www.linkedin.com/jobs/view/4351134777/?refId=728f8be7-8b15-468f-b6db-6168455573ea&trackingId=DQb3wKkgQqOqh8WLBqKo%2Fg%3D%3D&trk=flagship3_job_home_appliedjobs",
            "https://ayvens.wd3.myworkdayjobs.com/de-DE/AyvensCareers/job/Vienna-Wienerberg/Head-of-Technology_JR_10034213-1",
            "https://redhat.wd5.myworkdayjobs.com/en-US/jobs/job/Business-Value-Director---Defense_R-053289-2",
            "https://www.superfund-sicav.at/hp11/karriere/jobs/head-of-production.html",
            "https://jobgether.com/offer/695fbfd62b723d71f728ffe9-head-of-customer-success",
            "https://www.3bankenit.at/jobangebote/geschaeftsfuehrerin-it-infrastruktur-it-security-w-m-d/",
            "https://zoom.wd5.myworkdayjobs.com/Zoom/job/Remote--DEU/Customer-Success-Leader---Central-Europe_R17932?source=jobgether&utm_campaign=search&utm_medium=website",
            "https://pmc.at/jobs/head-of-group-it-all-genders-2/#JobCenter",
            "https://www.xing.com/jobs/wien-it-leiter-head-of-it-149240615?ijt=jb_17&rru=3242857.187cfc",
            "https://www.isg.com/jobs/ad/Head_of_IT-Strategy_Public_Sector-106749?refererId=20&dswid=-2458&displayISGJob=1",
            "https://globalcareers-githubinc.icims.com/jobs/4844/sr.-mgr%2c-customer-success-management",
            "https://www.deel.com/careers/position/?ashby_jid=26b6c518-60ce-4453-a98c-7d461fa22661&utm_source=Ob3JNy9ZxM",
            "https://karriere.rsm.at/o/it-lead/c/new?source=LinkedIn+Basic+Jobs"
        ]

        parser = JobParser()
        
        self.stdout.write(self.style.WARNING(f"Testing {len(urls)} URLs..."))
        
        results = []
        for url in urls:
            self.stdout.write(f"Parsing: {url}")
            try:
                data = await parser.parse(url)
                results.append({
                    "url": url,
                    "title": data.get("title"),
                    "company": data.get("company"),
                    "location": data.get("location"),
                    "salary": data.get("salary_indication")
                })
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Failed: {e}"))
                results.append({"url": url, "error": str(e)})

        # Print summary table
        self.stdout.write("\n" + "="*100)
        self.stdout.write(f"{'URL':<10} | {'Company':<20} | {'Title':<30} | {'Location':<15}")
        self.stdout.write("-" * 100)
        for r in results:
            company = (r.get('company') or '')[:20]
            title = (r.get('title') or '')[:30]
            location = (r.get('location') or '')[:15]
            self.stdout.write(f"... | {company:<20} | {title:<30} | {location:<15}")
            
        # self.stdout.write(json.dumps(results, indent=2))
