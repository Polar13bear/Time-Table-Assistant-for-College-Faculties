import streamlit as st
import pandas as pd
import io
from backend.tools._gen_core import generate_all, DAYS, ALL_SLOTS
from backend.tools._template_core import generate_template, parse_template

st.set_page_config(page_title="Generate Timetable", page_icon="📅", layout="wide")
st.title("📅 Timetable Generator")
st.caption("Generates SY, TY, and BTech timetables simultaneously — shared faculty & rooms, zero clashes.")

# ── Session state ─────────────────────────────────────────────────────────────
for k, v in [("gen_step", 1), ("gen_config", {}), ("gen_result", None)]:
    if k not in st.session_state:
        st.session_state[k] = v


def _day_order(day):
    return ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"].index(day) if day in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"] else 99


def _show_results(df, warnings, config):
    """Results display: by Division, by Faculty, by Room — with downloads."""
    if warnings:
        with st.expander(f"⚠️ {len(warnings)} warning(s)", expanded=False):
            for w in warnings:
                st.warning(w)

    if df.empty:
        st.error("Could not generate timetable. Add more rooms or reduce subjects.")
        return

    # ── Metrics ───────────────────────────────────────────────────────────
    fc = sum(1 for (_, _, f), g in df[df["Faculty"] != ""].groupby(["Day", "Time", "Faculty"])
             if len(g) > 1)
    rc = sum(1 for (_, _, r), g in
             df[~df["Room"].isin(["Online Mode", ""])].groupby(["Day", "Time", "Room"])
             if len(g) > 1)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Slots", len(df))
    m2.metric("Divisions", df["Division"].nunique())
    m3.metric("Faculty", df["Faculty"].str.split("/").explode().str.strip().nunique())
    m4.metric("Faculty Clashes", fc, delta_color="inverse")
    m5.metric("Room Clashes", rc, delta_color="inverse")

    if fc == 0 and rc == 0:
        st.success("Clash-free timetable generated!")
    else:
        st.warning("Some clashes found — try regenerating.")

    # ── View selector ─────────────────────────────────────────────────────
    view = st.radio("View timetable by:", ["Division", "Faculty", "Room"],
                    horizontal=True, key="tt_view")
    st.divider()

    years = df["Year"].unique().tolist() if "Year" in df.columns else ["ALL"]

    # ── VIEW: By Division ─────────────────────────────────────────────────
    if view == "Division":
        year_tabs = st.tabs(years)
        for ytab, year in zip(year_tabs, years):
            with ytab:
                ydf = df[df["Year"] == year] if "Year" in df.columns else df
                divisions = sorted(ydf["Division"].unique().tolist())
                div_tabs = st.tabs(divisions)
                for dtab, div in zip(div_tabs, divisions):
                    with dtab:
                        ddf = ydf[ydf["Division"] == div].drop(
                            columns=[c for c in ["Year", "Division"] if c in ydf.columns])
                        for day in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]:
                            day_df = ddf[ddf["Day"] == day]
                            if day_df.empty:
                                continue
                            st.markdown(f"**{day}**")
                            st.dataframe(day_df.drop(columns=["Day"]).reset_index(drop=True),
                                         use_container_width=True, hide_index=True)

    # ── VIEW: By Faculty ──────────────────────────────────────────────────
    elif view == "Faculty":
        # Expand slash-separated faculty into individual rows
        fac_df = df.copy()
        fac_df["Faculty_single"] = fac_df["Faculty"].str.split("/")
        fac_df = fac_df.explode("Faculty_single")
        fac_df["Faculty_single"] = fac_df["Faculty_single"].str.strip()
        fac_df = fac_df[fac_df["Faculty_single"] != ""]

        all_facs = sorted(fac_df["Faculty_single"].unique().tolist())

        # Search box
        search = st.text_input("Search faculty (short code or name)", key="fac_search",
                               placeholder="e.g. RVK or Radhika")
        if search:
            from backend.tools.timetable_tools import resolve_name
            code = resolve_name(search).upper()
            all_facs = [f for f in all_facs if code in f.upper() or search.lower() in f.lower()]

        if not all_facs:
            st.info("No faculty found matching that search.")
        else:
            fac_tabs = st.tabs(all_facs[:20])  # cap at 20 tabs
            for ftab, fac in zip(fac_tabs, all_facs[:20]):
                with ftab:
                    fdf = fac_df[fac_df["Faculty_single"] == fac].drop(
                        columns=["Faculty_single"])
                    # show full name if available
                    try:
                        from backend.tools.timetable_tools import full_name
                        st.caption(f"Full name: {full_name(fac)}")
                    except Exception:
                        pass
                    for day in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]:
                        day_df = fdf[fdf["Day"] == day]
                        if day_df.empty:
                            continue
                        st.markdown(f"**{day}**")
                        show_cols = [c for c in ["Year","Division","Time","Subject","Type","Batch","Room"]
                                     if c in day_df.columns]
                        st.dataframe(day_df[show_cols].reset_index(drop=True),
                                     use_container_width=True, hide_index=True)

    # ── VIEW: By Room ─────────────────────────────────────────────────────
    elif view == "Room":
        room_df = df[~df["Room"].isin(["Online Mode", "", "nan"])].copy()
        all_rooms = sorted(room_df["Room"].astype(str).unique().tolist())

        search_r = st.text_input("Search room number", key="room_search",
                                  placeholder="e.g. 3305 or 3007A")
        if search_r:
            all_rooms = [r for r in all_rooms if search_r.upper() in r.upper()]

        if not all_rooms:
            st.info("No rooms found matching that search.")
        else:
            room_tabs = st.tabs(all_rooms[:20])
            for rtab, room in zip(room_tabs, all_rooms[:20]):
                with rtab:
                    rdf = room_df[room_df["Room"] == room]
                    for day in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]:
                        day_df = rdf[rdf["Day"] == day].sort_values("Time")
                        if day_df.empty:
                            continue
                        st.markdown(f"**{day}**")
                        show_cols = [c for c in ["Year","Division","Time","Subject","Faculty","Type","Batch"]
                                     if c in day_df.columns]
                        st.dataframe(day_df[show_cols].reset_index(drop=True),
                                     use_container_width=True, hide_index=True)

        # Also show online lectures count
        online_count = len(df[df["Room"] == "Online Mode"])
        if online_count:
            st.info(f"{online_count} Online Mode lectures not shown above.")

    # ── Downloads ─────────────────────────────────────────────────────────
    st.divider()
    st.markdown("**Download**")
    dc1, dc2, dc3 = st.columns(3)

    dc1.download_button("⬇️ CSV (all)", df.to_csv(index=False).encode(),
                        "timetable_all.csv", "text/csv")

    # Excel: one sheet per division + one per faculty + one per room
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        # By division
        for div in sorted(df["Division"].unique()):
            sheet = df[df["Division"] == div].drop(
                columns=[c for c in ["Division"] if c in df.columns])
            sheet.to_excel(writer, sheet_name=f"Div_{div[:25]}", index=False)
        # By faculty (individual)
        fac_exp = df.copy()
        fac_exp["Faculty_single"] = fac_exp["Faculty"].str.split("/")
        fac_exp = fac_exp.explode("Faculty_single")
        fac_exp["Faculty_single"] = fac_exp["Faculty_single"].str.strip()
        for fac in sorted(fac_exp["Faculty_single"].dropna().unique()):
            if not fac:
                continue
            fsheet = fac_exp[fac_exp["Faculty_single"] == fac].drop(columns=["Faculty_single"])
            fsheet.to_excel(writer, sheet_name=f"Fac_{fac[:25]}", index=False)
        # By room
        for room in sorted(df[~df["Room"].isin(["Online Mode",""])]["Room"].unique()):
            rsheet = df[df["Room"] == room]
            rsheet.to_excel(writer, sheet_name=f"Room_{str(room)[:25]}", index=False)

    dc2.download_button("⬇️ Excel (div+faculty+room)",
                        buf.getvalue(), "timetable_full.xlsx",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    if dc3.button("🔄 Regenerate"):
        st.session_state.gen_result = None
        st.rerun()

# ── Mode selector ─────────────────────────────────────────────────────────────
mode = st.radio("How do you want to provide input?",
                ["Upload Excel Template", "Fill Form Manually"],
                horizontal=True)
st.divider()

# ════════════════════════════════════════════════════════════════════════════
# TEMPLATE UPLOAD MODE
# ════════════════════════════════════════════════════════════════════════════
if mode == "Upload Excel Template":
    c1, c2 = st.columns(2)

    # Download blank template
    with c1:
        st.subheader("Step 1 — Download Template")
        st.caption("Fill in the Excel file offline, then upload it back.")
        tpl_bytes = generate_template()
        st.download_button(
            "⬇️ Download Excel Template",
            data=tpl_bytes,
            file_name="timetable_input_template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )
        st.markdown("""
        **Template has 4 sheets:**
        - **Instructions** — explains every column
        - **Subjects** — one row per subject per division
        - **Rooms** — theory / lab / tutorial room numbers
        - **Settings** — HOD faculty, Saturday faculty, which years to generate
        """)

    # Upload filled template
    with c2:
        st.subheader("Step 2 — Upload Filled Template")
        uploaded = st.file_uploader("Upload your filled Excel file",
                                    type=["xlsx"],
                                    key="tpl_upload")
        if uploaded:
            try:
                config = parse_template(uploaded.read())
                years_info = [f"{y['year_type']} ({len(y['divisions'])} divs, {len(y['subjects'])} subjects)"
                              for y in config["years"]]
                st.success(f"Template parsed successfully!")
                for info in years_info:
                    st.write(f"  - {info}")

                if st.button("🚀 Generate Timetable from Template", type="primary",
                             use_container_width=True):
                    with st.spinner("Generating clash-free timetable..."):
                        df, warnings = generate_all(config)
                        st.session_state.gen_result = (df, warnings)
                    st.rerun()

            except Exception as e:
                st.error(f"Error reading template: {e}")
                st.info("Make sure you used the downloaded template and filled all required columns.")

    # Show results if available
    if st.session_state.gen_result:
        df, warnings = st.session_state.gen_result
        _show_results(df, warnings, config if 'config' in dir() else {})

    st.stop()  # don't render the manual wizard below

step = st.session_state.gen_step

# ── Progress ──────────────────────────────────────────────────────────────────
labels = ["Global Settings", "SY Setup", "TY Setup", "BTech Setup", "Generate"]
pcols  = st.columns(5)
for i, (col, label) in enumerate(zip(pcols, labels)):
    bg = "#1f77b4" if i+1==step else ("#4caf50" if i+1<step else "#ddd")
    col.markdown(
        f"<div style='text-align:center;padding:5px;border-radius:8px;"
        f"background:{bg};color:{'white' if bg!='#ddd' else '#555'};font-weight:bold'>"
        f"{i+1}. {label}</div>", unsafe_allow_html=True)
st.divider()


def subject_form(year_label: str, divisions: list, is_btech: bool = False) -> list:
    """Render subject input form, return list of subject dicts."""
    n = st.number_input(f"Number of subjects for {year_label}", 1, 20, 3,
                        key=f"nsubj_{year_label}")
    subjects = []
    for i in range(int(n)):
        with st.expander(f"Subject {i+1}", expanded=(i == 0)):
            c1, c2 = st.columns(2)
            name = c1.text_input("Name", key=f"{year_label}_sn_{i}", placeholder="e.g. AI")
            code = c2.text_input("Code", key=f"{year_label}_sc_{i}", placeholder="e.g. CS3202")

            if not is_btech:
                c3, c4, c5 = st.columns(3)
                th  = c3.number_input("Theory hrs/week", 0, 6, 2, key=f"{year_label}_th_{i}")
                lab = c4.number_input("Lab hrs/week",    0, 6, 2, key=f"{year_label}_lb_{i}")
                tut = c5.number_input("Tutorial hrs/week", 0, 4, 1, key=f"{year_label}_tt_{i}")
                bat = st.text_input("Batches (comma sep)", value="B1,B2,B3",
                                    key=f"{year_label}_bt_{i}")
                batches = [b.strip() for b in bat.split(",") if b.strip()]
                is_audit = st.checkbox("Audit course (Saturday only)", key=f"{year_label}_aud_{i}")
            else:
                th, lab, tut = 2, 0, 0
                batches, is_audit = [], False

            st.markdown("**Faculty per division:**")
            fac_map, lfac_map, tfac_map = {}, {}, {}
            dcols = st.columns(min(len(divisions), 4))
            for j, div in enumerate(divisions):
                with dcols[j % 4]:
                    st.caption(div)
                    fac_map[div] = st.text_input("Theory", key=f"{year_label}_f_{i}_{j}",
                                                  placeholder="e.g. RVK")
                    if not is_btech and lab > 0:
                        lfac_map[div] = st.text_input("Lab (blank=auto assign)",
                                                       key=f"{year_label}_lf_{i}_{j}",
                                                       placeholder="auto")
                    if not is_btech and tut > 0:
                        tfac_map[div] = st.text_input("Tutorial", key=f"{year_label}_tf_{i}_{j}",
                                                       placeholder="blank=theory fac")

            subjects.append({
                "name": name, "code": code,
                "theory_hrs": th, "lab_hrs": lab, "tut_hrs": tut,
                "batches": batches, "is_online": is_btech, "is_audit": is_audit,
                "faculty_per_division": fac_map,
                "lab_faculty_per_division": {d: lfac_map.get(d) or fac_map.get(d,"") for d in divisions},
                "tut_faculty_per_division": {d: tfac_map.get(d) or fac_map.get(d,"") for d in divisions},
            })
    return subjects


# ════════════════════════════════════════════════════════════════════════════
# STEP 1 — Global settings
# ════════════════════════════════════════════════════════════════════════════
if step == 1:
    st.subheader("Step 1: Global Settings")
    st.caption("These apply across all years — shared faculty constraints and rooms.")

    c1, c2 = st.columns(2)
    hod_raw = c1.text_input("HOD/Dean faculty codes (Rule 7 & 8)",
                             placeholder="e.g. SRS,AMM",
                             value=st.session_state.gen_config.get("hod_raw",""))
    sat_raw = c2.text_input("Faculty working Saturday → Monday off (Rule 14)",
                             placeholder="e.g. RVK,SAP")

    st.markdown("**Shared Rooms** (used across all years)")
    rc1, rc2, rc3 = st.columns(3)
    t_rooms = rc1.text_input("Theory Rooms",   value="3305,2305,1411,1412,1413,1324,1325")
    l_rooms = rc2.text_input("Lab Rooms",      value="3007A,3007B,1321A,1326,1327,1329,3108A,3108B")
    u_rooms = rc3.text_input("Tutorial Rooms", value="1402,1303,3102,1328,1410")

    st.markdown("**Which years to generate?**")
    yc1, yc2, yc3 = st.columns(3)
    do_sy    = yc1.checkbox("SY (Second Year)",  value=True)
    do_ty    = yc2.checkbox("TY (Third Year)",   value=True)
    do_btech = yc3.checkbox("BTech (Final Year)", value=True)

    if st.button("Next →", type="primary"):
        if not (do_sy or do_ty or do_btech):
            st.error("Select at least one year.")
        else:
            st.session_state.gen_config = {
                "hod_faculty":      [h.strip() for h in hod_raw.split(",") if h.strip()],
                "saturday_faculty": [f.strip() for f in sat_raw.split(",") if f.strip()],
                "hod_raw": hod_raw,
                "rooms": {
                    "theory":   [r.strip() for r in t_rooms.split(",") if r.strip()],
                    "lab":      [r.strip() for r in l_rooms.split(",") if r.strip()],
                    "tutorial": [r.strip() for r in u_rooms.split(",") if r.strip()],
                },
                "do_sy": do_sy, "do_ty": do_ty, "do_btech": do_btech,
                "years": []
            }
            # skip steps for unchecked years
            st.session_state.gen_step = 2
            st.rerun()

# ════════════════════════════════════════════════════════════════════════════
# STEP 2 — SY
# ════════════════════════════════════════════════════════════════════════════
elif step == 2:
    if not st.session_state.gen_config.get("do_sy"):
        st.session_state.gen_step = 3; st.rerun()

    st.subheader("Step 2: Second Year (SY)")
    n_div = st.number_input("Number of SY divisions", 1, 20, 4, key="sy_ndiv")
    sy_divs = []
    dcols = st.columns(min(int(n_div), 6))
    for i in range(int(n_div)):
        with dcols[i % 6]:
            sy_divs.append(st.text_input(f"Div {i+1}", value=f"SY-{chr(65+i)}", key=f"sy_div_{i}"))

    st.markdown("**SY Working Days**")
    day_cols = st.columns(6)
    sy_days = []
    for col, day in zip(day_cols, DAYS + ["Saturday"]):
        if col.checkbox(day, value=True, key=f"sy_day_{day}"):
            sy_days.append(day)

    subjects = subject_form("SY", [d.strip().upper() for d in sy_divs if d.strip()])

    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        st.session_state.gen_step = 1; st.rerun()
    if c2.button("Next →", type="primary"):
        divs = [d.strip().upper() for d in sy_divs if d.strip()]
        st.session_state.gen_config["years"].append({
            "year_type": "SY", "divisions": divs,
            "days": sy_days,
            "rooms": st.session_state.gen_config["rooms"],
            "subjects": [s for s in subjects if s["name"].strip()]
        })
        st.session_state.gen_step = 3; st.rerun()

# ════════════════════════════════════════════════════════════════════════════
# STEP 3 — TY
# ════════════════════════════════════════════════════════════════════════════
elif step == 3:
    if not st.session_state.gen_config.get("do_ty"):
        st.session_state.gen_step = 4; st.rerun()

    st.subheader("Step 3: Third Year (TY)")
    st.caption("Rule 15: Saturday auto-excluded for TY (kept free for industry courses).")
    n_div = st.number_input("Number of TY divisions", 1, 20, 4, key="ty_ndiv")
    ty_divs = []
    dcols = st.columns(min(int(n_div), 6))
    for i in range(int(n_div)):
        with dcols[i % 6]:
            ty_divs.append(st.text_input(f"Div {i+1}", value=f"TY-{chr(65+i)}", key=f"ty_div_{i}"))

    subjects = subject_form("TY", [d.strip().upper() for d in ty_divs if d.strip()])

    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        st.session_state.gen_step = 2; st.rerun()
    if c2.button("Next →", type="primary"):
        divs = [d.strip().upper() for d in ty_divs if d.strip()]
        st.session_state.gen_config["years"].append({
            "year_type": "TY", "divisions": divs,
            "days": DAYS,   # Saturday excluded by generator (Rule 15)
            "rooms": st.session_state.gen_config["rooms"],
            "subjects": [s for s in subjects if s["name"].strip()]
        })
        st.session_state.gen_step = 4; st.rerun()

# ════════════════════════════════════════════════════════════════════════════
# STEP 4 — BTech
# ════════════════════════════════════════════════════════════════════════════
elif step == 4:
    if not st.session_state.gen_config.get("do_btech"):
        st.session_state.gen_step = 5; st.rerun()

    st.subheader("Step 4: BTech (Final Year)")
    st.info("BTech lectures are Online Mode — no room allocation needed.")
    n_div = st.number_input("Number of BTech divisions", 1, 10, 2, key="bt_ndiv")
    bt_divs = []
    dcols = st.columns(min(int(n_div), 6))
    for i in range(int(n_div)):
        with dcols[i % 6]:
            bt_divs.append(st.text_input(f"Div {i+1}", value=f"BTECH-{chr(65+i)}", key=f"bt_div_{i}"))

    subjects = subject_form("BTECH", [d.strip().upper() for d in bt_divs if d.strip()],
                            is_btech=True)

    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        st.session_state.gen_step = 3; st.rerun()
    if c2.button("🚀 Generate All Timetables", type="primary"):
        divs = [d.strip().upper() for d in bt_divs if d.strip()]
        st.session_state.gen_config["years"].append({
            "year_type": "BTECH", "divisions": divs,
            "days": DAYS,
            "rooms": {"theory":[],"lab":[],"tutorial":[]},
            "subjects": [s for s in subjects if s["name"].strip()]
        })
        st.session_state.gen_result = None
        st.session_state.gen_step = 5; st.rerun()

# ════════════════════════════════════════════════════════════════════════════
# STEP 5 — Results
# ════════════════════════════════════════════════════════════════════════════
elif step == 5:
    config = st.session_state.gen_config

    if st.session_state.gen_result is None:
        with st.spinner("Generating clash-free timetable for all years..."):
            df, warnings = generate_all(config)
            st.session_state.gen_result = (df, warnings)

    df, warnings = st.session_state.gen_result
    _show_results(df, warnings, config)

    st.divider()
    if st.button("← Start Over"):
        for k in ["gen_step", "gen_config", "gen_result"]:
            del st.session_state[k]
        st.rerun()
