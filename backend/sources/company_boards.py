from __future__ import annotations

import asyncio
import httpx

HEADERS = {"User-Agent": "PersonalJobRadar/0.2 (public job-board API client)"}

async def _greenhouse(client: httpx.AsyncClient, board: str):
    response = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", params={"content": "true"})
    response.raise_for_status()
    data = response.json().get("jobs", [])
    return [{
        "id": x.get("id"), "title": x.get("title", ""), "company": board,
        "location": (x.get("location") or {}).get("name", "Location not specified"),
        "description": x.get("content", ""), "url": x.get("absolute_url", ""),
        "source": f"Greenhouse · {board}", "posted_at": x.get("updated_at") or x.get("first_published"),
        "tags": [], "salary": ""
    } for x in data]

async def _lever(client: httpx.AsyncClient, site: str):
    response = await client.get(f"https://api.lever.co/v0/postings/{site}", params={"mode": "json"})
    response.raise_for_status()
    data = response.json()
    return [{
        "id": x.get("id"), "title": x.get("text", ""), "company": site,
        "location": ((x.get("categories") or {}).get("location") or "Location not specified"),
        "description": " ".join([x.get("descriptionPlain") or "", x.get("additionalPlain") or ""]),
        "url": x.get("hostedUrl") or x.get("applyUrl") or "",
        "source": f"Lever · {site}", "posted_at": x.get("createdAt"),
        "tags": [((x.get("categories") or {}).get("team") or "")], "salary": ""
    } for x in data]

async def _ashby(client: httpx.AsyncClient, board: str):
    response = await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    response.raise_for_status()
    data = response.json().get("jobs", [])
    return [{
        "id": x.get("id"), "title": x.get("title", ""), "company": board,
        "location": x.get("location") or ("Remote" if x.get("isRemote") else "Location not specified"),
        "description": x.get("descriptionPlain") or x.get("descriptionHtml") or "",
        "url": x.get("jobUrl") or x.get("applyUrl") or "",
        "source": f"Ashby · {board}", "posted_at": x.get("publishedAt"),
        "tags": x.get("team") and [x.get("team")] or [], "salary": "",
        "work_arrangement": "remote" if x.get("isRemote") else "unspecified"
    } for x in data]

async def fetch_company_jobs(config: dict):
    async with httpx.AsyncClient(timeout=30, headers=HEADERS, follow_redirects=True) as client:
        tasks = []
        for item in config.get("companies", []):
            source = (item.get("source") or "").lower()
            board = item.get("board") or item.get("site")
            if not board:
                continue
            if source == "greenhouse": tasks.append(_greenhouse(client, board))
            elif source == "lever": tasks.append(_lever(client, board))
            elif source == "ashby": tasks.append(_ashby(client, board))
        if not tasks:
            return []
        results = await asyncio.gather(*tasks, return_exceptions=True)
    jobs, errors = [], []
    for result in results:
        if isinstance(result, Exception): errors.append(f"{type(result).__name__}: {result}")
        else: jobs.extend(result)
    return jobs, errors
