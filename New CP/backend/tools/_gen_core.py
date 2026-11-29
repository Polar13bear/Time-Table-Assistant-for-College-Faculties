import pandas as pd
import random

DAYS_FULL = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]
DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday"]
ALL_SLOTS = [
    "08:00-09:00","09:00-10:00","10:00-11:00","11:00-12:00",
    "12:00-13:00","13:00-14:00","14:00-15:00","15:00-16:00",
    "16:00-17:00","17:00-18:00"
]
HOD_ALLOWED = {"10:00-11:00","11:00-12:00","12:00-13:00","13:00-14:00","14:00-15:00"}
HOD_WED_ALLOWED = {"10:00-11:00","11:00-12:00","12:00-13:00"}


class _Scheduler:
    def __init__(self, hod_facs, sat_facs):
        self.hod_facs = hod_facs
        self.sat_facs = sat_facs
        self.fac_busy = {}
        self.room_busy = {}
        self.div_load = {}
        self.div_busy = {}        # div -> day -> set of slots (theory/tutorial)
        self.batch_busy = {}      # (div, batch) -> day -> set of slots (labs)
        # Daily type limits per division: max 3 theory, 1 lab session, 2 tutorial slots
        self.div_type_count = {}  # (div, day, type) -> count

    def _parts(self, fac):
        return [f.strip() for f in str(fac).split("/") if f.strip()]

    def register_faculty(self, all_faculty: list):
        """Register all known faculty codes so auto-assignment can pick from them."""
        self._all_faculty = list(set(all_faculty))

    def auto_lab_faculty(self, theory_fac: str, day: str, slots: list) -> str:
        """
        Auto-assign a free faculty as Team B for a lab.
        Returns "theory_fac/free_fac" or just theory_fac if none available.
        Rule 17: Team B is shadow faculty alongside regular (Team A) faculty.
        """
        if not hasattr(self, "_all_faculty"):
            return theory_fac
        theory_parts = set(self._parts(theory_fac))
        # find a faculty who is free at all lab slots and is not the theory faculty
        candidates = [
            f for f in self._all_faculty
            if f not in theory_parts
            and f not in self.hod_facs   # don't assign HOD as shadow
            and all(f not in self.fac_busy.get(f2, {}).get(day, set())
                    for f2 in [f])
            and self.fac_free(f, day, slots)
        ]
        if candidates:
            pick = random.choice(candidates)
            return f"{theory_fac}/{pick}"
        return theory_fac

    def _allowed(self, fac, day):
        allowed = set(ALL_SLOTS)
        for f in self._parts(fac):
            if f in self.hod_facs:
                allowed &= HOD_WED_ALLOWED if day == "Wednesday" else HOD_ALLOWED
            if f in self.sat_facs and day == "Monday":
                return set()
        return allowed

    def fac_free(self, fac, day, slots):
        allowed = self._allowed(fac, day)
        for s in slots:
            if s not in allowed:
                return False
            for f in self._parts(fac):
                if s in self.fac_busy.get(f, {}).get(day, set()):
                    return False
        return True

    def room_free(self, room, day, slots):
        if not room or room == "Online Mode":
            return True
        busy = self.room_busy.get(room, {}).get(day, set())
        return all(s not in busy for s in slots)

    def fac_hrs(self, fac, day):
        return max((len(self.fac_busy.get(f, {}).get(day, set())) for f in self._parts(fac)), default=0)

    def gap_needed(self, div, day, slot):
        used = self.div_load.get(div, {}).get(day, [])
        idx = ALL_SLOTS.index(slot)
        count = 0
        for i in range(idx, -1, -1):
            if ALL_SLOTS[i] in used:
                count += 1
            else:
                break
        return count >= 4

    def book(self, fac, room, day, slots, div, batch=None, slot_type="Theory"):
        for f in self._parts(fac):
            self.fac_busy.setdefault(f, {}).setdefault(day, set()).update(slots)
        if room and room != "Online Mode":
            self.room_busy.setdefault(room, {}).setdefault(day, set()).update(slots)
        self.div_load.setdefault(div, {}).setdefault(day, []).extend(slots)
        if batch:
            self.batch_busy.setdefault((div, batch), {}).setdefault(day, set()).update(slots)
        else:
            self.div_busy.setdefault(div, {}).setdefault(day, set()).update(slots)
        # Track type count (lab counts as 1 session regardless of 2 slots)
        key = (div, day, slot_type)
        increment = 1 if slot_type == "Lab" else len(slots)
        self.div_type_count[key] = self.div_type_count.get(key, 0) + increment

    def daily_limit_ok(self, div, day, slot_type, n_slots=1):
        """Check if adding n_slots of slot_type stays within daily limits."""
        key = (div, day, slot_type)
        current = self.div_type_count.get(key, 0)
        limits = {"Theory": 3, "Lab": 1, "Tutorial": 2}
        limit = limits.get(slot_type, 99)
        increment = 1 if slot_type == "Lab" else n_slots
        return current + increment <= limit

    def div_slot_free(self, div, day, slots, batch=None):
        """
        For theory/tutorial (batch=None): check whole division is free.
        For labs (batch given): check only that batch is free + division has no theory at those slots.
        """
        if batch:
            # batch must be free
            batch_busy = self.batch_busy.get((div, batch), {}).get(day, set())
            if any(s in batch_busy for s in slots):
                return False
            # also can't clash with a whole-division theory/tutorial slot
            div_busy = self.div_busy.get(div, {}).get(day, set())
            if any(s in div_busy for s in slots):
                return False
        else:
            # whole division must be free (no theory/tutorial AND no lab for any batch)
            div_busy = self.div_busy.get(div, {}).get(day, set())
            if any(s in div_busy for s in slots):
                return False
            # also check no batch has a lab at this time (students can't attend theory during lab)
            for key, day_map in self.batch_busy.items():
                if key[0] == div:
                    if any(s in day_map.get(day, set()) for s in slots):
                        return False
        return True

    def find(self, fac, day, room_pool, div, n=1, online=False, batch=None, slot_type="Theory"):
        allowed = self._allowed(fac, day)
        if not allowed:
            return None, None
        # Check daily type limit before even searching for a slot
        if not self.daily_limit_ok(div, day, slot_type, n_slots=n):
            return None, None
        candidates = [s for s in ALL_SLOTS if s in allowed]
        random.shuffle(candidates)
        for slot in candidates:
            idx = ALL_SLOTS.index(slot)
            if idx + n > len(ALL_SLOTS):
                continue
            sr = ALL_SLOTS[idx: idx + n]
            if not all(s in allowed for s in sr):
                continue
            if self.gap_needed(div, day, slot):
                continue
            if self.fac_hrs(fac, day) + n > 8:
                continue
            if not self.fac_free(fac, day, sr):
                continue
            if not self.div_slot_free(div, day, sr, batch=batch):
                continue
            if online:
                return sr, "Online Mode"
            for room in room_pool:
                if self.room_free(room, day, sr):
                    return sr, room
        return None, None


