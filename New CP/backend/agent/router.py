import re
from datetime import datetime
from backend.tools.timetable_tools import (
    get_faculty_location, get_lecture, get_faculty_timetable,
    get_workload, get_subject_faculty, is_faculty_free,
    find_free_slot, get_free_faculty, get_free_rooms,
    get_room_usage, get_free_room_slots, check_faculty_clash,
    get_division_timetable, get_faculty_day_schedule
)

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]


def _now_day_time():
    """Return (day, time_slot) for the current moment."""
    now = datetime.now()
    day  = now.strftime("%A")
    h    = now.hour
    slot = f"{h:02d}:00-{h+1:02d}:00"
    return day, slot

# ── Extractors ───────────────────────────────────────────────────────────────

def extract_day(q):
    # "now" / "currently" / "right now" → today
    if any(k in q for k in ["now", "currently", "right now", "at this time", "today"]):
        return datetime.now().strftime("%A")
    for d in DAYS:
        if d in q:
            return d.capitalize()
    return None

def extract_time(q):
    # "now" / "currently" → current hour slot
    if any(k in q for k in ["now", "currently", "right now", "at this time"]):
        h = datetime.now().hour
        if 8 <= h <= 18:
            return f"{h:02d}:00-{h+1:02d}:00"
    match = re.search(r'\b(\d{1,2})(?::(\d{2}))?\s*(?:am|pm)?\b', q)
    if match:
        h = int(match.group(1))
        if "pm" in q and h != 12:
            h += 12
        if 8 <= h <= 18:
            return f"{h:02d}:00-{h+1:02d}:00"
    return None

def extract_name(q):
    from backend.tools.timetable_tools import SHORT_TO_FULL, resolve_name
    words = q.split()

    # resolve division first so we don't mistake "SY", "TY", "BTECH", "SEDA" as faculty codes
    _div_prefixes = {"SY", "TY", "BTECH", "SEDA", "DIV", "AM", "PM", "B1", "B2", "B3"}

    # 1. short uppercase codes like SRS, AMM, RVK
    for w in words:
        if w.isupper() and 2 <= len(w) <= 5 and w.isalpha() and w not in _div_prefixes:
            return w

    # 2. case-insensitive match against known short codes (e.g. "srs", "amm")
    for w in words:
        if w.upper() in SHORT_TO_FULL and len(w) >= 2:
            return w.upper()

    # 3. after title words: "Dr. Shinde", "Prof. Magar"
    for i, w in enumerate(words):
        if w.lower() in ["dr", "prof", "sir", "maam", "ma'am"]:
            if i + 1 < len(words):
                return words[i + 1].rstrip(".,?")

    # 4. after prepositions — grab up to 3 words for full names
    #    "timetable of Sachin Ramesh Sawant" → "Sachin Ramesh Sawant"
    skip = {"the", "a", "an", "all", "free", "busy", "today", "now"}
    _div_pattern = re.compile(r'^(ty|sy|btech|seda)[-\s]?[a-l\d]$', re.IGNORECASE)
    for i, w in enumerate(words):
        if w.lower() in ["of", "for"]:
            if i + 1 < len(words):
                # collect words until a day/keyword
                name_parts = []
                for j in range(i + 1, min(i + 4, len(words))):
                    part = words[j].rstrip(".,?")
                    if part.lower() in DAYS + list(skip) + ["on", "at", "in"]:
                        break
                    # skip division tokens like TY-B, SY-A
                    if _div_pattern.match(part):
                        break
                    name_parts.append(part)
                if name_parts:
                    candidate = " ".join(name_parts)
                    if candidate.lower() not in skip and not _div_pattern.match(candidate):
                        return candidate
    return None

def extract_subject(q):
    subjects = {
        "artificial intelligence": "AI", "ai": "AI",
        "web technology": "WT", "wt": "WT",
        "compiler design": "Compiler Design", "compiler": "Compiler Design",
        "cais": "CAIS", "cis": "CIS",
        "daa": "DAA", "design and analysis": "DAA",
        "sdm": "SDM", "software development": "SDM",
        "dt": "DT", "iot": "IOT", "rad": "RAD-2"
    }
    for key, val in subjects.items():
        if key in q:
            return val
    return None

def extract_room(q):
    # normalize dots: "1321.A" -> "1321A"
    q_clean = re.sub(r'(\d{3,4})\.([A-Za-z])', r'\1\2', q)
    match = re.search(r'\b(\d{3,4}[A-Za-z]?)\b', q_clean)
    return match.group(1) if match else None

def extract_division(q):
    # explicit patterns: ty-a, sy-b, btech-c, seda-a etc.
    match = re.search(r'\b(ty|sy|btech|seda)[-\s]?([a-l]|\d)\b', q)
    if match:
        prefix = match.group(1).upper()
        suffix = match.group(2).upper()
        return f"{prefix}-{suffix}"
    # "division b", "class b", "div b"
    match = re.search(r'(?:division|class|div)\s+([a-l])\b', q)
    if match:
        return f"DIV-{match.group(1).upper()}"
    return None

# ── Router ───────────────────────────────────────────────────────────────────
# Returns (result, needs_llm)
# needs_llm=False  → return result directly, skip LLM
# needs_llm=True   → pass result as context to LLM for formatting

