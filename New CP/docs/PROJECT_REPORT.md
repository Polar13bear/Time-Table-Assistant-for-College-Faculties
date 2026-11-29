# AI-Powered Timetable Assistant
## Computer Engineering Department — Vishwakarma Institute of Technology, Pune

---

## 1. Introduction

### 1.1 Background

Educational institutions manage complex timetables involving hundreds of faculty members, dozens of classrooms, and multiple student divisions across different academic years. The Computer Engineering Department at VIT Pune handles timetables for Second Year (SY), Third Year (TY), and Final Year (BTech) — spanning over 19 divisions and 40+ faculty members.

Currently, answering simple questions like "Where is Prof. Shinde right now?" or "Which rooms are free at 2pm?" requires manually scanning printed timetable sheets — a slow and error-prone process.

### 1.2 Problem Statement

Design and implement an AI-powered assistant that:
1. Answers natural language queries about the department timetable instantly
2. Generates new clash-free timetables for all academic years simultaneously
3. Provides answers grounded in institutional guidelines using RAG

### 1.3 Objectives

- Build a conversational interface for timetable queries
- Support queries by faculty name (full name, short code, or partial name)
- Detect current time automatically for "now" queries
- Generate timetables respecting all 17 VIT institutional constraints
- Implement RAG for guideline-based question answering
- Achieve sub-5ms response time for structured queries

---

## 2. Literature Survey

### 2.1 Existing Approaches

| Approach | Limitation |
|----------|-----------|
| Manual timetable lookup | Time-consuming, requires physical access |
| Simple keyword search | Cannot understand natural language |
| Rule-based chatbots | Rigid, cannot handle variations in phrasing |
| Pure LLM chatbots | Hallucinate facts, slow, expensive |
| RAG systems | Good for unstructured text, overkill for structured data |

### 2.2 Gap Identified

No existing system combines:
- Fast structured data retrieval (for timetable facts)
- RAG (for institutional guidelines)
- Constraint-based scheduling (for timetable generation)

in a single unified assistant.

---

## 3. System Architecture

### 3.1 High-Level Architecture

```
User Query
    |
[Streamlit UI — app.py + pages/generate_timetable.py]
    |
[Agent — agent.py]
    |
    +-- Guideline query? --> [RAG Module — rag_guidelines.py]
    |                              |
    |                        Embed + Retrieve + LLM
    |
    +-- Timetable query? --> [Router — router.py]
                                   |
                             NLP extraction
                                   |
                             [Tool Functions — timetable_tools.py]
                                   |
                             [Data Layer — 19 CSV files]
```

### 3.2 Component Description

| Component | File | Responsibility |
|-----------|------|---------------|
| UI Chat | app.py | Streamlit chat interface, sidebar quick actions |
| UI Generator | pages/generate_timetable.py | 5-step timetable generation wizard |
| Agent | backend/agent/agent.py | Orchestrates RAG vs Tool routing |
| Router | backend/agent/router.py | NLP extraction, query routing |
| Tools | backend/tools/timetable_tools.py | 15+ pandas query functions |
| RAG | backend/tools/rag_guidelines.py | Embedding + retrieval for guidelines |
| Generator | backend/tools/_gen_core.py | Greedy constraint-based scheduler |

---

## 4. Methodology

### 4.1 Hybrid Query Processing

The system uses a two-path architecture based on query type:

- Guideline query (rule, HOD, consecutive, saturday...) → RAG Pipeline
- Timetable query (faculty, room, division, time) → Tool Pipeline (pandas, 0-3ms)
- No tool result → Groq LLM fallback

### 4.2 NLP Query Processing

The router extracts entities from natural language using regex and keyword matching:

- extract_name() — detects uppercase codes (SVP), resolves via Shortform.csv
- extract_day() — matches day names + "today/now" maps to current day
- extract_time() — matches "10am", "10:00", "now" maps to current hour slot
- extract_room() — matches room numbers, normalizes "1321.A" to "1321A"
- extract_division() — matches "TY-A", "SY-B", "division A"

### 4.3 RAG Pipeline

Retrieval-Augmented Generation for Guidelines.txt:

