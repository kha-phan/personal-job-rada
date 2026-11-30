import httpx

async def fetch_jobs():
    async with httpx.AsyncClient(timeout=30, headers={"User-Agent": "PersonalJobRadar/0.1"}, follow_redirects=True) as client:
        response = await client.get("https://remoteok.com/api")
        response.raise_for_status()
        data = response.json()
    return [item for item in data if isinstance(item, dict) and item.get("id")]
