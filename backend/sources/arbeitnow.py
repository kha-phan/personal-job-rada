import httpx

async def fetch_jobs():
    url = "https://www.arbeitnow.com/api/job-board-api"
    async with httpx.AsyncClient(timeout=35, headers={"User-Agent": "PersonalJobRadar/0.2"}, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()
    jobs = []
    for item in payload.get("data", []):
        remote = bool(item.get("remote"))
        jobs.append({
            "id": item.get("slug") or item.get("url"), "title": item.get("title", ""),
            "company": item.get("company_name", ""), "location": item.get("location") or ("Remote" if remote else "Location not specified"),
            "description": item.get("description", ""), "url": item.get("url", ""),
            "source": "Arbeitnow", "posted_at": item.get("created_at", ""),
            "tags": item.get("tags") or [], "salary": "", "work_arrangement": "remote" if remote else "unspecified"
        })
    return jobs
