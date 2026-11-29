import pandas as pd
import random

HOD_ALLOWED = {"10:00-11:00","11:00-12:00","12:00-13:00","13:00-14:00","14:00-15:00"}
HOD_WED_ALLOWED = {"10:00-11:00","11:00-12:00","12:00-13:00"}


class _Scheduler:
    def __init__(self, hod_facs, sat_facs):
        self.hod_facs = hod_facs
        self.sat_facs = sat_facs
        self.fac_busy = {}
        self.room_busy = {}
        self.div_load = {}

    def _parts(self, fac):
        return [f.strip() for f in str(fac).split("/") if f.strip()]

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

    def book(self, fac, room, day, slots, div):
        for f in self._parts(fac):
            self.fac_busy.setdefault(f, {}).setdefault(day, set()).update(slots)
        if room and room != "Online Mode":
            self.room_busy.setdefault(room, {}).setdefault(day, set()).update(slots)
        self.div_load.setdefault(div, {}).setdefault(day, []).extend(slots)

    def find(self, fac, day, room_pool, div, n=1, online=False):
        allowed = self._allowed(fac, day)
        if not allowed:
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

    dcycle = days * 6

    for subj in year_cfg.get("subjects", []):
        name = subj.get("name", "")
        code = subj.get("code", "")
        th_hrs = subj.get("theory_hrs", 2)
        lab_hrs = subj.get("lab_hrs", 0)
        tut_hrs = subj.get("tut_hrs", 0)
        batches = subj.get("batches", ["B1", "B2", "B3"])
        is_online = subj.get("is_online", year_type == "BTECH")
        is_audit = subj.get("is_audit", False)
        fac_map = subj.get("faculty_per_division", {})
        lfac_map = subj.get("lab_faculty_per_division", {})
        tfac_map = subj.get("tut_faculty_per_division", {})

        for div in divisions:
            fac = fac_map.get(div, subj.get("faculty", ""))
            lfac = lfac_map.get(div, fac)
            tfac = tfac_map.get(div, fac)
            if not fac:
                warnings.append(f"{div}|{name}: no faculty, skipped")
                continue

            placed, used_days = 0, {}
            for day in dcycle:
                if placed >= th_hrs:
                    break
                if is_audit and day != "Saturday":
                    continue
                th_today = sum(1 for r in rows if r["Division"] == div and r["Day"] == day
                               and r["Subject"] == name and r["Type"] == "Theory")
                if th_today >= 2:
                    continue
                if used_days.get(day, 0) >= 1 and len(used_days) < min(len(days), th_hrs):
                    continue
                sr, room = scheduler.find(fac, day, [] if is_online else t_rooms, div, n=1, online=is_online)
                if sr:
                    scheduler.book(fac, room, day, sr, div)
                    used_days[day] = used_days.get(day, 0) + 1
                    rows.append({"Year": year_type, "Division": div, "Day": day, "Time": sr[0],
                                 "Subject Code": code, "Subject": name, "Faculty": fac,
                                 "Type": "Theory", "Batch": "", "Room": room or "Online Mode"})
                    placed += 1
            if placed < th_hrs:
                warnings.append(f"{div}|{name}: {placed}/{th_hrs} theory slots placed")

            if lab_hrs > 0 and not is_online:
                for batch in batches:
                    placed = 0
                    for day in dcycle:
                        if placed >= lab_hrs:
                            break
                        sr, room = scheduler.find(lfac, day, l_rooms, div, n=2)
                        if sr and room:
                            scheduler.book(lfac, room, day, sr, div)
                            for s in sr:
                                rows.append({"Year": year_type, "Division": div, "Day": day, "Time": s,
                                             "Subject Code": code, "Subject": name, "Faculty": lfac,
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
                        tut_today = sum(1 for r in rows if r["Division"] == div and r["Day"] == day
                                        and r["Subject"] == name and r["Type"] == "Tutorial"
                                        and r["Batch"] == batch)
                        if tut_today >= 2:
                            continue
                        sr, room = scheduler.find(tfac, day, [] if is_online else u_rooms, div, n=1, online=is_online)
                        if sr:
                            scheduler.book(tfac, room, day, sr, div)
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
                   key=lambda y: year_order.get(y.get("year_type", "").upper(), 99))
    for year_cfg in years:
        _schedule_year(scheduler, year_cfg, rows, warnings)
    df = pd.DataFrame(rows)
    if not df.empty:
        day_order = {d: i for i, d in enumerate(DAYS_FULL)}
        slot_order = {s: i for i, s in enumerate(ALL_SLOTS)}
        df["_d"] = df["Day"].map(day_order)
        df["_s"] = df["Time"].map(slot_order)
        df = (df.sort_values(["Year", "Division", "_d", "_s"])
                .drop(columns=["_d", "_s"])
                .reset_index(drop=True))
    return df, warnings


def generate_timetable(config):
    """Single-year wrapper for backward compatibility."""
    wrapped = {
        "hod_faculty": config.get("hod_faculty", []),
        "saturday_faculty": config.get("saturday_faculty", []),
        "years": [{"year_type": config.get("year_type", "TY"),
                   "divisions": config.get("divisions", []),
                   "days": config.get("days", DAYS),
                   "rooms": config.get("rooms", {}),
                   "subjects": config.get("subjects", [])}]
    }
    df, warnings = generate_all(wrapped)
    if not df.empty and "Year" in df.columns:
        df = df.drop(columns=["Year"])
    return df, warnings
