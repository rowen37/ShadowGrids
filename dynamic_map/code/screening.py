"""Household (single-family) backup-generator screen.

Single source of truth for the dynamic_map pipeline. Historically copied from the
old distribution_maps.py filter; this copy now IS the definition."""
import re

COMMERCIAL_KWS = [
    "commercial", "business", "office", "retail", "store", "restaurant", "school", "hospital",
    "clinic", "church", "industrial", "warehouse", "hotel", "motel", "apartment", "multifamily",
    "multi-family", "condo", "cell tower", "celltower", "cell site", "telecom", "tower",
    "antenna", "data center", "datacenter", "grocery", "bank", "shopping", "pump station",
    "lift station", "liftsta", "amazon", "temporary", "temp power", "model home", "city of",
    "county of", "water system", "winery", "community center", "nature center", "verizon",
    "at&t", "t-mobile", "qwest", "sprint",
]
COMMERCIAL_RE = re.compile("|".join(rf"\b{k}s?\b" for k in COMMERCIAL_KWS), re.I)
KW_SIZE_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*kw\b", re.I)
TAG_RE = re.compile(r"^(\[[^\]]*\])")
# mendocino use-type tags that count as household
MENDO_KEEP_TAGS = {"[SINGLE FAMILY]", "[MOBILE HOME WFND]", "[GARAGE (PVT)]"}


def household_ok(description, region=None):
    t = str(description)
    mtag = TAG_RE.match(t)
    if mtag:
        tag = mtag.group(1)
        if region == "salinas" and re.search(r"/C-[A-Z]", tag):  # commercial subtype
            return False
        elif region == "mendocino":  # use-type whitelist (incl. slashed tags)
            if tag not in MENDO_KEEP_TAGS:
                return False
    if COMMERCIAL_RE.search(t):
        return False
    m = KW_SIZE_RE.search(t)
    if m and float(m.group(1).replace(",", "")) > 50:
        return False
    return True
