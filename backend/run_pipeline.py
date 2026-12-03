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
from backend.sources.jobicy import fetch_jobs as fetch_jobicy
from backend.sources.company_boards import fetch_company_jobs
from backend.processors.matcher import score_job
from backend.processors.eligibility import assess_vietnam_eligibility, is_relevant_role
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"frontend"/"public"/"data"
def normalize(raw,source,company_name=None):
    job=dict(raw)
    if source=="RemoteOK":
        job["title"]=job.get("position") or job.get("title") or ""
        job["company"]=job.get("company") or company_name or "Company not listed"
        job["location"]=job.get("location") or "Remote (eligibility not specified)"
        job["posted_at"]=job.get("date") or job.get("posted_at") or ""
        job["id"]="remoteok-"+str(job.get("id") or job.get("url") or "")
    else:
        job["id"]=str(job.get("id") or job.get("url") or "")
        job["title"]=job.get("title") or ""
        job["company"]=job.get("company") or company_name or "Company not listed"
        job["location"]=job.get("location") or "Location not specified"
        job["posted_at"]=job.get("posted_at") or job.get("created_at") or ""
    job["source"]=job.get("source") or source
    job["description"]=re.sub(r"<[^>]+>"," ",job.get("description") or "")
    job["url"]=job.get("url") or ""; job["tags"]=job.get("tags") or []; job["salary"]=job.get("salary") or ""
    return job
async def safe_call(name,awaitable):
    try: return name,await awaitable,None
    except Exception as exc: return name,[],f"{name}: {type(exc).__name__}: {exc}"
async def main():
    profile=yaml.safe_load((ROOT/"backend/config/profile.yaml").read_text())["candidate"]
    cfg=yaml.safe_load((ROOT/"backend/config/companies.yaml").read_text()) or {}
    results=await asyncio.gather(
      safe_call("RemoteOK",fetch_remoteok()),safe_call("We Work Remotely",asyncio.to_thread(fetch_wwr)),
      safe_call("Remotive",fetch_remotive()),safe_call("Arbeitnow",fetch_arbeitnow()),
      safe_call("Himalayas",fetch_himalayas()),safe_call("Jobicy",fetch_jobicy()),safe_call("Company boards",fetch_company_jobs(cfg)))
    jobs={}; official_jobs={}; errors=[]; raw_counts={}; eligible_counts={}; excluded_counts={}; role_excluded_counts={}; excluded_reasons={}; official_excluded=0; official_statuses={}; official_eligible_counts={}; official_role_excluded={}; official_location_excluded={}
    for name,result,error in results:
        if error:
            errors.append(error)
            raw_jobs=[]
            if name=="Company boards": errors.append("Company boards source unavailable; continuing with other feeds.")
        elif name=="Company boards":
            if isinstance(result, tuple):
                raw_jobs,board_errors,official_statuses=result
                errors.extend(board_errors)
            else:
                raw_jobs=result
        else:
            raw_jobs=result
        raw_counts[name]=len(raw_jobs); eligible_counts[name]=excluded_counts[name]=role_excluded_counts[name]=0
        for raw in raw_jobs:
            job=normalize(raw,name)
            if not job["url"] or not job["title"]: continue
            eligible,reason=assess_vietnam_eligibility(job)
            if not eligible:
                if name=="Company boards":
                    official_location_excluded[job.get("company","Unknown")]=official_location_excluded.get(job.get("company","Unknown"),0)+1
                excluded_counts[name]+=1
                excluded_reasons[reason]=excluded_reasons.get(reason,0)+1
                continue
            if not is_relevant_role(job):
                if name=="Company boards":
                    official_role_excluded[job.get("company","Unknown")]=official_role_excluded.get(job.get("company","Unknown"),0)+1
                role_excluded_counts[name]+=1
                continue
            eligible_counts[name]+=1
            key=job["url"].split("?")[0].rstrip("/").lower()
            if name=="Company boards":
                company_key=job.get("company","Unknown")
                official_eligible_counts[company_key]=official_eligible_counts.get(company_key,0)+1
                if key in official_jobs: continue
                score,reasons,gaps,breakdown=score_job(job,profile)
                job.update({"score":score,"match_reasons":reasons,"skill_gaps":gaps,"score_breakdown":breakdown,"sources":[name],"vietnam_eligible":True,"eligibility_reason":reason,"job_type":"official"})
                official_jobs[key]=job
                continue
            if key in jobs:
                jobs[key]["sources"]=sorted(set(jobs[key].get("sources",[jobs[key]["source"]]))|{name})
                if len(job["description"])>len(jobs[key]["description"]): jobs[key]["description"]=job["description"]
                continue
            score,reasons,gaps,breakdown=score_job(job,profile)
            job.update({"score":score,"match_reasons":reasons,"skill_gaps":gaps,"score_breakdown":breakdown,"sources":[name],"vietnam_eligible":True,"eligibility_reason":reason})
            jobs[key]=job
    ordered=sorted(jobs.values(),key=lambda j:(int(j.get("score") or 0),str(j.get("posted_at") or "")),reverse=True)
    official_ordered=sorted(official_jobs.values(),key=lambda j:(int(j.get("score") or 0),str(j.get("posted_at") or "")),reverse=True)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"jobs.json").write_text(json.dumps(ordered,ensure_ascii=False,indent=2))
    (OUT/"official_jobs.json").write_text(json.dumps(official_ordered,ensure_ascii=False,indent=2))
    (OUT/"metadata.json").write_text(json.dumps({"updated_at":datetime.now(timezone.utc).isoformat(),"job_count":len(ordered),"official_job_count":len(official_ordered),"official_company_count":len({j.get("company") for j in official_ordered}),"raw_source_counts":raw_counts,"source_counts":eligible_counts,"excluded_source_counts":excluded_counts,"excluded_role_counts":role_excluded_counts,"excluded_reason_counts":excluded_reasons,"sources":[k for k,v in eligible_counts.items() if v and k!="Company boards"],"official_source_counts":{"Official company careers":len(official_ordered)},"official_company_status":{name:{**status,"eligible":official_eligible_counts.get(name,0),"excluded_location":official_location_excluded.get(name,0),"excluded_role":official_role_excluded.get(name,0)} for name,status in official_statuses.items()},"eligibility_policy":"Vietnam location or remote explicitly open to Vietnam, APAC/Asia or worldwide. Generic remote is excluded.","errors":errors},ensure_ascii=False,indent=2))
    print("Published",len(ordered),"Vietnam-eligible relevant engineering jobs; excluded",sum(excluded_counts.values()),"location and",sum(role_excluded_counts.values()),"role mismatches")
    if not ordered: raise RuntimeError("No explicitly Vietnam-eligible jobs found; do not publish an empty feed.")
if __name__=="__main__": asyncio.run(main())
