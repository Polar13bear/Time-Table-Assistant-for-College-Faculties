import pandas as pd
import glob
import os
from datetime import datetime

# ── Auto-discover and load all division CSVs ────────────────────────────────

def _load_all():
    frames = []
    seen = set()  # avoid loading duplicates from glob (case-insensitive FS)

    pattern_files = glob.glob("data/processed/*.csv") + glob.glob("data/processed/*.CSV")
    skip = {"load_allocation.csv", "rooms.csv", "shortform.csv"}

    for fpath in sorted(pattern_files):
        fname = os.path.basename(fpath)
        fname_lower = fname.lower()
        if fname_lower in skip or fname_lower in seen:
            continue
        seen.add(fname_lower)

        div = os.path.splitext(fname)[0].upper()  # e.g. TY-A, SY-B, BTECH-D
        try:
            df = pd.read_csv(fpath, on_bad_lines="skip")
            if df.empty or len(df.columns) < 2:
                continue

            df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

            # normalize subject column name
            if "subject_name" in df.columns and "subject" not in df.columns:
                df.rename(columns={"subject_name": "subject"}, inplace=True)
            elif "subject_name" in df.columns:
                df.drop(columns=["subject_name"], inplace=True)

            # ensure required columns exist
            if "day" not in df.columns or "time" not in df.columns:
                continue

            # add missing optional columns
            for col in ["faculty", "subject", "type", "room", "batch"]:
                if col not in df.columns:
                    df[col] = ""

            df["division"] = div
            # drop blank rows
            df = df[df["day"].notna() & (df["day"].astype(str).str.strip() != "")]
            if not df.empty:
                frames.append(df)
        except Exception:
            continue  # skip unreadable files silently

    if not frames:
        raise RuntimeError("No timetable CSVs could be loaded from data/processed/")

    combined = pd.concat(frames, ignore_index=True)
    for col in ["day", "faculty", "subject", "type", "room", "batch"]:
        if col in combined.columns:
            combined[col] = combined[col].fillna("").astype(str).str.strip()
    combined["day"] = combined["day"].str.capitalize()
    combined["time"] = combined["time"].astype(str).str.strip().apply(_normalize_time_24h)
    # drop rows with invalid times
    combined = combined[combined["time"].notna()]
    return combined

def _normalize_time_24h(t: str) -> str:
    """Convert any time range to 24-hour HH:MM-HH:MM format.
    Handles: '10:00-11:00', '12:00-01:00' (12hr), '1:00-2:00' etc.
    """
    t = str(t).strip()
    if "-" not in t:
        return None
    parts = t.split("-")
    if len(parts) != 2:
        return None
    try:
        def _to_24(s):
            s = s.strip()
            h, m = (s.split(":") + ["00"])[:2]
            h, m = int(h), int(m)
            # college hours: 8am-6pm (8-18)
            # times 1-7 are PM (13-19), 8-12 stay as-is
            if 1 <= h <= 7:
                h += 12
            return f"{h:02d}:{m:02d}"

        start = _to_24(parts[0])
        end   = _to_24(parts[1])
        # sanity: end must be after start (handle midnight wrap edge case)
        sh = int(start.split(":")[0])
        eh = int(end.split(":")[0])
        if eh < sh:
            eh += 12
            end = f"{eh:02d}:{end.split(':')[1]}"
        return f"{start}-{end}"
    except Exception:
        return None

timetable = _load_all()
load_df   = pd.read_csv("data/processed/load_allocation.csv")
rooms_df  = pd.read_csv("data/processed/rooms.csv")

load_df.columns = load_df.columns.str.strip().str.lower().str.replace(" ", "_")
rooms_df.columns = rooms_df.columns.str.strip().str.lower()

# ── Shortform lookup ─────────────────────────────────────────────────────────
try:
    _sf = pd.read_csv("data/processed/Shortform.csv")
    _sf.columns = _sf.columns.str.strip()
    # short -> full name  (e.g. "SRS" -> "Dr. Snehal Rathi")
    SHORT_TO_FULL = dict(zip(_sf["Short Form"].str.strip().str.upper(),
                             _sf["Faculty Name"].str.strip()))
    # last name / partial -> short code  (for reverse lookup)
    FULL_TO_SHORT = {v.lower(): k for k, v in SHORT_TO_FULL.items()}
except Exception:
    SHORT_TO_FULL = {}
    FULL_TO_SHORT = {}

def resolve_name(query_name: str) -> str:
    """Given a name or partial name from user query, return the short code used in timetable."""
    q = query_name.strip()

    # already a known short code (case-insensitive)
    if q.upper() in SHORT_TO_FULL:
        return q.upper()

    q_lower = q.lower()

    # exact full name match
    if q_lower in FULL_TO_SHORT:
        return FULL_TO_SHORT[q_lower]

    # partial match — any word in query matches any word in full name
    query_words = [w for w in q_lower.split() if len(w) > 2]
    best_match = None
    best_score = 0
    for full, short in FULL_TO_SHORT.items():
        full_words = full.lower().split()
        score = sum(1 for qw in query_words if any(qw in fw for fw in full_words))
        if score > best_score:
            best_score = score
            best_match = short

    if best_match and best_score > 0:
        return best_match

    return q  # return as-is if no match found