def _schedule_year(scheduler, year_cfg, rows, warnings):
    year_type = year_cfg.get("year_type", "TY").upper()
    divisions = year_cfg.get("divisions", [])
    days = list(year_cfg.get("days", DAYS))
    rooms = year_cfg.get("rooms", {})
    t_rooms = rooms.get("theory", [])
    l_rooms = rooms.get("lab", [])
    u_rooms = rooms.get("tutorial", [])

    has_audit = any(s.get("is_audit") for s in year_cfg.get("subjects", []))
    if year_type == "TY" and "Saturday" in days and not has_audit:
        days.remove("Saturday")

    # True round-robin day cycle: place one slot per day before repeating.
    # This guarantees even spread: Mon→Tue→Wed→Thu→Fri→Mon→Tue...
    # Much better than days*6 which piles everything on Monday first.
    dcycle = []
    for i in range(10):           # 10 full rounds = 50 day slots, enough for any subject
        for d in days:
            dcycle.append(d)

    # Register all faculty from this year's subjects for auto-assignment
    all_fac = []
    for subj in year_cfg.get("subjects", []):
        for div in divisions:
            f = subj.get("faculty_per_division", {}).get(div, subj.get("faculty", ""))
            f = str(f).strip()
            if f and f.lower() not in ("nan", "none", ""):
                all_fac.extend([x.strip() for x in f.split("/") if x.strip()])
    scheduler.register_faculty(all_fac)

    for subj in year_cfg.get("subjects", []):
        name = subj.get("name", "")
        code = subj.get("code", "")
        th_hrs = subj.get("theory_hrs", 2)
        lab_hrs = subj.get("lab_hrs", 0)
        tut_hrs = subj.get("tut_hrs", 0)
        batches = subj.get("batches", ["B1","B2","B3"])
        is_online = subj.get("is_online", year_type == "BTECH")
        is_audit = subj.get("is_audit", False)
        fac_map = subj.get("faculty_per_division", {})
        lfac_map = subj.get("lab_faculty_per_division", {})
        tfac_map = subj.get("tut_faculty_per_division", {})

        for div in divisions:
            fac = fac_map.get(div, subj.get("faculty", ""))
            lfac = lfac_map.get(div, fac)
            tfac = tfac_map.get(div, fac)
            # clean nan values from Excel parsing
            fac  = "" if str(fac).strip().lower()  in ("nan","none","") else str(fac).strip()
            lfac = "" if str(lfac).strip().lower() in ("nan","none","") else str(lfac).strip()
            tfac = "" if str(tfac).strip().lower() in ("nan","none","") else str(tfac).strip()
            lfac = lfac or fac
            tfac = tfac or fac
            if not fac:
                warnings.append(f"{div}|{name}: no faculty, skipped")
                continue

            # Theory: spread across different days using round-robin
            placed = 0
            # Sort days by how many theory slots this division already has (least loaded first)
            def day_load(d):
                return len(scheduler.div_busy.get(div, {}).get(d, set()))

            for attempt in range(len(dcycle)):
                if placed >= th_hrs:
                    break
                # pick the least-loaded day that hasn't been used for this subject today
                day = dcycle[attempt]
                if is_audit and day != "Saturday":
                    continue
                th_today = sum(1 for r in rows if r["Division"]==div and r["Day"]==day
                               and r["Subject"]==name and r["Type"]=="Theory")
                if th_today >= 1:   # max 1 theory slot per subject per day (spread across days)
                    continue
                sr, room = scheduler.find(fac, day, [] if is_online else t_rooms, div, n=1, online=is_online, slot_type="Theory")
                if sr:
                    scheduler.book(fac, room, day, sr, div, slot_type="Theory")
                    rows.append({"Year": year_type, "Division": div, "Day": day, "Time": sr[0],
                                 "Subject Code": code, "Subject": name, "Faculty": fac,
                                 "Type": "Theory", "Batch": "", "Room": room or "Online Mode"})
                    placed += 1
            if placed < th_hrs:
                warnings.append(f"{div}|{name}: {placed}/{th_hrs} theory slots placed")

            if lab_hrs > 0 and not is_online:
                for b_idx, batch in enumerate(batches):
                    placed = 0
                    # Use subject index + batch index to pick a unique starting day
                    # This spreads labs of different subjects across different days
                    subj_idx = year_cfg.get("subjects", []).index(subj) if subj in year_cfg.get("subjects", []) else 0
                    start = (subj_idx * len(batches) + b_idx) % len(days)
                    lab_day_cycle = (days[start:] + days[:start]) * 8
                    for day in lab_day_cycle:
                        if placed >= lab_hrs:
                            break
                        sr, room = scheduler.find(lfac, day, l_rooms, div, n=2, batch=batch, slot_type="Lab")
                        if sr and room:
                            actual_lfac = lfac
                            if lfac == fac:
                                actual_lfac = scheduler.auto_lab_faculty(fac, day, sr)
                            scheduler.book(actual_lfac, room, day, sr, div, batch=batch, slot_type="Lab")
                            for s in sr:
                                rows.append({"Year": year_type, "Division": div, "Day": day, "Time": s,
                                             "Subject Code": code, "Subject": name, "Faculty": actual_lfac,
                                             "Type": "Lab", "Batch": batch, "Room": room})
                            placed += 2
                    if placed < lab_hrs:
                        warnings.append(f"{div}|{name} Lab {batch}: {placed}/{lab_hrs} placed")

            if tut_hrs > 0:
                for batch in batches:
                    placed = 0
                    for day in dcycle:
                        if placed >= tut_hrs:
                            break
                        tut_today = sum(1 for r in rows if r["Division"]==div and r["Day"]==day
                                        and r["Subject"]==name and r["Type"]=="Tutorial"
                                        and r["Batch"]==batch)
                        if tut_today >= 2:
                            continue
                        sr, room = scheduler.find(tfac, day, [] if is_online else u_rooms, div, n=1, online=is_online, slot_type="Tutorial")
                        if sr:
                            scheduler.book(tfac, room, day, sr, div, slot_type="Tutorial")
                            rows.append({"Year": year_type, "Division": div, "Day": day, "Time": sr[0],
                                         "Subject Code": code, "Subject": name, "Faculty": tfac,
                                         "Type": "Tutorial", "Batch": batch, "Room": room or "Online Mode"})
                            placed += 1
                    if placed < tut_hrs:
                        warnings.append(f"{div}|{name} Tut {batch}: {placed}/{tut_hrs} placed")


