import httpx

async def fetch_jobs():
    url = "https://himalayas.app/jobs/api"
    jobs = []
    cursor = None
    async with httpx.AsyncClient(timeout=35, headers={"User-Agent": "PersonalJobRadar/1.0"}, follow_redirects=True) as client:
        # API page size is capped at 20. Follow cursors instead of requesting an invalid 200.
        for _ in range(5):
            params = {"limit": 20}
            if cursor:
                params["cursor"] = cursor
            response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, list):
                jobs.extend(payload)
                break
            jobs.extend(payload.get("jobs", []))
            cursor = payload.get("nextCursor")
            if not cursor:
                break
    normalized = []
    for item in jobs:
        normalized.append({
            "id": item.get("id") or item.get("slug"),
            "title": item.get("title", ""),
            "company": item.get("companyName") or item.get("company_name", ""),
            "location": item.get("locationRestrictions") or item.get("location") or "Remote (check restrictions)",
            "description": item.get("description") or item.get("excerpt") or "",
            # Himalayas API terms require using applicationLink unchanged and visible source credit.
            "url": item.get("applicationLink") or item.get("url") or "",
            "source": "Himalayas",
            "posted_at": item.get("pubDate") or item.get("publishedAt") or "",
            "tags": item.get("categories") or [],
            "salary": item.get("salary") or "",
            "work_arrangement": "remote"
        })
    return normalized
