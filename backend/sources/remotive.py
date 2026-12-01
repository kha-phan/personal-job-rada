import httpx

async def fetch_jobs():
    url = "https://remotive.com/api/remote-jobs"
    params = {"category": "software-dev", "limit": 200}
    async with httpx.AsyncClient(timeout=35, headers={"User-Agent": "PersonalJobRadar/0.2"}, follow_redirects=True) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    jobs = []
    for item in payload.get("jobs", []):
        jobs.append({
            "id": item.get("id"), "title": item.get("title", ""), "company": item.get("company_name", ""),
            "location": item.get("candidate_required_location") or "Remote (check eligible countries)",
            "description": item.get("description", ""), "url": item.get("url", ""),
            "source": "Remotive", "posted_at": item.get("publication_date", ""),
            "tags": item.get("tags") or [], "salary": item.get("salary") or "",
            "job_type": item.get("job_type") or "", "work_arrangement": "remote"
        })
    return jobs
