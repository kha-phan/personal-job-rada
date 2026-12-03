from __future__ import annotations
import asyncio
import json
import re
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urljoin
import httpx

HEADERS = {"User-Agent": "PersonalJobRadar/1.0 (+public employer career listings)"}
TIMEOUT = httpx.Timeout(30.0, connect=10.0)

def _plain(value):
    if isinstance(value, list):
        value = " ".join(str(x) for x in value)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()

def _jobposting_objects(value):
    found = []
    if isinstance(value, list):
        for item in value:
            found.extend(_jobposting_objects(item))
    elif isinstance(value, dict):
        kind = value.get("@type", [])
        if isinstance(kind, str):
            kind = [kind]
        if "JobPosting" in kind:
            found.append(value)
        for key, item in value.items():
            if key != "@graph" and isinstance(item, (dict, list)):
                found.extend(_jobposting_objects(item))
    return found

def _normalise(item, *, company, source, title, location, description, url, job_id=None, posted_at="", salary="", remote=False, employment_type=""):
    return {
        "id": str(job_id or url or title),
        "title": _plain(title),
        "company": company,
        "location": _plain(location) or "Location not specified",
        "description": _plain(description),
        "url": url or item.get("careers_url", ""),
        "source": source + " · " + company,
        "posted_at": datetime.fromtimestamp(posted_at / 1000, timezone.utc).isoformat() if isinstance(posted_at, (int, float)) else (posted_at or ""),
        "tags": [_plain(employment_type)] if employment_type else [],
        "salary": _plain(salary),
        "work_arrangement": "remote" if remote else "unspecified",
        "job_type": "official"
    }

async def _json(client, url, *, params=None, method="GET", payload=None):
    last = None
    for attempt in range(4):
        try:
            response = await client.request(method, url, params=params, json=payload)
            if response.status_code in (408, 425, 429, 500, 502, 503, 504):
                last = httpx.HTTPStatusError(
                    f"Retryable HTTP {response.status_code}",
                    request=response.request,
                    response=response,
                )
                if attempt < 3:
                    retry_after = response.headers.get("Retry-After", "")
                    delay = min(2 ** attempt, 12)
                    if retry_after.isdigit():
                        delay = min(max(int(retry_after), 1), 30)
                    await asyncio.sleep(delay)
                    continue
                response.raise_for_status()
            response.raise_for_status()
            response.raise_for_status()
            return response.json()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last = exc
            if attempt < 3:
                await asyncio.sleep(min(2 ** attempt, 12))
    if last:
        raise last
    raise RuntimeError("ATS request failed without a response")