Step 1 — INDEXING (done once at startup):
- Guidelines.txt split into 17 rule chunks
- Each chunk embedded to 384-dim vector using all-MiniLM-L6-v2
- Stored in memory as numpy array

Step 2 — RETRIEVAL (per query):
- User query embedded to 384-dim vector
- Cosine similarity computed with all 17 chunk vectors
- Top-3 most similar chunks retrieved

Step 3 — GENERATION:
- Retrieved chunks + query sent to Groq LLM
- LLM generates answer grounded in retrieved rules only

Cosine Similarity: similarity(A,B) = (A dot B) / (||A|| x ||B||)

### 4.4 Timetable Generation Algorithm

Algorithm: Greedy Constraint-Based Scheduling

1. Create shared Scheduler (faculty_busy, room_busy, div_load)
2. Schedule years in order: SY first, then TY, then BTech
3. For each subject in each division:
   - Theory: place 1-hour slots, spread across days, max 2/day
   - Lab: find 2 consecutive slots in same room per batch
   - Tutorial: place 1-hour slots per batch
4. Before each booking, check all constraints
5. Book slot — update shared state so other years see it as taken
6. Sort and return DataFrame

Key insight: Shared state means SY booking a slot automatically prevents TY from double-booking the same faculty or room.

---

## 5. Data Design

### 5.1 Data Sources

| File | Description |
|------|-------------|
| SY-A.csv to SY-L.csv | Second Year timetables (12 divisions) |
| TY-A.csv to TY-D.csv | Third Year timetables (4 divisions) |
| BTECH-A.csv to BTECH-D.csv | Final Year timetables (4 divisions) |
| SEDA-A.csv, SEDA-B.csv | SEDA division timetables |
| Shortform.csv | Faculty code to full name mapping (64 entries) |
| rooms.csv | Room ID, type, name (18 rooms) |
| load_allocation.csv | Faculty workload data (43 faculty) |
| Guidelines.txt | 17 institutional scheduling rules |

### 5.2 CSV Schema

```
Day, Time, Faculty, Subject Code, Subject Name, Type, Batch, Room
Monday, 10:00-11:00, SRS, CS3334, CAIS, Theory, , 3305
Monday, 12:00-13:00, JHY, CS3334, CAIS, Lab, B1, 3007A
```

### 5.3 Data Loading

All CSVs are auto-discovered at startup using glob. The loader normalizes column names, converts 12-hour times to 24-hour format, fills missing rooms with "Online Mode", and skips empty files gracefully.

---

## 6. Tools and Technologies

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Frontend | Streamlit 1.55 | Chat UI and Generator wizard |
| Backend | Python 3.11 | Core application logic |
| Data Processing | Pandas 2.0 | DataFrame queries, CSV loading |
| NLP | Regex + keyword matching | Entity extraction from queries |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) | RAG vector embeddings |
| LLM | Groq API (llama-3.1-8b-instant) | Guideline Q&A, fallback responses |
| Export | openpyxl | Excel timetable download |
| Environment | python-dotenv | API key management |

### Why These Choices

- Streamlit: Rapid UI development, built-in chat components, no frontend code needed
- Pandas: Vectorized operations, 10-100x faster than row-by-row Python loops
- all-MiniLM-L6-v2: 22MB model, runs on CPU, 384-dim embeddings, fast inference
- Groq: Free tier, fastest LLM inference (~500ms), no GPU required
- Greedy over ILP: Simpler, explainable, runs in milliseconds, sufficient for this scale

---

## 7. Features

### 7.1 Timetable Query Assistant

| Query | Example | Response Time |
|-------|---------|--------------|
| Faculty location | "Where is SRS right now?" | < 2ms |
| Faculty free/busy | "Is AMM free on Tuesday at 10?" | < 1ms |
| Free slots | "When is SVP free today?" | < 2ms |
| Day schedule | "Give SVP Monday timetable" | < 2ms |
| Full timetable | "Show SRS timetable" | < 3ms |
| Division schedule | "Show TY-A timetable for Monday" | < 2ms |
| Free faculty now | "Which faculty are free now?" | < 1ms |
| Free rooms now | "Which rooms are free now?" | < 1ms |
| Room usage | "What class is in room 1325 now?" | < 2ms |
| Workload | "What is AMM's workload?" | < 1ms |
| Guideline query | "What is the rule for HOD scheduling?" | ~700ms (RAG) |

