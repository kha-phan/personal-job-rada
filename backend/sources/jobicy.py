from __future__ import annotations

import httpx

API_URL = "https://jobicy.com/api/jobs"

async def fetch_jobs():
    jobs = []
    cursor = None
    headers = {"User-Agent": "PersonalJobRadar/1.0", "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=35, headers=headers, follow_redirects=True) as client:
        # Jobicy permits personal dashboards and job-discovery products. Keep its canonical URL
        # and visible source attribution; never poll more than the scheduled hourly-safe cadence.
        for _ in range(3):
            params = {"count": 100, "industry": "engineering", "order": "newest"}
            if cursor:
                params["cursor"] = cursor
            response = await client.get(API_URL, params=params)
            response.raise_for_status()
            payload = response.json()
            if payload.get("success") is False:
                raise RuntimeError(payload.get("error") or "Jobicy API returned success=false")
            jobs.extend(payload.get("jobs", []))
            cursor = payload.get("nextCursor")
            if not cursor:
                break
    normalized = []
    for item in jobs:
        normalized.append({
            "id": "jobicy-" + str(item.get("id") or item.get("jobSlug") or item.get("url") or ""),
            "title": item.get("jobTitle") or "",
            "company": item.get("companyName") or "Company not listed",
            "location": item.get("jobGeo") or "Remote (eligibility not specified)",
            "description": item.get("jobDescription") or item.get("jobExcerpt") or "",
            "url": item.get("url") or "",
            "source": "Jobicy",
            "posted_at": item.get("pubDate") or "",
            "tags": item.get("jobIndustry") or [],
            "salary": " ".join(str(x) for x in [item.get("salaryMin"), item.get("salaryMax"), item.get("salaryCurrency"), item.get("salaryPeriod")] if x not in (None, "")),
            "work_arrangement": "remote",
            "employment_type": item.get("jobType") or [],
            "seniority": item.get("jobLevel") or "",
        })
    return normalized
