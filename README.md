# Timetable Assistant for College Faculties

An AI-powered timetable management system for college departments. It combines a conversational assistant for querying existing schedules with an automated generator for creating new, clash-free timetables across all years simultaneously.

Built with Streamlit and Groq (LLaMA 3), developed for the Computer Engineering Department at VIT Pune.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the App](#running-the-app)
- [Usage Guide](#usage-guide)
  - [Chat Assistant](#chat-assistant)
  - [Timetable Generator](#timetable-generator)
- [Scheduling Constraints](#scheduling-constraints)
- [Data Format](#data-format)
- [Tech Stack](#tech-stack)

---

## Overview

The system has two parts:

1. **AI Chat Assistant** — a natural-language interface for querying existing timetables. Ask questions like "Where is SRS right now?" or "Which rooms are free on Wednesday at 2pm?" and get direct answers drawn from the loaded CSV timetable data. The LLM (Groq/LLaMA) is only invoked for open-ended questions that can't be answered with structured data, keeping responses fast and accurate.

2. **Timetable Generator** — an automated scheduler that takes your subjects, faculty, and rooms as input and produces a clash-free timetable for SY, TY, and BTech divisions simultaneously. It enforces all institutional scheduling rules (HOD restrictions, Saturday policies, room occupancy caps, daily load limits, etc.) and exports results to CSV and Excel.

---

## Features

### Chat Assistant
- **Faculty location** — "Where is SRS right now?" returns the room and subject they're currently teaching
- **Availability checks** — "Is AMM free on Tuesday at 10?" checks a specific faculty at a specific time
- **Free slot finder** — "Free slots for SAP on Thursday" lists all open periods for a faculty member that day
- **Room availability** — "Which rooms are free on Wednesday at 2pm?" queries against the full room inventory
- **Division timetable** — "Show TY-A timetable for Monday" returns the full day schedule for a division
- **Faculty timetable** — "Show RVK's full timetable" returns all lectures across the week
- **Subject lookup** — "Who teaches AI?" maps subjects to faculty and divisions
- **Workload** — "What is AMM's workload?" retrieves total weekly hours from the load allocation sheet
- **Clash detection** — detects scheduling conflicts for a given faculty member
- **Guidelines RAG** — questions about institutional rules (e.g. "How many consecutive lectures can be given?") are answered using retrieval-augmented generation over `Guidelines.txt` via sentence-transformers embeddings
- **Real-time awareness** — queries containing "now" or "currently" automatically use the current day and time

### Timetable Generator
- Generates timetables for SY, TY, and BTech in one pass with a shared faculty and room pool
- Enforces all 21 institutional constraints (see [Scheduling Constraints](#scheduling-constraints))
- Two input modes: upload a filled Excel template, or use a step-by-step form wizard
- Downloadable blank Excel template with pre-filled sample data and an instructions sheet
- Results viewable by Division, Faculty, or Room with search
- Export to CSV (all data) or Excel (separate sheets per division, faculty, and room)
- Clash metrics dashboard — shows faculty clashes and room clashes at a glance, with a one-click regenerate button

---

## Architecture

```
User Query
    │
    ▼
app.py  (Streamlit UI)
    │
    ▼
backend/agent/agent.py
    ├── is_guideline_query?  ──YES──► RAG pipeline (rag_guidelines.py)
    │                                 sentence-transformers + Groq LLM
    │
    └── NO ──► router.py  (rule-based entity extraction + routing)
                   │
                   ├── Extracts: day, time, faculty name, subject, room, division
                   │
                   ├── Routes to timetable_tools.py functions:
                   │     get_faculty_location, is_faculty_free, find_free_slot,
                   │     get_free_rooms, get_free_faculty, get_division_timetable,
                   │     get_faculty_timetable, get_workload, get_subject_faculty,
                   │     check_faculty_clash, get_room_usage, ...
                   │
                   └── Fallback: Groq LLM (llama-3.1-8b-instant)
```

The router tries three Groq models in order (`llama-3.1-8b-instant` → `llama3-8b-8192` → `gemma2-9b-it`), falling back automatically on rate-limit errors.

---

## Project Structure

```
New CP/
│
├── app.py                          # Main Streamlit app — chat UI
├── requirements.txt
├── conversion.py                   # PDF-to-CSV conversion helper (pdfplumber)
│
├── pages/
│   └── generate_timetable.py       # Timetable generator UI (multi-step wizard)
│
├── backend/
│   ├── agent/
│   │   ├── agent.py                # Top-level query handler
│   │   └── router.py               # Rule-based query router and entity extractor
│   │
│   └── tools/
│       ├── timetable_tools.py      # All query functions (location, free slots, etc.)
│       ├── rag_guidelines.py       # RAG pipeline for Guidelines.txt
│       ├── _gen_core.py            # Core scheduling algorithm
│       ├── _template_core.py       # Excel template generation and parsing
│       └── timetable_generator.py  # Single-year scheduling wrapper
│
└── data/
    ├── raw/                        # Source timetable PDFs (TY-A.pdf, SY-B.pdf, etc.)
    └── processed/
        ├── TY-A.csv                # Parsed timetable per division
        ├── SY-A.csv
        ├── BTECH-A.csv             # (and so on for each division)
        ├── load_allocation.csv     # Faculty workload data
        ├── rooms.csv               # Room inventory
        ├── Shortform.csv           # Faculty short code ↔ full name mapping
        └── Guidelines.txt          # Institutional scheduling rules (21 constraints)
```

---

## Installation

**Requirements:** Python 3.11+

1. Clone the repository:
   ```bash
   git clone https://github.com/Polar13bear/Time-Table-Assistant-for-College-Faculties.git
   cd "Time-Table-Assistant-for-College-Faculties/New CP"
   ```

2. Create and activate a virtual environment (recommended):
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## Configuration

Create a `.env` file inside the `New CP/` directory:

```
GROQ_API_KEY=your_groq_api_key_here
```

Get a free API key at [console.groq.com](https://console.groq.com). The key is optional — all structured queries (faculty lookup, room availability, timetable display, etc.) work without it. It is only used for open-ended conversational fallbacks and guideline questions.

---

## Running the App

From inside the `New CP/` folder:

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`. The timetable generator is accessible via the "Generate New Timetable" link in the sidebar.

---

## Usage Guide

### Chat Assistant

Type any natural-language question in the chat input. The sidebar also has quick-access sample buttons.

| Query | What it returns |
|---|---|
| `Where is SRS right now?` | Room and subject being taught at the current time |
| `Show TY-A timetable for Monday` | Full Monday schedule for division TY-A |
| `Is AMM free on Tuesday at 10?` | Yes/No with details of what they're teaching if busy |
| `Which rooms are free on Wednesday at 2pm?` | List of unoccupied rooms |
| `Show RVK's full timetable` | Complete weekly schedule for faculty RVK |
| `Who teaches AI?` | Faculty and divisions for the AI subject |
| `What is AMM's workload?` | Total weekly hours from load allocation |
| `Free slots for SAP on Thursday` | All time slots SAP is unscheduled on Thursday |
| `Free faculty on Monday at 11?` | All faculty with no lecture at that time |
| `Does SRS have any clashes?` | Detects any day/time double-bookings |
| `How many consecutive lectures can be given?` | Answered via RAG from Guidelines.txt |

**Faculty names** can be provided as short codes (e.g. `SRS`, `AMM`, `RVK`) or full names. The system resolves them via `Shortform.csv`.

**Time** can be specified in several formats: `10`, `10am`, `10:00`, `2pm`, or as the word `now`/`currently`.

**Days** can be full names (`Monday`) or keywords (`today`, `now`).

---

### Timetable Generator

Access from the sidebar → "🛠️ Generate New Timetable".

#### Option A: Excel Template (recommended)

1. Click **Download Excel Template** — this gives you a pre-filled `.xlsx` with four sheets:
   - **Instructions** — describes every column
   - **Subjects** — one row per subject per division (Year, Division, Subject Name, Theory/Lab/Tutorial hours, Faculty codes)
   - **Rooms** — theory, lab, and tutorial room numbers
   - **Settings** — HOD faculty codes, Saturday faculty, which years to generate, working days

2. Fill in the template with your department's data and save it.

3. Upload the filled file and click **Generate Timetable from Template**.

#### Option B: Manual Form Wizard

A 5-step wizard walks through:
1. **Global Settings** — HOD faculty, Saturday faculty, shared room pools
2. **SY Setup** — number of divisions, working days, subjects per division
3. **TY Setup** — divisions and subjects (Saturday auto-excluded per Rule 15)
4. **BTech Setup** — divisions and subjects (all lectures assigned Online Mode)
5. **Generate & View** — results with metrics, multi-view display, and downloads

#### Viewing Results

After generation, switch between three views using the radio selector:

- **By Division** — tabs per year and division, day-by-day schedule
- **By Faculty** — searchable by short code or name, shows full weekly schedule per faculty
- **By Room** — searchable by room number, shows all bookings per room

#### Downloads

- **CSV** — single flat file with all timetable data
- **Excel** — multi-sheet workbook: one sheet per division, one per faculty, one per room

---

## Scheduling Constraints

The generator enforces the following institutional rules from `Guidelines.txt`:

| Rule | Constraint |
|---|---|
| 1–3 | Theory: 2 hrs/week (1 hr slots, max 2 consecutive). Lab: 2 hrs/week (2 consecutive). Tutorial: 1 hr/week. |
| 4 | A 1-hour gap is required after four consecutive load hours. |
| 5 | SY MDM is offline, taught by department faculty. |
| 6 | Load spread across 5 days per week. |
| 7 | HOD/Dean lectures restricted to 10:00 AM – 3:00 PM. |
| 8 | HOD/Dean kept free after 1:00 PM on Wednesday. |
| 9 | No faculty assigned more than 8 hours in a single day. |
| 11 | College hours: 8:00 AM – 6:00 PM, Monday to Saturday. |
| 13 | Rooms assigned to meet 70–75% occupancy target. |
| 14 | Faculty working Saturday get Monday off. |
| 15 | Saturday kept free for TY (reserved for industry courses). |
| 16 | Audit courses scheduled on Saturday only. |

SY, TY, and BTech timetables are generated in a single pass with a shared faculty and room pool, so conflicts across years are caught and avoided.

---

## Data Format

### Division CSV (`data/processed/TY-A.csv`)

Each CSV represents one division's timetable. Required columns:

| Column | Description |
|---|---|
| `day` | Monday, Tuesday, ... |
| `time` | Slot in `HH:MM-HH:MM` format (e.g. `10:00-11:00`) |
| `subject` | Subject name or code |
| `faculty` | Short code(s), slash-separated for shared lectures (e.g. `RVK/PSK`) |
| `type` | Theory / Lab / Tutorial |
| `room` | Room number, or blank for Online Mode |
| `batch` | Batch label for lab/tutorial (e.g. B1, B2, B3) |

### load_allocation.csv

| Column | Description |
|---|---|
| `name` | Faculty full name |
| `total_load` | Total weekly hours |

### rooms.csv

| Column | Description |
|---|---|
| `roomid` | Room number (e.g. `3305`, `3007A`) |

### Shortform.csv

| Column | Description |
|---|---|
| `Short Form` | Faculty short code (e.g. `SRS`) |
| `Faculty Name` | Full name (e.g. `Dr. Snehal Rathi`) |

### Converting PDFs to CSV

Raw timetable PDFs are stored in `data/raw/`. Use `conversion.py` to extract tables with `pdfplumber`:

```python
import pdfplumber

with pdfplumber.open("data/raw/TY-A.pdf") as pdf:
    page = pdf.pages[0]
    text = page.extract_text()
```

After extraction, clean and save to `data/processed/<DIVISION>.csv` following the column format above.

---

## Tech Stack

| Component | Library | Version |
|---|---|---|
| UI | Streamlit | ≥ 1.30.0 |
| LLM API | Groq (LLaMA 3.1 8B) | ≥ 1.0.0 |
| Data processing | pandas | ≥ 2.0.0 |
| Semantic search | sentence-transformers (`all-MiniLM-L6-v2`) | ≥ 2.0.0 |
| Numerical ops | numpy | ≥ 1.24.0 |
| PDF parsing | pdfplumber | ≥ 0.10.0 |
| Excel export | openpyxl | ≥ 3.1.0 |
| REST API (optional) | FastAPI + uvicorn | ≥ 0.100.0 |
| Env management | python-dotenv | ≥ 1.0.0 |