async def _greenhouse(client, item):
    company, board = item["company"], item["board"]
    data = await _json(client, f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", params={"content": "true"})
    return [_normalise(item, company=company, source="Greenhouse", title=x.get("title"), location=(x.get("location") or {}).get("name"), description=x.get("content"), url=x.get("absolute_url"), job_id=x.get("id"), posted_at=x.get("updated_at") or x.get("first_published"), employment_type=x.get("employment_type")) for x in data.get("jobs", [])]

async def _lever(client, item):
    company, site = item["company"], item["site"]
    host = item.get("api_host", "api.lever.co")
    data = await _json(client, f"https://{host}/v0/postings/{site}", params={"mode": "json"})
    return [_normalise(item, company=company, source="Lever", title=x.get("text"), location=(x.get("categories") or {}).get("location"), description=" ".join([x.get("descriptionPlain") or "", x.get("additionalPlain") or ""]), url=x.get("hostedUrl") or x.get("applyUrl"), job_id=x.get("id"), posted_at=x.get("createdAt"), salary=(x.get("salaryRange") or {}).get("currency","") + " " + str((x.get("salaryRange") or {}).get("min") or "") + "-" + str((x.get("salaryRange") or {}).get("max") or ""), employment_type=(x.get("categories") or {}).get("commitment")) for x in data]

async def _ashby(client, item):
    company, board = item["company"], item["board"]
    data = await _json(client, f"https://api.ashbyhq.com/posting-api/job-board/{board}", params={"includeCompensation": "true"})
    rows = data.get("jobs", []) if isinstance(data, dict) else data
    return [_normalise(item, company=company, source="Ashby", title=x.get("title"), location=x.get("location") or ("Remote" if x.get("isRemote") else ""), description=x.get("descriptionPlain") or x.get("descriptionHtml"), url=x.get("jobUrl") or x.get("applyUrl"), job_id=x.get("id"), posted_at=x.get("publishedAt"), salary=json.dumps(x.get("compensation")) if x.get("compensation") else "", remote=x.get("isRemote", False), employment_type=x.get("employmentType")) for x in rows]

async def _smartrecruiters(client, item):
    company, slug = item["company"], item["company_id"]
    jobs, offset, limit = [], 0, 100
    while True:
        data = await _json(client, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", params={"limit": limit, "offset": offset})
        rows = data.get("content", [])
        for x in rows:
            loc = x.get("location") or {}
            location = ", ".join(str(v) for v in [loc.get("city"), loc.get("region"), loc.get("country")] if v)
            detail = await _json(client, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{x.get('id')}")
            sections = (detail.get("jobAd") or {}).get("sections") or {}
            desc = " ".join(_plain(v.get("text")) for v in sections.values() if isinstance(v, dict))
            jobs.append(_normalise(item, company=company, source="SmartRecruiters", title=x.get("name"), location=location, description=desc, url=x.get("ref") or f"https://jobs.smartrecruiters.com/{slug}/{x.get('id')}", job_id=x.get("id"), posted_at=x.get("releasedDate"), employment_type=x.get("typeOfEmployment", {}).get("label") if isinstance(x.get("typeOfEmployment"), dict) else ""))
        offset += len(rows)
        if not rows or offset >= int(data.get("totalFound", 0)):
            break
    return jobs

def _find_facet_value(value, parent_parameter=""):
    if isinstance(value, list):
        for child in value:
            found = _find_facet_value(child, parent_parameter)
            if found:
                return found
    elif isinstance(value, dict):
        parameter = value.get("facetParameter") or value.get("parameter") or parent_parameter
        label = str(value.get("descriptor") or value.get("label") or value.get("name") or value.get("value") or "").strip().lower()
        identifier = value.get("id") or value.get("value")
        if parameter and identifier and label in ("vietnam", "viet nam"):
            return parameter, str(identifier)
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                found = _find_facet_value(child, parameter)
                if found:
                    return found
    return None

async def _amazon_jobs(client, item):
    url = "https://www.amazon.jobs/en/search.json"
    jobs, offset, limit = [], 0, 100
    while True:
        data = await _json(client, url, params={"base_query": "", "loc_query": "Vietnam", "country": "VNM", "offset": offset, "result_limit": limit, "sort": "recent"})
        rows = data.get("jobs", [])
        for x in rows:
            path = x.get("job_path") or ""
            if not path:
                continue
            description = " ".join(x.get(k) or "" for k in ("description", "basic_qualifications", "preferred_qualifications"))
            jobs.append(_normalise(item, company=item["company"], source="Amazon Jobs", title=x.get("title"), location=x.get("normalized_location") or x.get("location"), description=description, url=urljoin("https://www.amazon.jobs", path), job_id=x.get("id_icims") or x.get("id"), posted_at=x.get("posted_date"), employment_type=x.get("job_type") or "Full Time"))
        offset += len(rows)
        total = int(data.get("hits", 0) or 0)
        if not rows or offset >= total or len(rows) < limit:
            break
        await asyncio.sleep(0.5)
    return jobs

async def _workday(client, item):
    company, tenant, cluster, site = item["company"], item["tenant"], item.get("cluster", "wd5"), item["site"]
    base = f"https://{tenant}.{cluster}.myworkdayjobs.com"
    api_base = f"{base}/wday/cxs/{tenant}/{site}"
    list_url = f"{api_base}/jobs"
    first_payload = {"appliedFacets": item.get("applied_facets", {}), "limit": 20, "offset": 0, "searchText": ""}
    first = await _json(client, list_url, method="POST", payload=first_payload)
    facets = first.get("facets", [])
    vietnam_facet = _find_facet_value(facets)
    if vietnam_facet and not first_payload["appliedFacets"]:
        facet_name, facet_id = vietnam_facet
        first_payload["appliedFacets"] = {facet_name: [facet_id]}
        first = await _json(client, list_url, method="POST", payload=first_payload)
    jobs, offset, limit = [], 0, 20
    total = int(first.get("total", 0) or 0)
    page = first
    while True:
        rows = page.get("jobPostings", [])
        for x in rows:
            ext = x.get("externalPath") or ""
            job_url = f"{base}/{site}{ext}" if ext.startswith("/") else f"{base}/{site}/{ext}"
            loc = x.get("locationsText") or x.get("location") or ""
            requisition = (x.get("bulletFields") or [""])[0]
            description = " ".join(x.get("bulletFields") or [])
            job = _normalise(item, company=company, source="Workday", title=x.get("title"), location=loc, description=description, url=job_url, job_id=requisition or ext, posted_at=x.get("postedOn"), employment_type=x.get("timeType"))
            job["_external_path"] = ext
            jobs.append(job)
        offset += len(rows)
        if not rows or offset >= total or offset >= 2000:
            break
        await asyncio.sleep(0.5)
        payload = dict(first_payload, offset=offset)
        page = await _json(client, list_url, method="POST", payload=payload)
    # Enrich only likely Vietnam software roles. A detail endpoint may rate-limit;
    # keep the public list record rather than dropping the entire company feed.
    for job in jobs:
        external_path = job.pop("_external_path", "")
        location_text = job.get("location", "").lower()
        title_text = job.get("title", "").lower()
        likely_vietnam = any(term in location_text for term in ("vietnam", "viet nam", "ho chi minh", "hanoi", "ha noi"))
        likely_role = any(term in title_text for term in ("software", "backend", "python", "platform", "machine learning", "ai engineer", "data engineer"))
        if not external_path or not likely_vietnam or not likely_role:
            continue
        await asyncio.sleep(1.0)
        try:
            detail = await _json(client, f"{api_base}{external_path}")
            info = detail.get("jobPostingInfo", {})
            if info:
                job["description"] = _plain(info.get("jobDescription") or job["description"])
                job["location"] = _plain(info.get("location") or job["location"])
                job["posted_at"] = info.get("startDate") or job["posted_at"]
                job["salary"] = _plain(info.get("compensation") or job["salary"])
                if info.get("externalUrl"):
                    job["url"] = info["externalUrl"]
        except httpx.HTTPStatusError:
            # Keep list-level title/location/apply URL; do not bypass anti-bot controls.
            continue
    return jobs

async def _career_page(client, item):
    response = await client.get(item["careers_url"])
    response.raise_for_status()
    scripts = re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', response.text, re.I | re.S)
    postings = []
    for script in scripts:
        try:
            postings.extend(_jobposting_objects(json.loads(script.strip())))
        except (ValueError, TypeError):
            continue
    jobs = []
    for x in postings:
        loc = x.get("jobLocation") or x.get("applicantLocationRequirements") or {}
        if isinstance(loc, list):
            loc = loc[0] if loc else {}
        address = loc.get("address", {}) if isinstance(loc, dict) else {}
        if isinstance(address, dict):
            location = ", ".join(str(v) for v in [address.get("addressLocality"), address.get("addressRegion"), address.get("addressCountry")] if v)
        else:
            location = _plain(loc)
        org = x.get("hiringOrganization") or {}
        jobs.append(_normalise(item, company=_plain(org.get("name") or item["company"]), source="Official careers", title=x.get("title"), location=location, description=x.get("description"), url=x.get("url") or x.get("sameAs") or item["careers_url"], job_id=x.get("identifier"), posted_at=x.get("datePosted"), remote="TELECOMMUTE" in str(x.get("jobLocationType", "")).upper(), employment_type=x.get("employmentType")))
    return jobs

async def _fetch_one(client, item):
    source = (item.get("source") or "career_page").lower()
    if source == "greenhouse":
        return await _greenhouse(client, item)
    if source == "lever":
        return await _lever(client, item)
    if source == "ashby":
        return await _ashby(client, item)
    if source == "smartrecruiters":
        return await _smartrecruiters(client, item)
    if source == "workday":
        return await _workday(client, item)
    if source == "amazon_jobs":
        return await _amazon_jobs(client, item)
    return await _career_page(client, item)

async def fetch_company_jobs(config):
    limits = httpx.Limits(max_connections=8, max_keepalive_connections=4)
    semaphore = asyncio.Semaphore(2)
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=HEADERS, follow_redirects=True, limits=limits) as client:
        async def limited(item):
            async with semaphore:
                return await _fetch_one(client, item)
        tasks = [(item["company"], limited(item)) for item in config.get("companies", [])]
        results = await asyncio.gather(*(task for _, task in tasks), return_exceptions=True)
    jobs, errors, statuses = [], [], {}
    for (company, _), result in zip(tasks, results):
        if isinstance(result, Exception):
            message = f"{company}: {type(result).__name__}: {str(result)[:240]}"
            errors.append(message)
            blocked = isinstance(result, httpx.HTTPStatusError) and result.response is not None and result.response.status_code in (403, 429)
            statuses[company] = {"status": "blocked" if blocked else "error", "jobs": 0, "error": message}
        else:
            jobs.extend(result)
            source = next((x.get("source", "career_page").lower() for x in config.get("companies", []) if x.get("company") == company), "career_page")
            empty_status = "no_structured_data" if source == "career_page" else "no_openings"
            statuses[company] = {"status": "ok" if result else empty_status, "jobs": len(result), "sample": [{"title": x.get("title", ""), "location": x.get("location", "")} for x in result[:5]]}
    return jobs, errors, statuses
