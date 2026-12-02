from __future__ import annotations
import re
from html import unescape

SKILL_ALIASES = {
    "aws": ["aws", "amazon web services"], "kubernetes": ["kubernetes", "k8s"],
    "postgresql": ["postgresql", "postgres"], "distributed systems": ["distributed systems", "distributed architecture"],
    "event-driven architecture": ["event-driven", "event driven", "event based"],
    "microservices": ["microservices", "micro-services"], "rest": ["rest api", "restful"],
    "ci/cd": ["ci/cd", "continuous integration", "continuous delivery"],
    "openai api": ["openai", "gpt api"], "vertex ai": ["vertex ai", "google vertex"]
}
ROLE_TERMS = ("backend", "back-end", "software engineer", "software developer", "platform", "api engineer", "ai engineer")
SENIOR_TERMS = ("senior", "sr.", "lead", "staff", "principal", "tech lead")

def clean_text(value):
    value = unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", value).strip().lower()

def contains(text, phrase):
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])", text))

def score_job(job, profile):
    title = clean_text(job.get("title")); description = clean_text(job.get("description"))
    location = clean_text(job.get("location")); tags = clean_text(" ".join(job.get("tags") or []))
    full = " ".join((title, description, location, tags))
    skills = [skill for skill in profile.get("skills", []) if any(contains(full, alias) for alias in SKILL_ALIASES.get(skill.lower(), [skill.lower()]))]
    target = next((item for item in profile.get("target_titles", []) if contains(title, item)), None)
    role = any(term in title for term in ROLE_TERMS); senior = any(term in title for term in SENIOR_TERMS)
    remote = any(term in location for term in ("remote", "worldwide", "anywhere", "distributed"))
    location_fit = remote or any(clean_text(place) in location for place in profile.get("locations", []))
    preferred = [word for word in profile.get("preferred_keywords", []) if contains(full, word)]
    excluded = [word for word in profile.get("excluded_keywords", []) if contains(title + " " + description[:2500], word)]
    skill_score = min(35, round(35 * len(skills) / max(1, min(12, len(profile.get("skills", []))))))
    role_score = 25 if target else (17 if role else 5)
    senior_score = 15 if senior else (5 if "engineer" in title else 0)
    location_score = 15 if location_fit else 4
    domain_score = min(10, len(preferred) * 2)
    score = max(0, min(100, skill_score + role_score + senior_score + location_score + domain_score - (35 if excluded else 0)))
    reasons = []
    if skills: reasons.append("Matched skills: " + ", ".join(skills[:7]))
    if target: reasons.append("Target title match: " + target)
    elif role: reasons.append("Relevant engineering role")
    if senior: reasons.append("Senior/lead-level signal")
    if location_fit: reasons.append("Remote/location preference match")
    if preferred: reasons.append("Relevant domain: " + ", ".join(preferred[:4]))
    if excluded: reasons.append("Potential exclusion keyword: " + ", ".join(excluded))
    gaps = [skill for skill in profile.get("skills", []) if skill not in skills][:8]
    return score, reasons, gaps, {"skills": skill_score, "role": role_score, "seniority": senior_score, "location": location_score, "domain": domain_score}
