import requests
from bs4 import BeautifulSoup, Comment
from typing import Optional, Dict, Any
import json
import re
import asyncio
from apps.core.services.llm import LLMFactory


class JobParser:
    # Domains that require browser-based parsing
    BROWSER_REQUIRED_DOMAINS = [
        "stepstone.de",
        "stepstone.at",
        "xing.com",
        # 'linkedin.com', # Requests works better for public jobs, browser triggers login wall
    ]

    async def parse(self, url: str, progress_callback=None) -> Dict[str, Any]:
        from urllib.parse import urlparse

        domain = urlparse(url).netloc.lower()

        async def update_status(msg):
            if progress_callback:
                await progress_callback(msg)

        use_browser = any(d in domain for d in self.BROWSER_REQUIRED_DOMAINS)

        if use_browser:
            await update_status("Step 1/4: Routing to robust browser parser...")
            return await self._parse_with_browser(url, progress_callback)

        await update_status("Step 1/4: Attempting fast path with direct request...")
        # Try with requests first for others
        data = await self._parse_with_requests(url, progress_callback)

        # If requests failed or returned an error, retry with browser as fallback
        # Also fall back if we didn't get a title (likely a login wall or captcha page)
        if not data or "error" in data or not data.get("title"):
            await update_status(
                "Step 1/4: Fast path failed (blocked, timeout, or missing data). Falling back to robust browser parser..."
            )
            return await self._parse_with_browser(url, progress_callback)

        await update_status("Step 3/4: Cleanup and finalizing fields...")
        return data

    async def _parse_with_requests(
        self, url: str, progress_callback=None
    ) -> Dict[str, Any]:
        try:
            # More comprehensive headers to mimic a real browser
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",  # Prefer English to help with consistency
                "Cache-Control": "no-cache",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
            }
            # Run blocking request in a thread to keep the event loop spinning
            response = await asyncio.to_thread(
                requests.get,
                url,
                headers=headers,
                timeout=5,  # Increased timeout
            )
            response.raise_for_status()

            soup = BeautifulSoup(response.content, "html.parser")
            return await self._extract_data_from_soup(soup, url, progress_callback)

        except requests.exceptions.Timeout:
            return {"error": "timeout"}
        except Exception as e:
            print(f"Requests error for {url}: {e}")
            return {"error": str(e)}

    async def _parse_with_browser(
        self, url: str, progress_callback=None
    ) -> Dict[str, Any]:
        from playwright.async_api import async_playwright
        from playwright_stealth import Stealth
        from urllib.parse import urlparse
        import asyncio
        import random
        import re

        async def update_status(msg):
            if progress_callback:
                await progress_callback(msg)

        async def try_parse_with_strategy(url, strategy):
            """Try parsing with a specific stealth strategy"""
            async with async_playwright() as p:
                await update_status(
                    f"Step 2/4: Strategy {strategy} - Launching browser..."
                )

                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                    ],
                )

                user_agents = [
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
                ]

                domain_parts = urlparse(url)

                context_options = {
                    "user_agent": random.choice(user_agents),
                    "viewport": {
                        "width": random.randint(1200, 1920),
                        "height": random.randint(800, 1080),
                    },
                    "device_scale_factor": random.choice([1, 1.25, 2]),
                    "is_mobile": False,
                    "has_touch": False,
                    "locale": "en-US,en;q=0.9",
                    "timezone_id": "America/New_York"
                    if strategy == "east_coast"
                    else "Europe/Vienna",
                    "extra_http_headers": {
                        "Referer": f"{domain_parts.scheme}://{domain_parts.netloc}/",
                        "Accept-Language": "en-US,en;q=0.9",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                        "Sec-Fetch-Dest": "document",
                        "Sec-Fetch-Mode": "navigate",
                        "Sec-Fetch-Site": "none",
                        "Sec-Fetch-User": "?1",
                    },
                }

                if strategy == "fresh_session":
                    context_options["java_script_enabled"] = False

                context = await browser.new_context(**context_options)
                page = await context.new_page()

                stealth = Stealth()
                await stealth.apply_stealth_async(page)

                if strategy == "manual_stealth":
                    await page.evaluate("""() => {
                        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                        delete navigator.__proto__.webdriver;
                        window.cdc_abc = undefined;
                        window.cdc_def = undefined;
                    }""")

                await update_status(f"Step 2/4: Strategy {strategy} - Navigating...")
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                except Exception as e:
                    await browser.close()
                    return None

                await asyncio.sleep(random.uniform(3, 5))

                for _ in range(3):
                    try:
                        cookie_btn = page.locator(
                            'button:has-text("Ablehnen"), button:has-text("Reject"), button:has-text("Accept all"), button:has-text("Alle akzeptieren"), button[action-type="DENY"]'
                        )
                        if await cookie_btn.count() > 0:
                            await cookie_btn.first.click()
                            await asyncio.sleep(1)
                    except:
                        pass

                await asyncio.sleep(1)

                await page.evaluate("""() => {
                    const popups = document.querySelectorAll('iframe[style*="hidden"], iframe[style*="z-index"]');
                    popups.forEach(f => f.remove());
                    const modals = document.querySelectorAll('#artdeco-modal-outlet, .artdeco-modal, .authentication-outlet, .join-form-outer, .overlay');
                    modals.forEach(el => el.remove());
                    document.body.style.overflow = 'auto';
                    document.body.style.position = 'static';
                }""")

                job_selectors = [
                    ".jobs-description",
                    ".jobs-details",
                    "[data-job-id]",
                    ".jobs-search__job-detail",
                    ".jobs-details__main-content",
                ]

                job_content_found = False
                for selector in job_selectors:
                    try:
                        if await page.locator(selector).count() > 0:
                            job_content_found = True
                            break
                    except:
                        pass

                if not job_content_found:
                    wall_selectors = ["Sign in to see", "Create an account", "Join now"]
                    for selector in wall_selectors:
                        try:
                            if await page.locator(f"text={selector}").count() > 0:
                                await browser.close()
                                return None
                        except:
                            pass

                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(2)
                await page.evaluate("window.scrollTo(0, 0)")

                try:
                    await page.wait_for_load_state("networkidle", timeout=10000)
                except:
                    pass

                content = await page.content()
                await browser.close()
                return content

        try:
            content = None
            for strategy in [
                "standard",
                "fresh_session",
                "manual_stealth",
                "east_coast",
            ]:
                content = await try_parse_with_strategy(url, strategy)
                if content and "Sign in to see" not in content[:5000]:
                    soup = BeautifulSoup(content, "html.parser")
                    title = soup.title.string if soup.title else ""
                    if title and "LinkedIn" in title:
                        break
                content = None

            if not content:
                job_id_match = re.search(r"/jobs/view/(\d+)", url)
                if job_id_match:
                    await update_status("Step 2/4: Trying LinkedIn job API...")
                    async with async_playwright() as p:
                        browser = await p.chromium.launch(headless=True)
                        context = await browser.new_context(
                            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                        )
                        page = await context.new_page()
                        try:
                            await page.goto(
                                f"https://www.linkedin.com/jobs/api/jobPost/{job_id_match.group(1)}",
                                timeout=30000,
                            )
                            api_content = await page.content()
                            if "title" in api_content or "job" in api_content.lower():
                                content = f"<html><body><pre>{api_content}</pre></body></html>"
                        except:
                            pass
                        await browser.close()

            if not content:
                return {
                    "error": "Could not access LinkedIn job page. Please enter details manually."
                }

            soup = BeautifulSoup(content, "html.parser")
            return await self._extract_data_from_soup(soup, url, progress_callback)

        except Exception as e:
            print(f"Browser parsing error for {url}: {e}")
            return {"error": f"Browser error: {str(e)}. Please enter details manually."}

    async def _extract_data_from_soup(
        self, soup: BeautifulSoup, url: str, progress_callback=None
    ) -> Dict[str, Any]:
        async def update_status(msg):
            if progress_callback:
                await progress_callback(msg)

        await update_status("Step 3/4: Searching for structured job data (JSON-LD)...")

        # 1. Try domain-specific first (e.g. LinkedIn title parsing)
        if "linkedin.com" in url:
            data = self._parse_linkedin(soup, url)
        else:
            data = {}

        # 2. Try JSON-LD if not complete
        if not data.get("title") or not data.get("company"):
            json_ld_data = self._parse_json_ld(soup)
            if json_ld_data:
                for key, value in json_ld_data.items():
                    if not data.get(key) and value:
                        data[key] = value

        if not data.get("title"):
            await update_status(
                "Step 3/4: JSON-LD not found. Falling back to OpenGraph meta tags..."
            )
            data.update(
                {
                    "title": self._get_meta_content(soup, "og:title")
                    or (soup.title.string if soup.title else None),
                    "company": self._get_meta_content(soup, "og:site_name"),
                    "description": self._get_meta_content(soup, "og:description"),
                }
            )

        page_text = soup.get_text()
        is_signin_page = (
            "sign in" in page_text[:3000].lower()
            and "see who you know" in page_text[:3000].lower()
        )

        if is_signin_page:
            await update_status(
                "Step 3/4: Sign-in wall detected. Extracting embedded data..."
            )

            scripts = soup.find_all("script")
            for script in scripts:
                script_text = str(script.string or "")

                job_data_patterns = [
                    r'"@type":"JobPosting"[^}]*?"title":"([^"]+)"',
                    r'"@type":"JobPosting"[^}]*?"hiringOrganization":\{[^}]*?"name":"([^"]+)"',
                    r'"jobPosting":\s*\{[^}]*?"title":\s*"([^"]+)"',
                    r'data\s*=\s*\{[^}]*?"title":\s*"([^"]+)"[^}]*?"company":\s*"([^"]+)"',
                ]

                for pattern in job_data_patterns:
                    matches = re.findall(
                        pattern, script_text, re.IGNORECASE | re.DOTALL
                    )
                    for match in matches:
                        if isinstance(match, tuple):
                            if match[0] and not data.get("title"):
                                data["title"] = match[0].strip()
                            if len(match) > 1 and match[1] and not data.get("company"):
                                data["company"] = match[1].strip()
                        elif match and not data.get("title"):
                            data["title"] = match.strip()

            script_json_patterns = [
                r"window\.LinkedIn\.JobPosting\s*=\s*(\{[^;]+\});",
                r"data\.job-posting\s*=\s*(\{[^;]+\});",
                r'"initialData"\s*:\s*\[[^\]]*?"@type":"JobPosting"',
            ]
            for pattern in script_json_patterns:
                match = re.search(pattern, str(scripts), re.IGNORECASE | re.DOTALL)
                if match:
                    try:
                        json_str = match.group(1) if match.group(1) else ""
                        import json

                        job_json = json.loads(json_str)
                        if isinstance(job_json, dict):
                            if not data.get("title"):
                                data["title"] = job_json.get("title", "")
                            if not data.get("company"):
                                data["company"] = job_json.get(
                                    "hiringOrganization", {}
                                ).get("name", "")
                    except:
                        pass

            if not data.get("title") or not data.get("company"):
                meta_patterns = [
                    (r'"title"\s*:\s*"([^"]+)"', "title"),
                    (r'"company"\s*:\s*"([^"]+)"', "company"),
                    (r'"hiringOrganization"\s*:\s*"([^"]+)"', "company"),
                ]
                for pattern, key in meta_patterns:
                    if not data.get(key):
                        matches = re.findall(pattern, str(scripts), re.IGNORECASE)
                        if matches:
                            data[key] = matches[0].strip()

        data["url"] = url

        # Extra social links and logo extraction
        if not data.get("company_logo"):
            data["company_logo"] = self._get_meta_content(
                soup, "og:image"
            ) or self._get_meta_content(soup, "twitter:image")

        # Clean up title
        if data.get("title"):
            data["title"] = data["title"].strip()
            # Remove common suffixes
            for suffix in [" | LinkedIn", " - LinkedIn", " | Indeed.com"]:
                if data["title"].endswith(suffix):
                    data["title"] = data["title"][: -len(suffix)].strip()

        # --- LLM Integration ---
        # If we are missing critical data (Title OR Company OR Location) OR we just want to be thorough
        # For now, let's allow the LLM to run if we are missing fields OR to enrich data.
        # To avoid being too slow/costly on every request, we could make this optional or fallback-only.
        # But per user request "employ our new llm", we will try to use it.

        should_use_llm = True  # Could be a setting or flag

        if should_use_llm:
            try:
                await update_status("Step 4/4: Enhancing data with LLM extraction...")
                llm_data = await asyncio.to_thread(self._extract_with_llm, soup, data)

                # Merge logic: favor LLM for Description/Location/Salary, but maybe keep Title/Company if we got them reliably from metadata?
                # Actually, LLM might clean the title better. Let's merge if the value is missing or if LLM seems better?
                # For now, simplistic merge: overwrite if present in LLM and not empty
                for k, v in llm_data.items():
                    if v and (
                        not data.get(k)
                        or k
                        in [
                            "description",
                            "requirements",
                            "skills",
                            "salary_indication",
                            "location",
                        ]
                    ):
                        data[k] = v
            except Exception as e:
                print(f"LLM Extraction failed: {e}")

        for field in ["requirements", "skills"]:
            if field in data and data[field]:
                # If it's already a string, keep it as-is
                if isinstance(data[field], str):
                    continue
                # If it's a list, join with newlines
                elif isinstance(data[field], list):
                    data[field] = "\n".join(
                        str(item).strip() for item in data[field] if item
                    )
                # Otherwise convert to string
                else:
                    data[field] = str(data[field])

        return data

    def _extract_with_llm(
        self, soup: BeautifulSoup, existing_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        # 1. Clean HTML to get text content
        # Remove scripts, styles, etc.
        for script in soup(["script", "style", "header", "footer", "nav", "iframe"]):
            script.extract()

        # Get text
        text = soup.get_text(separator=" ", strip=True)

        # Truncate to avoid context limit (e.g., 10000 chars should be enough for most job postings)
        text = text[:15000]

        prompt = f"""
You are a smart job parsing assistant. accurate extract details from the job posting text below.
TRANSLATE AND SUMMARIZE ALL CONTENT INTO ENGLISH.
Return ONLY valid JSON with these keys (use null if not found):
- title (string): The job title
- company (string): Company name
- location (string): City, Country or Remote
- description (string): A concise summary of the role in ENGLISH (max 3 sentences)
- requirements (string): A summary of key requirements/expectations in ENGLISH (bullet points)
- skills (string): A comma-separated list of extracted technical skills and tools
- salary_indication (string or null): e.g. "50k-70k EUR"
- is_remote (boolean): true if remote/home-office is mentioned

Existing Metadata (use as hint but override if text provides better info):
Title: {existing_data.get("title")}
Company: {existing_data.get("company")}

Job Posting Text:
{text}
"""
        provider = LLMFactory.get_provider()
        response_text = ""

        try:
            response_text = provider.chat([{"role": "user", "content": prompt}])

            # Robust JSON extraction
            # 1. Try to find JSON block between ```json and ```
            json_match = re.search(r"```json\s*({.*?})\s*```", response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # 2. Try to find the first outer-most JSON object or list
                # This simple regex looks for `{` ... `}` but might fail on nested braces if not careful.
                # Since we expect a single object, finding the first { and the last } usually works for simple cases.
                json_match = re.search(r"(\{.*\})", response_text, re.DOTALL)
                if json_match:
                    json_str = json_match.group(1)
                else:
                    # Fallback: clean markdown and hope for the best
                    json_str = (
                        response_text.replace("```json", "").replace("```", "").strip()
                    )

            return json.loads(json_str)
        except Exception as e:
            # Re-raise or log
            print(
                f"LLM Response text was: {response_text[:500]}..."
            )  # Log partial response for debug
            raise Exception(f"LLM parse error: {e}")

    def _parse_json_ld(self, soup: BeautifulSoup) -> Dict[str, Any]:
        data = {}
        scripts = soup.find_all("script", type="application/ld+json")
        for script in scripts:
            try:
                content = script.string
                if not content:
                    continue
                json_data = json.loads(content)

                # Handle list of schemas or single schema
                if isinstance(json_data, list):
                    for item in json_data:
                        if self._is_job_posting(item):
                            return self._extract_job_data(item)
                elif isinstance(json_data, dict):
                    if self._is_job_posting(json_data):
                        return self._extract_job_data(json_data)
                    # Use graph if present
                    if "@graph" in json_data:
                        for item in json_data["@graph"]:
                            if self._is_job_posting(item):
                                return self._extract_job_data(item)
            except json.JSONDecodeError:
                continue
        return data

    def _is_job_posting(self, data: Dict) -> bool:
        doc_type = data.get("@type")
        if isinstance(doc_type, list):
            return "JobPosting" in doc_type
        return doc_type == "JobPosting"

    def _extract_job_data(self, data: Dict) -> Dict[str, Any]:
        result = {
            "title": data.get("title") or data.get("name"),
            "description": data.get("description"),
            "salary_indication": None,
            "location": None,
            "company": None,
            "company_logo": None,
            "linkedin_url": None,
            "twitter_url": None,
        }

        # Company
        hiring_org = data.get("hiringOrganization")
        if isinstance(hiring_org, dict):
            result["company"] = hiring_org.get("name")
            result["company_logo"] = hiring_org.get("logo")
            if isinstance(result["company_logo"], dict):
                result["company_logo"] = result["company_logo"].get("url") or result[
                    "company_logo"
                ].get("contentUrl")

            # Check for social links in hiring organization
            same_as = hiring_org.get("sameAs")
            if same_as:
                if isinstance(same_as, str):
                    same_as = [same_as]
                for link in same_as:
                    if "linkedin.com" in link:
                        result["linkedin_url"] = link
                    elif "twitter.com" in link or "x.com" in link:
                        result["twitter_url"] = link
        elif isinstance(hiring_org, str):
            result["company"] = hiring_org

        # Location
        job_loc = data.get("jobLocation")
        if isinstance(job_loc, dict):
            address = job_loc.get("address")
            if isinstance(address, dict):
                loc_parts = [
                    address.get("addressLocality"),
                    address.get("addressRegion"),
                    address.get("addressCountry"),
                ]
                result["location"] = ", ".join(filter(None, loc_parts))

        # Salary
        base_salary = data.get("baseSalary")
        if isinstance(base_salary, dict):
            value = base_salary.get("value")
            if isinstance(value, dict):
                min_val = value.get("minValue")
                max_val = value.get("maxValue")
                currency = value.get("currency", "")
                unit = value.get("unitText", "")

                if min_val and max_val:
                    result["salary_indication"] = (
                        f"{min_val} - {max_val} {currency} {unit}".strip()
                    )
                elif value.get("value"):
                    result["salary_indication"] = (
                        f"{value.get('value')} {currency} {unit}".strip()
                    )

        return result

    def _get_meta_content(
        self, soup: BeautifulSoup, property_name: str
    ) -> Optional[str]:
        tag = soup.find("meta", property=property_name) or soup.find(
            "meta", attrs={"name": property_name}
        )
        return tag["content"] if tag and "content" in tag.attrs else None

    def _parse_linkedin(self, soup: BeautifulSoup, url: str) -> Dict[str, Any]:
        data = {}

        title_tag = soup.title.string if soup.title else ""
        if not title_tag:
            title_tag = ""

        if " hiring " in title_tag:
            parts = title_tag.split(" hiring ")
            data["company"] = parts[0].strip()
            rest = parts[1]
            if " in " in rest:
                job_parts = rest.split(" in ")
                data["title"] = job_parts[0].strip()
                loc_parts = job_parts[1].split(" | ")
                data["location"] = loc_parts[0].strip()
            else:
                data["title"] = rest.split(" | ")[0].strip()
        elif " at " in title_tag:
            parts = title_tag.split(" at ")
            data["title"] = parts[0].strip()
            rest = parts[1]
            if " in " in rest:
                comp_parts = rest.split(" in ")
                data["company"] = comp_parts[0].strip()
                loc_parts = comp_parts[1].split(" | ")
                data["location"] = loc_parts[0].strip()
            else:
                data["company"] = rest.split(" | ")[0].strip()

        if not data.get("description"):
            data["description"] = self._get_meta_content(soup, "og:description")

        page_text = soup.get_text()

        if not data.get("company"):
            company_patterns = [
                r'jobPosting\.hiringOrganization\s*=\s*\{[^}]*?name\s*:\s*"([^"]+)"',
                r'"@type":"Organization"[^}]*?"name":"([^"]+)"',
                r'hiringOrganization["\']\s*:\s*\{[^}]*?"name"\s*:\s*"([^"]+)"',
            ]
            for pattern in company_patterns:
                match = re.search(pattern, str(soup), re.IGNORECASE | re.DOTALL)
                if match:
                    data["company"] = match.group(1).strip()
                    break

        if not data.get("title"):
            title_patterns = [
                r'"@type":"JobPosting"[^}]*?"title":"([^"]+)"',
                r'jobPosting\.title\s*=\s*"([^"]+)"',
                r'"title":"([^"]+)"[^}]*?"@type":"JobPosting"',
            ]
            for pattern in title_patterns:
                match = re.search(pattern, str(soup), re.IGNORECASE | re.DOTALL)
                if match:
                    data["title"] = match.group(1).strip()
                    break

        if not data.get("location"):
            loc_patterns = [
                r'"@type":"JobPosting"[^}]*?"jobLocation":\{[^}]*?"address":\{[^}]*?"addressLocality":"([^"]+)"',
                r'jobLocation.*?addressLocality.*?"([^"]+)"',
            ]
            for pattern in loc_patterns:
                match = re.search(pattern, str(soup), re.IGNORECASE | re.DOTALL)
                if match:
                    data["location"] = match.group(1).strip()
                    break

        return data
