from __future__ import annotations
import asyncio
import json
import re
import httpx
from html import unescape

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; PersonalJobRadar/1.0; public careers page reader)"}

def _plain(value):
    if isinstance(value, list):
        value = " ".join(str(x) for x in value)
    return re.sub(r"\\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()

def _jobposting_objects(value):
    found=[]
    if isinstance(value, list):
        for item in value: found.extend(_jobposting_objects(item))
    elif isinstance(value, dict):
        kind=value.get("@type", [])
        if isinstance(kind,str): kind=[kind]
        if "JobPosting" in kind: found.append(value)
        graph=value.get("@graph")
        if graph: found.extend(_jobposting_objects(graph))
        for key,item in value.items():
            if key not in ("@graph",): 
                if isinstance(item,(dict,list)): found.extend(_jobposting_objects(item))
    return found

async def _career_page(client: httpx.AsyncClient, item: dict):
    url=item.get("careers_url")
    if not url: return []
    response=await client.get(url)
    response.raise_for_status()
    html=response.text
    scripts=re.findall(r'<script[^>]+type=["\\']application/ld\\+json["\\'][^>]*>(.*?)</script>',html,re.I|re.S)
    postings=[]
    for script in scripts:
        try: postings.extend(_jobposting_objects(json.loads(script.strip())))
        except (ValueError,TypeError): continue
    jobs=[]
    for x in postings:
        loc=x.get("jobLocation") or x.get("applicantLocationRequirements") or {}
        if isinstance(loc,list): loc=loc[0] if loc else {}
        address=loc.get("address",{}) if isinstance(loc,dict) else {}
        location=", ".join(str(v) for v in [address.get("addressLocality"),address.get("addressRegion"),address.get("addressCountry")] if v) if isinstance(address,dict) else _plain(loc)
        org=x.get("hiringOrganization") or {}
        jobs.append({
            "id":x.get("identifier",{}).get("value") if isinstance(x.get("identifier"),dict) else x.get("identifier"),
            "title":_plain(x.get("title")),
            "company":_plain(org.get("name") or item.get("company")),
            "location":location or "Location not specified",
            "description":_plain(x.get("description")),
            "url":x.get("url") or x.get("sameAs") or url,
            "source":"Official careers · "+str(item.get("company")),
            "posted_at":x.get("datePosted") or "",
            "tags":[_plain(x.get("employmentType"))],
            "salary":"",
            "work_arrangement":"remote" if "TELECOMMUTE" in str(x.get("jobLocationType","")).upper() else "unspecified"
        })
    return jobs

async def _greenhouse(client: httpx.AsyncClient, board: str, company: str):
    response=await client.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs",params={"content":"true"})
    response.raise_for_status()
    return [{"id":x.get("id"),"title":x.get("title",""),"company":company,"location":(x.get("location") or {}).get("name","Location not specified"),"description":x.get("content",""),"url":x.get("absolute_url",""),"source":"Greenhouse · "+company,"posted_at":x.get("updated_at") or x.get("first_published"),"tags":[],"salary":""} for x in response.json().get("jobs",[])]

async def _lever(client: httpx.AsyncClient, site: str, company: str):
    response=await client.get(f"https://api.lever.co/v0/postings/{site}",params={"mode":"json"})
    response.raise_for_status()
    return [{"id":x.get("id"),"title":x.get("text",""),"company":company,"location":((x.get("categories") or {}).get("location") or "Location not specified"),"description":" ".join([x.get("descriptionPlain") or "",x.get("additionalPlain") or ""]),"url":x.get("hostedUrl") or x.get("applyUrl") or "","source":"Lever · "+company,"posted_at":x.get("createdAt"),"tags":[((x.get("categories") or {}).get("team") or "")],"salary":""} for x in response.json()]

async def _ashby(client: httpx.AsyncClient, board: str, company: str):
    response=await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    response.raise_for_status()
    return [{"id":x.get("id"),"title":x.get("title",""),"company":company,"location":x.get("location") or ("Remote" if x.get("isRemote") else "Location not specified"),"description":x.get("descriptionPlain") or x.get("descriptionHtml") or "","url":x.get("jobUrl") or x.get("applyUrl") or "","source":"Ashby · "+company,"posted_at":x.get("publishedAt"),"tags":[x.get("team") or ""],"salary":"","work_arrangement":"remote" if x.get("isRemote") else "unspecified"} for x in response.json().get("jobs",[])]

async def fetch_company_jobs(config: dict):
    timeout=httpx.Timeout(25.0,connect=10.0)
    async with httpx.AsyncClient(timeout=timeout,headers=HEADERS,follow_redirects=True) as client:
        tasks=[]
        for item in config.get("companies",[]):
            source=(item.get("source") or "career_page").lower()
            company=item.get("company") or "Company"
            if source=="career_page": tasks.append((company,_career_page(client,item)))
            elif source=="greenhouse" and item.get("board"): tasks.append((company,_greenhouse(client,item["board"],company)))
            elif source=="lever" and item.get("site"): tasks.append((company,_lever(client,item["site"],company)))
            elif source=="ashby" and item.get("board"): tasks.append((company,_ashby(client,item["board"],company)))
        results=await asyncio.gather(*(task for _,task in tasks),return_exceptions=True)
    jobs,errors=[],[]
    for (company,_),result in zip(tasks,results):
        if isinstance(result,Exception): errors.append(f"{company}: {type(result).__name__}: {result}")
        else: jobs.extend(result)
    return jobs,errors
