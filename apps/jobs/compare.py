import json
import os
import re
from typing import Any, Dict

from pypdf import PdfReader

from apps.core.services.llm import LLMFactory

MAX_CV_CHARS = 18000
MAX_JOB_CHARS = 8000


def extract_text_from_cv(cv_file) -> str:
    """
    Extract text from a CV file stored in the database.
    Supports PDF and text files.
    """
    filename = cv_file.name or ""
    _, ext = os.path.splitext(filename)
    ext = ext.lower()

    # Open the file from storage (works with both filesystem and database storage)
    file_obj = cv_file.open("rb")
    
    try:
        if ext == ".pdf":
            reader = PdfReader(file_obj)
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            content = file_obj.read()
            text = content.decode("utf-8", errors="ignore")
    finally:
        file_obj.close()

    text = " ".join(text.split())
    return text[:MAX_CV_CHARS]



def _extract_json(response_text: str) -> Dict[str, Any]:
    json_match = re.search(r"```json\s*({.*?})\s*```", response_text, re.DOTALL)
    if json_match:
        json_str = json_match.group(1)
    else:
        json_match = re.search(r"(\{.*\})", response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_str = response_text.replace("```json", "").replace("```", "").strip()

    return json.loads(json_str)


def compare_job_to_cv(job, cv_text: str) -> Dict[str, Any]:
    job_description_parts = [
        job.description or "",
        job.requirements or "",
        job.skills or "",
    ]
    job_text = "\n".join(part for part in job_description_parts if part).strip()
    job_text = job_text[:MAX_JOB_CHARS]

    prompt = f"""
You are a career coach. Compare the CV against the job posting and return ONLY valid JSON.

Return JSON with these keys:
- overall_fit (integer 0-100)
- tailored_summary (string, 3-4 sentences)
- strengths (array of strings)
- gaps (array of strings)
- recommended_keywords (array of strings)
- next_steps (array of strings)

Job:
Title: {job.title}
Company: {job.company}
Location: {job.location or ""}
Description:
{job_text}

CV Text:
{cv_text}
"""

    provider = LLMFactory.get_provider()
    response_text = provider.chat(
        [{"role": "user", "content": prompt}], temperature=0.2
    )
    data = _extract_json(response_text)

    for key in ["strengths", "gaps", "recommended_keywords", "next_steps"]:
        value = data.get(key)
        if isinstance(value, list):
            data[key] = [str(item).strip() for item in value if str(item).strip()]
        elif isinstance(value, str):
            parts = [
                part.strip(" -") for part in re.split(r"[\n,]+", value) if part.strip()
            ]
            data[key] = parts
        else:
            data[key] = []

    return data
