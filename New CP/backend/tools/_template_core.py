import io
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

HDR  = "1F4E79"
SY_C = "D6E4F0"
TY_C = "D5F5E3"
BT_C = "FEF9E7"
INST = "F5CBA7"


def _fill(c):
    return PatternFill("solid", fgColor=c)


def _border():
    s = Side(style="thin")
    return Border(left=s, right=s, top=s, bottom=s)


def _row(ws, r, vals, bg=None, bold=False, wrap=False):
    for c, v in enumerate(vals, 1):
        cell = ws.cell(row=r, column=c, value=v)
        cell.border = _border()
        cell.alignment = Alignment(wrap_text=wrap, vertical="center")
        if bg:
            cell.fill = _fill(bg)
        if bold:
            cell.font = Font(bold=True, color="FFFFFF" if bg == HDR else "000000")


def generate_template():
    wb = Workbook()

    # Sheet 1: Instructions
    ws = wb.active
    ws.title = "Instructions"
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 70
    _row(ws, 1, ["FIELD", "DESCRIPTION"], bg=HDR, bold=True)
    rows = [
        ("Subjects sheet", "One row per subject per division"),
        ("Rooms sheet", "List room numbers for theory, lab, tutorial"),
        ("Settings sheet", "HOD faculty, Saturday faculty, year flags"),
        ("Year", "SY / TY / BTECH"),
        ("Division", "e.g. SY-A, TY-B, BTECH-A"),
        ("Subject Name", "e.g. AI, WT, Compiler Design"),
        ("Subject Code", "e.g. CS3202 (optional)"),
        ("Theory Hrs/Week", "Usually 2"),
        ("Lab Hrs/Week", "Usually 2, enter 0 if no lab"),
        ("Tutorial Hrs/Week", "Usually 1, enter 0 if none"),
        ("Batches", "Comma separated: B1,B2,B3"),
        ("Theory Faculty", "Short code e.g. RVK"),
        ("Lab Faculty", "Short codes e.g. RVK/PSK"),
        ("Tutorial Faculty", "Blank = same as theory faculty"),
        ("Is Online", "TRUE for BTech, FALSE otherwise"),
        ("Is Audit", "TRUE = scheduled Saturday only"),
    ]
    for i, (f, d) in enumerate(rows, 2):
        _row(ws, i, [f, d], wrap=True)
        ws.row_dimensions[i].height = 20

    # Sheet 2: Subjects
    ws2 = wb.create_sheet("Subjects")
    headers = ["Year", "Division", "Subject Name", "Subject Code",
               "Theory Hrs/Week", "Lab Hrs/Week", "Tutorial Hrs/Week",
               "Batches", "Theory Faculty", "Lab Faculty", "Tutorial Faculty",
               "Is Online", "Is Audit"]
    widths = [8, 12, 20, 14, 16, 14, 18, 14, 16, 16, 18, 10, 10]
    for i, w in enumerate(widths, 1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    _row(ws2, 1, headers, bg=HDR, bold=True)
    samples = [
        ["SY", "SY-A", "OS", "CS2101", 2, 2, 0, "B1,B2,B3", "SGL", "SGL/MVK", "", "FALSE", "FALSE"],
        ["SY", "SY-B", "OS", "CS2101", 2, 2, 0, "B1,B2,B3", "MNM", "MNM/SSM", "", "FALSE", "FALSE"],
        ["SY", "SY-A", "DS", "CS2102", 2, 0, 0, "", "RVK", "", "", "FALSE", "FALSE"],
        ["TY", "TY-A", "AI", "CS3202", 2, 2, 1, "B1,B2,B3", "RVK", "RVK/PSK", "RVK", "FALSE", "FALSE"],
        ["TY", "TY-B", "AI", "CS3202", 2, 2, 1, "B1,B2,B3", "NSH", "NSH/DTM", "NSH", "FALSE", "FALSE"],
        ["TY", "TY-A", "WT", "CS3215", 2, 2, 1, "B1,B2,B3", "AMM", "AMM/NSB", "AMM", "FALSE", "FALSE"],
        ["TY", "TY-B", "WT", "CS3215", 2, 2, 1, "B1,B2,B3", "AMM", "AMM/NSB", "AMM", "FALSE", "FALSE"],
        ["BTECH", "BTECH-A", "Project", "CS4001", 2, 0, 0, "", "MPM", "", "", "TRUE", "FALSE"],
    ]
    clr = {"SY": SY_C, "TY": TY_C, "BTECH": BT_C}
    for i, r in enumerate(samples, 2):
        _row(ws2, i, r, bg=clr.get(r[0]))

    # Sheet 3: Rooms
    ws3 = wb.create_sheet("Rooms")
    ws3.column_dimensions["A"].width = 20
    ws3.column_dimensions["B"].width = 50
    _row(ws3, 1, ["Room Type", "Room Numbers (comma separated)"], bg=HDR, bold=True)
    for i, (rt, rv) in enumerate([
        ("Theory Rooms",   "3305,2305,1411,1412,1413,1324,1325"),
        ("Lab Rooms",      "3007A,3007B,1321A,1326,1327,1329,3108A,3108B"),
        ("Tutorial Rooms", "1402,1303,3102,1328,1410"),
    ], 2):
        _row(ws3, i, [rt, rv])

    # Sheet 4: Settings
    ws4 = wb.create_sheet("Settings")
    ws4.column_dimensions["A"].width = 30
    ws4.column_dimensions["B"].width = 45
    _row(ws4, 1, ["Setting", "Value"], bg=HDR, bold=True)
    for i, (k, v) in enumerate([
        ("HOD Faculty Codes",      "SRS,AMM"),
        ("Saturday Faculty Codes", "RVK"),
        ("Generate SY",            "TRUE"),
        ("Generate TY",            "TRUE"),
        ("Generate BTECH",         "TRUE"),
        ("Working Days",           "Monday,Tuesday,Wednesday,Thursday,Friday"),
    ], 2):
        _row(ws4, i, [k, v])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_template(file_bytes):
    xl = pd.ExcelFile(io.BytesIO(file_bytes))

    # Rooms
    rdf = xl.parse("Rooms")
    rdf.columns = rdf.columns.str.strip()
    rooms = {}
    for _, row in rdf.iterrows():
        rt = str(row.iloc[0]).strip().lower()
        rv = [r.strip() for r in str(row.iloc[1]).split(",") if r.strip()]
        if "theory" in rt:
            rooms["theory"] = rv
        elif "lab" in rt:
            rooms["lab"] = rv
        elif "tutorial" in rt:
            rooms["tutorial"] = rv

    # Settings
    sdf = xl.parse("Settings")
    sdf.columns = sdf.columns.str.strip()
    cfg = {}
    for _, row in sdf.iterrows():
        cfg[str(row.iloc[0]).strip().lower()] = str(row.iloc[1]).strip()

    def bl(v):
        return str(v).strip().upper() == "TRUE"

    def ls(v):
        return [x.strip() for x in str(v).split(",") if x.strip()]

    hod_facs  = ls(cfg.get("hod faculty codes", ""))
    sat_facs  = ls(cfg.get("saturday faculty codes", ""))
    do_sy     = bl(cfg.get("generate sy", "TRUE"))
    do_ty     = bl(cfg.get("generate ty", "TRUE"))
    do_btech  = bl(cfg.get("generate btech", "TRUE"))
    work_days = ls(cfg.get("working days", "Monday,Tuesday,Wednesday,Thursday,Friday"))

    # Subjects
    subj_df = xl.parse("Subjects")
    subj_df.columns = subj_df.columns.str.strip()
    year_subjs = {"SY": [], "TY": [], "BTECH": []}

    for _, row in subj_df.iterrows():
        year = str(row.get("Year", "")).strip().upper()
        div  = str(row.get("Division", "")).strip().upper()
        if not year or not div or year not in year_subjs:
            continue
        name    = str(row.get("Subject Name", "")).strip()
        code    = str(row.get("Subject Code", "")).strip()
        th      = int(row.get("Theory Hrs/Week", 2) or 2)
        lab     = int(row.get("Lab Hrs/Week", 0) or 0)
        tut     = int(row.get("Tutorial Hrs/Week", 0) or 0)
        batches = ls(str(row.get("Batches", "B1,B2,B3")))
        fac     = str(row.get("Theory Faculty", "")).strip()
        lfac    = str(row.get("Lab Faculty", "")).strip() or fac
        tfac    = str(row.get("Tutorial Faculty", "")).strip() or fac
        online  = bl(row.get("Is Online", year == "BTECH"))
        audit   = bl(row.get("Is Audit", False))
        if not name or not fac:
            continue
        ex = next((s for s in year_subjs[year] if s["name"] == name and s["code"] == code), None)
        if ex is None:
            ex = {"name": name, "code": code, "theory_hrs": th, "lab_hrs": lab,
                  "tut_hrs": tut, "batches": batches, "is_online": online, "is_audit": audit,
                  "faculty_per_division": {}, "lab_faculty_per_division": {},
                  "tut_faculty_per_division": {}}
            year_subjs[year].append(ex)
        ex["faculty_per_division"][div]     = fac
        ex["lab_faculty_per_division"][div] = lfac
        ex["tut_faculty_per_division"][div] = tfac

    def divs(year):
        d = set()
        for s in year_subjs[year]:
            d.update(s["faculty_per_division"].keys())
        return sorted(d)

    years = []
    if do_sy and year_subjs["SY"]:
        days_sy = work_days[:]
        if "Saturday" not in days_sy:
            days_sy.append("Saturday")
        years.append({"year_type": "SY", "divisions": divs("SY"),
                      "days": days_sy, "rooms": rooms, "subjects": year_subjs["SY"]})
    if do_ty and year_subjs["TY"]:
        years.append({"year_type": "TY", "divisions": divs("TY"),
                      "days": work_days, "rooms": rooms, "subjects": year_subjs["TY"]})
    if do_btech and year_subjs["BTECH"]:
        years.append({"year_type": "BTECH", "divisions": divs("BTECH"),
                      "days": work_days, "rooms": {"theory": [], "lab": [], "tutorial": []},
                      "subjects": year_subjs["BTECH"]})

    if not years:
        raise ValueError("No valid subjects found. Check the Subjects sheet.")

    return {"hod_faculty": hod_facs, "saturday_faculty": sat_facs, "years": years}
