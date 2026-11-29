# Timetable Assistant for College Faculties

An AI-powered timetable management system for college departments. It combines a conversational assistant for querying existing schedules with an automated generator for creating new, clash-free timetables.

Built with Streamlit and Groq (LLaMA 3), it was developed for the Computer Engineering Department at VIT Pune.

---

## Features

**AI Chat Assistant**
- Ask natural-language questions about faculty schedules, room availability, and workloads
- Queries like "Where is SRS right now?", "Is AMM free on Tuesday at 10?", or "Which rooms are free on Wednesday at 2pm?" are answered directly from timetable data — the LLM is only invoked when structured data alone can't answer
- Supports faculty location lookup, free-slot finding, clash detection, and division timetables

**Timetable Generator**
- Generates clash-free timetables for SY, TY, and BTech divisions simultaneously
- Respects constraints: HOD restricted hours, Saturday off rules, max daily load per faculty, no room double-booking
- Input via a downloadable Excel template or a step-by-step form
- Exports to CSV and Excel (sheets per division, faculty, and room)

---

## Project Structure

```
New CP/
├── app.py                  # Streamlit chat UI (main entry point)
├── requirements.txt
├── pages/
│   └── generate_timetable.py   # Timetable generator UI
├── backend/
│   ├── agent/
│   │   ├── agent.py        # Query handler: routes to tools or Groq LLM
│   │   └── router.py       # Rule-based query router and entity extractor
│   └── tools/
│       ├── timetable_tools.py  # Query tools (faculty lookup, free slots, etc.)
│       ├── timetable_generator.py  # Core scheduling algorithm
│       ├── rag_guidelines.py   # RAG pipeline for department guidelines
│       ├── _gen_core.py        # Timetable generation core
│       └── _template_core.py  # Excel template parsing/generation
└── data/
    ├── raw/                # Source timetable PDFs
    └── processed/          # Parsed CSV timetables per division
```

---

## Setup

**Prerequisites:** Python 3.11+

1. Clone the repository and navigate to the `New CP` folder:
   ```bash
   git clone <repo-url>
   cd "New CP"
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Create a `.env` file with your Groq API key:
   ```
   GROQ_API_KEY=your_groq_api_key_here
   ```
   Get a free key at [console.groq.com](https://console.groq.com). The assistant works without it for structured queries; the key is only needed for open-ended conversational fallbacks.

4. Run the app:
   ```bash
   streamlit run app.py
   ```

---

## Usage

**Chat Assistant** — open the app and ask questions in natural language:

| Example query | What it does |
|---|---|
| `Where is SRS right now?` | Current location of a faculty member |
| `Show TY-A timetable for Monday` | Division schedule for a day |
| `Is AMM free on Tuesday at 10?` | Availability check |
| `Which rooms are free on Wednesday at 2pm?` | Room availability |
| `What is AMM's workload?` | Total weekly lecture hours |
| `Who teaches AI?` | Subject-to-faculty mapping |

**Timetable Generator** — click "Generate New Timetable" in the sidebar:

1. Download the Excel template, fill in subjects, faculty, and rooms, then upload it back — or use the manual form wizard.
2. The generator assigns slots while respecting all scheduling constraints.
3. View results by division, faculty, or room, and download as CSV or Excel.

---

## Tech Stack

| Component | Library |
|---|---|
| UI | Streamlit |
| LLM | Groq API (LLaMA 3.1 8B) |
| Data processing | pandas |
| PDF parsing | pdfplumber |
| Semantic search (RAG) | sentence-transformers |
| Excel export | openpyxl |

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | Optional | Groq API key for LLM-based fallback responses |