def full_name(short: str) -> str:
    """Return full faculty name for a short code, or the code itself if not found."""
    return SHORT_TO_FULL.get(short.strip().upper(), short)

# ── Helpers ─────────────────────────────────────────────────────────────────

def normalize_time(time):
    if not time:
        return None
    time = str(time).strip().replace(".", ":")
    if "-" not in time:
        try:
            h = int(time.split(":")[0])
            return f"{h:02d}:00-{h+1:02d}:00"
        except ValueError:
            return None
    return time

def _faculty_match(series, name):
    """Match faculty name/code across slash-separated entries."""
    name_l = name.lower()
    return series.apply(
        lambda x: any(name_l == part.strip().lower() for part in str(x).split("/"))
    )

def _room_label(room):
    """Return room display string, or 'Online Mode' if empty."""
    r = str(room).strip()
    return f"Room {r}" if r and r.lower() not in ("", "nan", "none") else "Online Mode"

# ── Query Tools ──────────────────────────────────────────────────────────────

def get_faculty_location(name, day=None, time=None):
    name = resolve_name(name)
    if not day or not time:
        now = datetime.now()
        day = now.strftime("%A")
        h   = now.hour
        time = f"{h:02d}:00-{h+1:02d}:00"

    time = normalize_time(time)
    df = timetable[
        _faculty_match(timetable["faculty"], name) &
        (timetable["day"] == day.capitalize()) &
        (timetable["time"] == time)
    ]
    if df.empty:
        return f"{full_name(name)} has no lecture on {day} at {time}."
    row = df.iloc[0]
    return (f"{full_name(name)} is teaching {row['subject'].upper()} "
            f"({row['division']}) on {row['day']} at {row['time']} in {_room_label(row['room'])}.")


def get_lecture(day=None, time=None, division=None):
    df = timetable.copy()
    if day:
        df = df[df["day"] == day.capitalize()]
    if time:
        df = df[df["time"] == normalize_time(time)]
    if division:
        df = df[df["division"].str.upper() == division.upper()]
    if df.empty:
        return "No lectures found for the given criteria."
    df = df[["division", "day", "time", "subject", "type", "batch", "faculty", "room"]].copy()
    df["room"] = df["room"].apply(lambda r: "Online Mode" if str(r).strip() in ("", "nan", "None") else r)
    df["batch"] = df["batch"].apply(lambda b: b if str(b).strip() not in ("", "nan", "None") else "-")
    return df.to_string(index=False)


def get_faculty_timetable(name, division=None):
    name = resolve_name(name)
    df = timetable[_faculty_match(timetable["faculty"], name)]
    if division:
        df = df[df["division"].str.upper() == division.upper()]
    if df.empty:
        return f"No timetable found for {full_name(name)}."
    df = df[["division", "day", "time", "subject", "type", "room"]].copy()
    df["room"] = df["room"].apply(lambda r: "Online Mode" if str(r).strip() in ("", "nan", "None") else r)
    return f"Timetable for {full_name(name)}:\n" + df.to_string(index=False)


def get_faculty_day_schedule(name, day):
    """Return all lectures for a faculty on a specific day with full details."""
    name = resolve_name(name)
    if not day:
        return "Please specify a day."
    df = timetable[
        _faculty_match(timetable["faculty"], name) &
        (timetable["day"] == day.capitalize())
    ].sort_values("time")
    if df.empty:
        return f"{full_name(name)} has no lectures on {day}."
    lines = [f"Schedule for {full_name(name)} on {day}:\n"]
    for _, row in df.iterrows():
        room = _room_label(row["room"])
        batch = f" (Batch {row['batch']})" if str(row.get("batch","")).strip() not in ("","nan") else ""
        lines.append(
            f"  {row['time']}  |  {row['subject']}{batch}  |  {row['type']}  |  "
            f"{row['division']}  |  {room}"
        )
    return "\n".join(lines)



    name = resolve_name(name)
    df = timetable[_faculty_match(timetable["faculty"], name)]
    if division:
        df = df[df["division"].str.upper() == division.upper()]
    if df.empty:
        return f"No timetable found for {full_name(name)}."
    df = df[["division", "day", "time", "subject", "type", "room"]].copy()
    df["room"] = df["room"].apply(lambda r: "Online Mode" if str(r).strip() in ("", "nan", "None") else r)
    return f"Timetable for {full_name(name)}:\n" + df.to_string(index=False)


def get_workload(name):
    if not name:
        return "Please provide a faculty name."
    resolved = full_name(resolve_name(name))
    # try progressively: full resolved name, then each word (first/last name)
    row = load_df[load_df["name"].str.contains(resolved, case=False, na=False)]
    if row.empty:
        for word in reversed(resolved.split()):  # last name first
            if len(word) > 3:  # skip short titles like Dr/Mr
                row = load_df[load_df["name"].str.contains(word, case=False, na=False)]
                if not row.empty:
                    break
    if row.empty:
        return f"Workload data not found for {resolved}."
    cols = [c for c in ["name", "total_load"] if c in row.columns]
    return row[cols].to_string(index=False)