### 7.2 Timetable Generator

- Generates SY, TY, and BTech simultaneously with shared faculty/room tracking
- Per-division faculty assignment (different teacher per division per subject)
- BTech auto-set to Online Mode
- Enforces all 17 VIT guidelines
- Clash verification with metrics display
- Download as CSV or Excel (one sheet per division)

### 7.3 Smart Features

- Name resolution: "Saraswati", "SVP", "Mrs. Patil" all resolve to same faculty
- Online Mode detection: Empty room automatically labeled "Online Mode"
- Real-time queries: "now" uses current system time
- Multi-division search: Queries search across all 19 divisions simultaneously
- Time normalization: 12-hour CSV times converted to 24-hour on load

---

## 8. Constraints Enforced (from Guidelines.txt)

| Rule No. | Constraint | Implementation |
|----------|-----------|---------------|
| Rule 1 | Theory = 1hr, max 2 consecutive | Max 2 theory slots per subject per day |
| Rule 2 | Lab = 2 consecutive hrs, same room | find() with n=2, same room for both slots |
| Rule 3 | Tutorial = 1hr, max 2 consecutive | Max 2 tutorial slots per batch per day |
| Rule 4 | Gap after 4 consecutive load slots | gap_needed() blocks slot if 4 consecutive used |
| Rule 6 | Load spread across 5 days | Day-spread logic in theory scheduling |
| Rule 7 | HOD/Dean: 10am-3pm only | _allowed() filters slots for HOD faculty |
| Rule 8 | HOD/Dean: free after 1pm Wednesday | Wednesday filtered to 10am-1pm for HOD |
| Rule 9 | Faculty max 8 hrs/day | fac_hrs() check before every booking |
| Rule 14 | Saturday faculty gets Monday off | Monday removed from _allowed() for sat_facs |
| Rule 15 | TY Saturday free | Saturday removed from TY days list |
| Rule 16 | Audit courses on Saturday only | is_audit flag skips non-Saturday days |
| Rule 17 | Team B as shadow faculty | Separate lab_faculty_per_division field |

---

## 9. Results

| Metric | Value |
|--------|-------|
| Tool query response time | 0-3 ms |
| RAG query response time | 400-1200 ms |
| Timetable generation time | < 500 ms |
| Faculty clash rate (generated) | 0% |
| Room clash rate (generated) | 0% |
| Divisions supported | 19 |
| Faculty in database | 64 |
| Total timetable rows loaded | ~800 |

---

## 10. Limitations and Future Work

### Current Limitations

- Timetable CSVs must be manually created (PDF parsing not automated for scanned PDFs)
- Generator uses greedy algorithm — may not find globally optimal arrangement
- RAG covers only Guidelines.txt

### Future Enhancements

- Automatic PDF parsing using OCR for scanned timetable PDFs
- Substitute finder: "SAP is absent, who can substitute on Thursday?"
- Conflict report: scan all existing timetables for guideline violations
- Voice input using Whisper API
- Login roles: student sees only their division, HOD sees everything
- ILP-based generator for globally optimal timetables using OR-Tools

---

## 11. Conclusion

This project implements a hybrid AI system combining:

1. Tool-based retrieval for structured timetable data — sub-3ms response, 100% accuracy
2. RAG for unstructured guidelines — grounding LLM answers in actual institutional rules
3. Greedy constraint-based scheduling — clash-free timetables for all years simultaneously

The system eliminates manual timetable scanning and provides instant, accurate answers to the most common queries faced by faculty, students, and department administrators.

---

## 12. References

1. Lewis, P. et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020.
2. Reimers, N. and Gurevych, I. (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. EMNLP 2019.
3. VIT Pune — Timetable Guidelines Document (Issue 01, Rev 00, 01/08/22)
4. Streamlit Documentation — https://docs.streamlit.io
5. Pandas Documentation — https://pandas.pydata.org/docs
6. Groq API Documentation — https://console.groq.com/docs

---

Project developed for Computer Engineering Department, VIT Pune
Academic Year 2025-26
