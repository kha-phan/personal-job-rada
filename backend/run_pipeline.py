from __future__ import annotations
import asyncio, json, re
from datetime import datetime, timezone
from pathlib import Path
import yaml
from backend.sources.remoteok import fetch_jobs as fetch_remoteok
from backend.sources.wwr import fetch_jobs as fetch_wwr
from backend.sources.remotive import fetch_jobs as fetch_remotive
from backend.sources.arbeitnow import fetch_jobs as fetch_arbeitnow
from backend.sources.himalayas import fetch_jobs as fetch_himalayas
from backend.sources.company_boards import fetch_company_jobs
from backend.processors.matcher import score_job

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"frontend"/"public"/"data"

def normalize(raw, source, company_name=None):
    job=dict(raw)
    if source == "RemoteOK":
        job["title"] = job.get("position") or job.get("title") or ""
        job["company"] = job.get("company") or company_name or "Company not listed"
        job["location"] = job.get("location") or "Remote (eligibility not specified)"
        job["posted_at"] = job.get("date") or job.get("posted_at") or ""
        job["salary"] = job.get("salary") or ""
        job["url"] = job.get("url") or ""
        job["id"] = "remoteok-" + str(job.get("id") or job["url"])
    else:
        job["id"] = str(job.get("id") or job.get("url") or "")
        job["title"] = job.get("title") or ""
        job["company"] = job.get("company") or company_name or "Company not listed"
        job["location"] = job.get("location") or "Location not specified"
        job["posted_at"] = job.get("posted_at") or job.get("created_at") or ""
        job["salary"] = job.get("salary") or ""
    job["source"] = job.get("source") or source
    job["description"] = re.sub(r"<[^>]+>", " ", job.get("description") or "")
    job["url"] = job.get("url") or ""
    job["tags"] = job.get("tags") or []
    return job

async def safe_call(name, awaitable):
    try:
        return name, await awaitable, None
    except Exception as exc:
        return name, [], f"{name}: {type(exc).__name__}: {exc}"

async def main():
    profile=yaml.safe_load((ROOT/"backend/config/profile.yaml").read_text())["candidate"]
    company_cfg=yaml.safe_load((ROOT/"backend/config/companies.yaml").read_text()) or {}
    calls=[
        safe_call("RemoteOK", fetch_remoteok()),
        safe_call("We Work Remotely", asyncio.to_thread(fetch_wwr)),
        safe_call("Remotive", fetch_remotive()),
        safe_call("Arbeitnow", fetch_arbeitnow()),
        safe_call("Himalayas", fetch_himalayas()),
        safe_call("Company boards", fetch_company_jobs(company_cfg))
    ]
    results=await asyncio.gather(*calls)
    jobs={}; errors=[]; counts={}
    for name, result, error in results:
        if error:
            errors.append(error); counts[name]=0; continue
        if name == "Company boards":
            raw_jobs, board_errors = result
            errors.extend(board_errors)
        else:
            raw_jobs=result
        counts[name]=0
        for raw in raw_jobs:
            job=normalize(raw, name)
            if not job["url"] or not job["title"]:
                continue
            key=job["url"].split("?")[0].rstrip("/").lower()
            if key in jobs:
                existing=jobs[key]
                existing["sources"]=sorted(set(existing.get("sources", [existing.get("source")])) | {name})
                if len(job.get("description", "")) > len(existing.get("description", "")):
                    existing["description"]=job["description"]
                continue
            score,reasons,gaps,breakdown=score_job(job, profile)
            job.update({"score":score,"match_reasons":reasons,"skill_gaps":gaps,"score_breakdown":breakdown,"sources":[name]})
            jobs[key]=job
            counts[name]+=1
    ordered=sorted(jobs.values(), key=lambda x:(x.get("score",0), x.get("posted_at") or ""), reverse=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/"jobs.json").write_text(json.dumps(ordered, ensure_ascii=False, indent=2))
    (OUT/"metadata.json").write_text(json.dumps({
        "updated_at":datetime.now(timezone.utc).isoformat(),
        "job_count":len(ordered), "source_counts":counts,
        "sources":[name for name,count in counts.items() if count>0], "errors":errors
    }, ensure_ascii=False, indent=2))
    print(f"Wrote {len(ordered)} unique jobs; errors={len(errors)}; sources={counts}")
    if not ordered:
        raise RuntimeError("No jobs were collected from any source; refusing to publish an empty feed.")

if __name__=="__main__":
    asyncio.run(main())
