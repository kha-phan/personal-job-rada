import httpx

async def fetch_jobs():
    url = "https://himalayas.app/jobs/api"
    params = {"limit": 200}
    async with httpx.AsyncClient(timeout=35, headers={"User-Agent": "PersonalJobRadar/0.2"}, follow_redirects=True) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    items = payload if isinstance(payload, list) else payload.get("jobs", [])
    jobs = []
    for item in items:
        jobs.append({
            "id": item.get("id") or item.get("slug"), "title": item.get("title", ""),
            "company": item.get("companyName") or item.get("company_name", ""),
            "location": item.get("locationRestrictions") or item.get("location") or "Remote (check restrictions)",
            "description": item.get("description") or item.get("excerpt") or "",
            "url": item.get("applicationLink") or item.get("url") or "",
            "source": "Himalayas", "posted_at": item.get("pubDate") or item.get("publishedAt") or "",
            "tags": item.get("categories") or [], "salary": item.get("salary") or "",
            "work_arrangement": "remote"
        })
    return jobs