def route_query(query: str):
    q = query.lower().strip()

    day      = extract_day(q)
    time     = extract_time(q)
    name     = extract_name(query)
    subject  = extract_subject(q)
    room     = extract_room(q)
    division = extract_division(q)

    # ── Direct answers (no LLM needed) ──────────────────────────────────────

    is_now = any(k in q for k in ["now", "currently", "right now", "at this time"])

    # "who is free now" / "which faculty free now" / "free faculty now"
    if is_now and any(k in q for k in ["faculty", "who is free", "free faculty", "available faculty"]):
        now_day, now_time = _now_day_time()
        return get_free_faculty(now_day, now_time), False

    # "which rooms are free now"
    if is_now and "room" in q and any(k in q for k in ["free", "available", "empty"]):
        now_day, now_time = _now_day_time()
        return get_free_rooms(now_day, now_time), False

    # "what's happening now" / "what lectures now" / "classes going on now"
    if is_now and any(k in q for k in ["happening", "going on", "lecture", "class", "what is"]):
        now_day, now_time = _now_day_time()
        return get_lecture(now_day, now_time, division), True

    # "which class in room 1325 now"
    if is_now and room:
        now_day, now_time = _now_day_time()
        result = get_room_usage(room, now_day, now_time)
        return result, False

    # Division timetable — check BEFORE faculty+day to avoid "TY-B" being parsed as a name
    if division and any(k in q for k in ["timetable", "schedule", "show", "full", "today", "lecture", "class"]):
        if day:
            return get_lecture(day, None, division), True
        return get_division_timetable(division), True

    # Faculty day schedule — name + day + timetable/schedule keyword → filter to that day
    if name and day and any(k in q for k in [
        "all lecture", "all class", "give lecture", "lecture on", "classes on",
        "schedule of", "schedule on", "location on", "today timetable",
        "today's timetable", "timetable today", "timetable", "schedule"
    ]):
        return get_faculty_day_schedule(name, day), False

    # "when is X free today/on day" — no specific time → find all free slots
    if name and day and not time and any(k in q for k in ["when", "free today", "free on", "when free", "when is"]):
        return find_free_slot(name, day), False

    # Is faculty free at a SPECIFIC time
    if time and any(k in q for k in ["is free", "is he free", "is she free", "free at", "busy at", "available at", "busy on", "available on"]):
        if name:
            return is_faculty_free(name, day, time), False

    # "is X free" with no time → free slots for today
    if not time and any(k in q for k in ["is free", "free on"]):
        if name and day:
            return find_free_slot(name, day), False

    # Faculty location — single sentence answer
    if any(k in q for k in ["where is", "which room is", "which class is", "taking lecture", "currently"]):
        if name and not division:
            return get_faculty_location(name, day, time), False

    # Workload — single row answer
    if any(k in q for k in ["workload", "total load", "how many hours", "load"]):
        if name:
            return get_workload(name), False

    # name only + no other context → show timetable (e.g. "SRS", "Pranali")
    if name and not day and not time and not division and not subject:
        if any(k in q for k in ["timetable", "schedule", "show"]):
            return get_faculty_timetable(name, None), True

    # Free slots — simple list
    if any(k in q for k in ["free slot", "available slot", "when free", "when is", "when available"]):
        if name:
            return find_free_slot(name, day), False

    # Clash — direct answer
    if any(k in q for k in ["clash", "conflict", "overlap"]):
        if name:
            return check_faculty_clash(name), False

    # ── Tabular answers (send to LLM for nice formatting) ───────────────────

    # Room usage — must come BEFORE generic lecture rule
    if room:
        if any(k in q for k in ["free", "available", "when"]):
            return get_free_room_slots(room, day), False
        return get_room_usage(room, day), True

    # Which classroom / where is division sitting
    if any(k in q for k in ["which classroom", "which room", "sitting", "location of", "in which"]):
        if division:
            return get_lecture(day, time, division), True

    # Division timetable for a day (fallback if not caught above)
    if division and day:
        return get_lecture(day, None, division), True

    # Faculty timetable
    if any(k in q for k in ["timetable", "schedule"]):
        if name:
            return get_faculty_timetable(name, division), True

    # What lectures are going on
    if any(k in q for k in ["lecture", "going on", "happening", "class at", "what is at", "classes at"]):
        return get_lecture(day, time, division), True

    # Who teaches subject
    if any(k in q for k in ["who teach", "who takes", "teaches", "faculty for", "who is taking"]):
        return get_subject_faculty(subject or q.split()[-1]), True

    # Free faculty list
    if ("free" in q or "available" in q) and "faculty" in q:
        return get_free_faculty(day, time), True

    # Free rooms list (no specific room mentioned)
    if ("free" in q or "available" in q) and "room" in q:
        return get_free_rooms(day, time), True



    # Division + day/time catch-all
    if division and (day or time):
        return get_lecture(day, time, division), True

    # Subject fallback
    if subject:
        return get_subject_faculty(subject), True

    # General free/busy fallback
    if any(k in q for k in ["free", "available", "busy"]):
        if name:
            return is_faculty_free(name, day, time), False

    return None, True  # pure LLM fallback
