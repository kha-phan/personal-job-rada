import re

def score_job(job, profile):
    text = " ".join(str(job.get(k) or "") for k in ("title", "description", "company", "location")).lower()
    title = (job.get("title") or "").lower()
    skills = [s for s in profile.get("skills", []) if re.search(r"\\b" + re.escape(s.lower()) + r"\\b", text)]
    titles = profile.get("target_titles", []) + profile.get("secondary_titles", [])
    title_match = next((t for t in titles if t.lower() in title), None)
    location = (job.get("location") or "").lower()
    location_match = any(x.lower() in location for x in profile.get("locations", [])) or any(x in location for x in ("remote", "worldwide", "anywhere"))
    senior = any(x in title for x in ("senior", "lead", "staff", "principal"))
    preferred = [k for k in profile.get("preferred_keywords", []) if k.lower() in text]
    score = min(100, round(30 * len(skills) / max(1, min(10, len(profile.get("skills", [])))) * 3 + (25 if title_match else 0) + (15 if senior else 0) + (15 if location_match else 0) + min(15, len(preferred) * 3)))
    reasons = (["Skill overlap: " + ", ".join(skills[:6])] if skills else [])
    if title_match: reasons.append("Relevant title: " + title_match)
    if location_match: reasons.append("Location/work arrangement may fit")
    if senior: reasons.append("Senior-level title")
    gaps = [s for s in profile.get("skills", []) if s.lower() not in text][:8]
    return score, reasons, gaps
