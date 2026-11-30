import asyncio, json, re
from datetime import datetime, timezone
from pathlib import Path
import yaml
from backend.sources.remoteok import fetch_jobs as fetch_remoteok
from backend.sources.wwr import fetch_jobs as fetch_wwr
from backend.processors.matcher import score_job

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "data"

def normalize_remoteok(raw):
    return {"id": "remoteok-" + str(raw.get("id")), "title": raw.get("position", ""), "company": raw.get("company", ""), "location": raw.get("location") or "Remote (unspecified)", "description": re.sub(r"<[^>]+>", " ", raw.get("description") or ""), "url": raw.get("url") or "", "source": "RemoteOK", "posted_at": raw.get("date", ""), "tags": raw.get("tags") or [], "salary": raw.get("salary") or ""}

def normalize_wwr(raw):
    raw["id"] = "wwr-" + str(raw.get("id") or raw.get("url"))
    return raw

async def main():
    profile = yaml.safe_load((ROOT / "backend/config/profile.yaml").read_text())["candidate"]
    results = await asyncio.gather(fetch_remoteok(), asyncio.to_thread(fetch_wwr), return_exceptions=True)
    jobs, errors = {}, []
    for idx, result in enumerate(results):
        if isinstance(result, Exception):
            errors.append("source_" + str(idx) + ": " + str(result)); continue
        for raw in result:
            job = normalize_remoteok(raw) if idx == 0 else normalize_wwr(raw)
            key = (job.get("url") or job.get("id") or "").strip().lower()
            if not key: continue
            job["score"], job["match_reasons"], job["skill_gaps"] = score_job(job, profile)
            jobs[key] = job
    OUT.mkdir(parents=True, exist_ok=True)
    ordered = sorted(jobs.values(), key=lambda x: (x.get("score", 0), x.get("posted_at", "")), reverse=True)
    (OUT / "jobs.json").write_text(json.dumps(ordered, ensure_ascii=False, indent=2))
    (OUT / "metadata.json").write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "job_count": len(ordered), "sources": ["RemoteOK", "We Work Remotely"], "errors": errors}, indent=2))
    print("Wrote", len(ordered), "jobs")

if __name__ == "__main__": asyncio.run(main())
