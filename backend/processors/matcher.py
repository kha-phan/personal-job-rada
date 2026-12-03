from __future__ import annotations

import re
from html import unescape

SKILL_ALIASES = {
    "python": ["python"], "fastapi": ["fastapi"], "django": ["django"],
    "flask": ["flask"], "rest": ["rest api", "restful", "rest endpoints"],
    "microservices": ["microservices", "micro-service"],
    "aws": ["aws", "amazon web services"], "lambda": ["aws lambda", "lambda"],
    "sqs": ["sqs", "simple queue service"], "sns": ["sns", "simple notification service"],
    "rds": ["rds", "relational database service"], "dynamodb": ["dynamodb", "dynamo db"],
    "kafka": ["kafka"], "mongodb": ["mongodb", "mongo db"],
    "docker": ["docker", "containerization"], "kubernetes": ["kubernetes", "k8s"],
    "sql": ["sql"], "postgresql": ["postgresql", "postgres"],
    "distributed systems": ["distributed systems", "distributed architecture"],
    "event-driven architecture": ["event-driven", "event driven", "event based"],
    "system design": ["system design", "software architecture"],
    "openai api": ["openai", "gpt api"], "vertex ai": ["vertex ai", "google vertex"],
    "ci/cd": ["ci/cd", "continuous integration", "continuous delivery"],
}

SENIORITY_WORDS = ("senior", "sr.", "lead", "staff", "principal", "tech lead", "engineering manager")
JUNIOR_WORDS = ("junior", "jr.", "entry level", "graduate", "intern", "internship")
ROLE_GROUPS = {
    "backend": ("backend", "back-end", "server-side", "api engineer", "python developer"),
    "software": ("software engineer", "software developer", "application engineer"),
    "platform": ("platform engineer", "site reliability", "sre", "infrastructure engineer", "devops"),
    "ai": ("ai engineer", "machine learning engineer", "ml engineer", "llm engineer"),
    "data": ("data engineer", "analytics engineer"),
}
RESPONSIBILITY_GROUPS = {
    "backend_services": ("backend", "api", "service", "microservice", "rest"),
    "architecture": ("architecture", "system design", "scalab", "distributed", "event-driven"),
    "cloud_infrastructure": ("aws", "cloud", "kubernetes", "docker", "infrastructure"),
    "data_storage": ("database", "sql", "postgres", "dynamodb", "mongodb", "data model"),
    "production_quality": ("production", "reliability", "monitoring", "testing", "observability", "performance"),
}
GENERIC_TITLE_WORDS = {"senior", "sr", "lead", "staff", "principal", "engineer", "software", "developer", "the", "and"}

def clean_text(value):
    if isinstance(value, (list, tuple, set)):
        value = " ".join(str(x) for x in value)
    value = unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", value).strip().lower()

def contains(text, phrase):
    phrase = phrase.lower().strip()
    if not phrase:
        return False
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text))

def _matched_skills(text, skills):
    matched = []
    for skill in skills:
        aliases = SKILL_ALIASES.get(skill.lower(), [skill.lower()])
        if any(contains(text, alias) for alias in aliases):
            matched.append(skill)
    return matched

def _title_role_score(title, profile):
    target_titles = profile.get("target_titles", [])
    title_tokens = set(re.findall(r"[a-z0-9+#.]+", title)) - GENERIC_TITLE_WORDS
    best_overlap = 0.0
    for target in target_titles:
        target_tokens = set(re.findall(r"[a-z0-9+#.]+", clean_text(target))) - GENERIC_TITLE_WORDS
        if target_tokens:
            best_overlap = max(best_overlap, len(title_tokens & target_tokens) / len(target_tokens))
    if best_overlap >= 0.65:
        return 25, "Strong target-title alignment"
    if best_overlap >= 0.4:
        return 21, "Related target-title alignment"
    for family, terms in ROLE_GROUPS.items():
        if any(term in title for term in terms):
            if family in ("backend", "software", "ai"):
                return 19, "Relevant engineering role family: " + family
            if family == "platform":
                return 16, "Adjacent platform/SRE role family"
            if family == "data":
                return 13, "Adjacent data engineering role"
    return 0, None

def score_job(job, profile):
    title = clean_text(job.get("title"))
    description = clean_text(job.get("description"))
    location = clean_text(job.get("location"))
    tags = clean_text(job.get("tags") or [])
    full = " ".join((title, description, location, tags))
    core = profile.get("core_skills") or profile.get("skills", [])
    adjacent = profile.get("adjacent_skills", [])
    core_hits = _matched_skills(full, core)
    adjacent_hits = _matched_skills(full, [x for x in adjacent if x not in core_hits])
    skill_points = round(22 * len(core_hits) / max(1, len(core))) + round(8 * len(adjacent_hits) / max(1, len(adjacent)))
    role_points, role_reason = _title_role_score(title, profile)

    is_senior = any(word in title for word in SENIORITY_WORDS)
    is_junior = any(word in title for word in JUNIOR_WORDS)
    seniority_points = 15 if is_senior else (0 if is_junior else 9)
    years_match = re.search(r"(?:minimum|min\.?|at least|\+)\s*(\d+)\s*(?:\+\s*)?years?", description)
    if years_match and int(years_match.group(1)) > int(profile.get("experience_years", 0) or 0):
        seniority_points = max(0, seniority_points - 5)

    responsibility_hits = [name for name, terms in RESPONSIBILITY_GROUPS.items() if any(term in description for term in terms)]
    responsibility_points = round(20 * len(responsibility_hits) / len(RESPONSIBILITY_GROUPS))
    preferred = [word for word in profile.get("preferred_keywords", []) if contains(full, word)]
    domain_points = min(5, len(preferred))
    location_fit = bool(job.get("vietnam_eligible")) or any(clean_text(place) in location for place in profile.get("locations", []))
    location_points = 5 if location_fit else 0

    excluded = [word for word in profile.get("excluded_keywords", []) if contains(title + " " + description[:4000], word)]
    penalty = 20 if excluded else 0
    breakdown = {
        "skills": skill_points, "role": role_points, "seniority": seniority_points,
        "responsibilities": responsibility_points, "domain": domain_points,
        "location": location_points, "penalty": -penalty,
    }
    score = max(0, min(100, sum(breakdown.values())))
    reasons = []
    if core_hits:
        reasons.append("Core skills evidenced: " + ", ".join(core_hits[:6]))
    if adjacent_hits:
        reasons.append("Adjacent skills evidenced: " + ", ".join(adjacent_hits[:5]))
    if role_reason:
        reasons.append(role_reason)
    if is_senior:
        reasons.append("Senior/lead title signal")
    elif not is_junior:
        reasons.append("Seniority not explicit in title")
    if responsibility_hits:
        reasons.append("Relevant responsibilities: " + ", ".join(responsibility_hits[:4]))
    if location_fit:
        reasons.append("Vietnam location eligibility passed")
    if excluded:
        reasons.append("Exclusion signal: " + ", ".join(excluded))
    gaps = [skill for skill in core if skill not in core_hits][:8]
    return score, reasons, gaps, breakdown
