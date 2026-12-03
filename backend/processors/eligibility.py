from __future__ import annotations
import re
from html import unescape

def _text(value):
    if isinstance(value, (list, tuple)):
        value = " ".join(str(x) for x in value)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip().lower()

VN = ("vietnam", "viet nam", "vnm", "ho chi minh", "hanoi", "ha noi", "da nang", "danang")
ASIA_LOCATIONS = ("asia", "apac", "asia pacific", "asia-pacific", "southeast asia", "south east asia")
GLOBAL_LOCATIONS = ("worldwide", "global", "anywhere", "all locations", "all countries")
REMOTE = ("remote", "work from home", "work remotely", "distributed")
GLOBAL_EXPLICIT = (
    r"we hire worldwide", r"we recruit worldwide", r"hire candidates worldwide",
    r"open to candidates worldwide", r"open to applicants worldwide",
    r"accept applications worldwide", r"work from anywhere in the world",
    r"open to all countries", r"candidates from any country",
    r"eligible to work from any country"
)
DENY = (
    r"us only", r"usa only", r"united states only", r"canada only", r"uk only",
    r"europe only", r"must be (?:based|located|resident) in (?:the )?(?:us|usa|united states|canada|uk|united kingdom|germany|france|australia)",
    r"only (?:open|available) to (?:applicants|candidates|residents) in (?:the )?(?:us|usa|united states|canada|uk|united kingdom|europe|germany|france|australia)",
    r"must be authorized to work in (?:the )?(?:us|usa|united states|canada|uk|united kingdom)"
)

def assess_vietnam_eligibility(job):
    loc = _text(job.get("location"))
    desc = _text(job.get("description"))
    title = _text(job.get("title"))
    if any(re.search(p, loc + " " + title) for p in DENY):
        return False, "Excluded: role is restricted to another country."
    if any(x in loc for x in VN):
        return True, "Eligible: job location is Vietnam."
    remote = any(x in loc for x in REMOTE)
    if not remote and not any(x in loc for x in ASIA_LOCATIONS + GLOBAL_LOCATIONS):
        return False, "Excluded: job location is outside Vietnam or not specified."
    if any(x in loc for x in ASIA_LOCATIONS):
        return True, "Eligible: location explicitly includes Asia / APAC."
    if any(x in loc for x in GLOBAL_LOCATIONS):
        return True, "Eligible: location explicitly allows worldwide / any location."
    if remote and any(re.search(p, desc[:6000]) for p in GLOBAL_EXPLICIT):
        return True, "Eligible: employer explicitly states it hires worldwide."
    if remote and any(x in desc[:6000] for x in ("remote in vietnam", "based in vietnam", "candidates in vietnam", "applicants in vietnam", "vietnam is an eligible location")):
        return True, "Eligible: description explicitly includes Vietnam-based candidates."
    return False, "Excluded: generic remote listing without explicit Vietnam/worldwide hiring scope."

def is_relevant_role(job):
    title = _text(job.get("title"))
    if any(word in title for word in ("interviewer", "accountant", "sales", "copywriter", "writer", "office assistant", "recruiter")):
        return False
    terms = (
        "software engineer", "software developer", "software development engineer", "backend", "back-end",
        "python engineer", "python developer", "ai engineer", "machine learning engineer",
        "ml engineer", "platform engineer", "site reliability", " sre", "devops engineer",
        "infrastructure engineer", "data engineer", "full-stack engineer", "full stack engineer",
        "full-stack developer", "full stack developer", "api engineer",
        "quantitative developer", "quant developer"
    )
    return any(term in title for term in terms)
