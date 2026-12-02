from __future__ import annotations
import re
from html import unescape

def _text(value):
    return re.sub(r"\\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip().lower()

VN = ("vietnam", "viet nam", "ho chi minh", "hanoi", "ha noi", "da nang", "danang")
GLOBAL = ("worldwide", "work from anywhere", "anywhere in the world", "global remote", "remote worldwide", "open to all countries", "all countries", "any location", "distributed worldwide")
ASIA = ("asia pacific", "asia-pacific", "apac", "southeast asia", "south east asia", "asia remote", "remote asia")
REMOTE = ("remote", "work from home", "work remotely", "distributed")
DENY = (
 r"only (?:open|available) to (?:applicants|candidates|residents) in (?:the )?(?:us|usa|united states|canada|uk|united kingdom|europe|germany|france|australia)",
 r"must be (?:based|located|resident) in (?:the )?(?:us|usa|united states|canada|uk|united kingdom|germany|france|australia)",
 r"must be authorized to work in (?:the )?(?:us|usa|united states|canada|uk|united kingdom)"
)
def assess_vietnam_eligibility(job):
    # Conservative by design: never treat unspecified remote as Vietnam-eligible.
    loc, desc = _text(job.get("location")), _text(job.get("description"))
    full = " ".join((loc, desc[:12000]))
    if any(re.search(p, full) for p in DENY):
        return False, "Excluded: listing restricts hiring to another country."
    if any(x in full for x in ("must be based in vietnam", "must reside in vietnam", "vietnamese residents only", "right to work in vietnam")):
        return True, "Explicitly accepts/requires candidates based in Vietnam."
    if any(x in loc for x in VN):
        return True, "Job location is Vietnam."
    is_remote = any(x in full for x in REMOTE)
    if is_remote and any(x in full for x in GLOBAL):
        return True, "Remote role explicitly open worldwide / all locations."
    if is_remote and any(x in full for x in ASIA):
        return True, "Remote role covers Asia / APAC, including Vietnam."
    if is_remote and any(x in full for x in VN):
        return True, "Remote role explicitly mentions Vietnam."
    return False, "Vietnam eligibility not explicit; generic remote is excluded."