def get_subject_faculty(subject):
    if not subject:
        return "Please provide a subject name."
    df = timetable[timetable["subject"].str.contains(subject, case=False, na=False)]
    if df.empty:
        return f"No faculty found teaching '{subject}'."
    return df[["subject", "faculty", "division"]].drop_duplicates().to_string(index=False)


def is_faculty_free(name, day, time):
    name = resolve_name(name)
    time = normalize_time(time)
    busy = timetable[
        _faculty_match(timetable["faculty"], name) &
        (timetable["day"] == day.capitalize()) &
        (timetable["time"] == time)
    ]
    if busy.empty:
        return f"{full_name(name)} is FREE on {day} at {time}."
    row = busy.iloc[0]
    return (f"{full_name(name)} is BUSY — teaching {row['subject'].upper()} "
            f"in {row['division']} at {row['time']} in {_room_label(row['room'])}.")


def find_free_slot(name, day):
    name = resolve_name(name)
    if not day:
        return "Please specify a day."
    all_slots = sorted(timetable[timetable["day"] == day.capitalize()]["time"].unique())
    busy_slots = timetable[
        _faculty_match(timetable["faculty"], name) &
        (timetable["day"] == day.capitalize())
    ]["time"].tolist()
    free = [t for t in all_slots if t not in busy_slots]
    if not free:
        return f"{full_name(name)} has no free slots on {day}."
    return f"{full_name(name)} is free on {day} at: {', '.join(free)}"


def get_free_faculty(day, time):
    time = normalize_time(time)
    if not day or not time:
        return "Please provide both day and time."
    busy = timetable[
        (timetable["day"] == day.capitalize()) &
        (timetable["time"] == time)
    ]["faculty"].tolist()
    # expand slash-separated
    busy_set = set()
    for f in busy:
        for part in str(f).split("/"):
            busy_set.add(part.strip().lower())
    all_faculty = set()
    for f in timetable["faculty"].unique():
        for part in str(f).split("/"):
            all_faculty.add(part.strip())
    free = [f for f in sorted(all_faculty) if f.lower() not in busy_set and f]
    if not free:
        return f"All faculty are busy on {day} at {time}."
    return f"Free faculty on {day} at {time}: {', '.join(free)}"


def get_free_rooms(day, time):
    time = normalize_time(time)
    if not day or not time:
        return "Please provide both day and time."
    busy_rooms = set(
        timetable[
            (timetable["day"] == day.capitalize()) &
            (timetable["time"] == time)
        ]["room"].tolist()
    )
    all_rooms = rooms_df["roomid"].astype(str).tolist()
    free = [r for r in all_rooms if r not in busy_rooms and r]
    if not free:
        return f"No free rooms on {day} at {time}."
    return f"Free rooms on {day} at {time}: {', '.join(free)}"


def get_room_usage(room, day=None, time=None):
    if not room:
        return "Please provide a room number."
    df = timetable[timetable["room"].astype(str).str.upper().str.contains(str(room).upper(), na=False)]
    if day:
        df = df[df["day"] == day.capitalize()]
    if time:
        df = df[df["time"] == normalize_time(time)]
    if df.empty:
        suffix = ""
        if day and time:
            suffix = f" on {day} at {time}."
        elif day:
            suffix = f" on {day}."
        return f"Room {room} is free{suffix}"
    return df[["division", "day", "time", "subject", "faculty"]].to_string(index=False)


def get_free_room_slots(room, day=None):
    """Return time slots when a specific room is free."""
    if not room:
        return "Please provide a room number."
    day_label = day.capitalize() if day else None
    all_slots = sorted(timetable[
        (timetable["day"] == day_label) if day_label else pd.Series([True] * len(timetable))
    ]["time"].unique())
    busy_slots = set(timetable[
        timetable["room"].astype(str).str.upper().str.contains(str(room).upper(), na=False) &
        ((timetable["day"] == day_label) if day_label else pd.Series([True] * len(timetable)))
    ]["time"].tolist())
    free = [t for t in all_slots if t not in busy_slots]
    day_str = f" on {day_label}" if day_label else ""
    if not free:
        return f"Room {room.upper()} has no free slots{day_str}."
    return f"Room {room.upper()} is free{day_str} at: {', '.join(free)}"


def check_faculty_clash(name):
    name = resolve_name(name)
    df = timetable[_faculty_match(timetable["faculty"], name)]
    dup = df[df.duplicated(["day", "time"], keep=False)]
    if dup.empty:
        return f"No scheduling clashes found for {full_name(name)}."
    return f"Clashes found for {full_name(name)}:\n" + dup[["day", "time", "subject", "division"]].to_string(index=False)


def get_division_timetable(division):
    df = timetable[timetable["division"].str.upper() == division.upper()]
    if df.empty:
        return f"No timetable found for {division}."
    df = df[["day", "time", "subject", "faculty", "type", "room"]].copy()
    df["room"] = df["room"].apply(lambda r: "Online Mode" if str(r).strip() in ("", "nan", "None") else r)
    return df.to_string(index=False)