def generate_all(config):
    warnings = []
    hod_facs = set(config.get("hod_faculty", []))
    sat_facs = set(config.get("saturday_faculty", []))
    scheduler = _Scheduler(hod_facs, sat_facs)
    rows = []
    year_order = {"SY": 0, "TY": 1, "BTECH": 2}
    years = sorted(config.get("years", []),
                   key=lambda y: year_order.get(y.get("year_type","").upper(), 99))
    for year_cfg in years:
        _schedule_year(scheduler, year_cfg, rows, warnings)
    df = pd.DataFrame(rows)
    if not df.empty:
        day_order = {d: i for i, d in enumerate(DAYS_FULL)}
        slot_order = {s: i for i, s in enumerate(ALL_SLOTS)}
        df["_d"] = df["Day"].map(day_order)
        df["_s"] = df["Time"].map(slot_order)
        df = (df.sort_values(["Year","Division","_d","_s"])
                .drop(columns=["_d","_s"])
                .reset_index(drop=True))
    return df, warnings


def generate_timetable(config):
    wrapped = {
        "hod_faculty": config.get("hod_faculty", []),
        "saturday_faculty": config.get("saturday_faculty", []),
        "years": [{"year_type": config.get("year_type","TY"),
                   "divisions": config.get("divisions",[]),
                   "days": config.get("days", DAYS),
                   "rooms": config.get("rooms",{}),
                   "subjects": config.get("subjects",[])}]
    }
    df, warnings = generate_all(wrapped)
    if not df.empty and "Year" in df.columns:
        df = df.drop(columns=["Year"])
    return df, warnings
