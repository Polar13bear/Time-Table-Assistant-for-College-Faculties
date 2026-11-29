"""
RAG (Retrieval-Augmented Generation) for VIT Timetable Guidelines.
Uses sentence-transformers for embeddings + cosine similarity for retrieval.
Answers questions about institutional rules from Guidelines.txt.
"""

import os
import re
import numpy as np

GUIDELINES_PATH = "data/processed/Guidelines.txt"
_chunks = []
_embeddings = None
_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        # small, fast model — no GPU needed
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def _load_and_chunk():
    """Load Guidelines.txt and split into meaningful chunks."""
    global _chunks
    if _chunks:
        return _chunks

    if not os.path.exists(GUIDELINES_PATH):
        return []

    with open(GUIDELINES_PATH, encoding="utf-8") as f:
        text = f.read()

    # Split on numbered rules (1., 2., 3. ...)
    raw = re.split(r'\n(?=\d+\.)', text.strip())
    chunks = []
    for chunk in raw:
        chunk = chunk.strip()
        if len(chunk) > 20:   # skip header/footer noise
            chunks.append(chunk)

    _chunks = chunks
    return _chunks


def _get_embeddings():
    global _embeddings
    if _embeddings is not None:
        return _embeddings

    chunks = _load_and_chunk()
    if not chunks:
        return None

    model = _get_model()
    _embeddings = model.encode(chunks, convert_to_numpy=True)
    return _embeddings


def _cosine_sim(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)


def retrieve(query: str, top_k: int = 3) -> list[str]:
    """Return top_k most relevant guideline chunks for the query."""
    embeddings = _get_embeddings()
    if embeddings is None:
        return []

    model = _get_model()
    q_emb = model.encode([query], convert_to_numpy=True)[0]

    scores = [_cosine_sim(q_emb, e) for e in embeddings]
    top_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

    return [_chunks[i] for i in top_idx if scores[i] > 0.2]


def answer_guideline_query(query: str, groq_client=None) -> str:
    """
    RAG pipeline:
    1. Retrieve relevant guideline chunks
    2. Pass to LLM with context, or return chunks directly if no LLM
    """
    chunks = retrieve(query, top_k=3)
    if not chunks:
        return "No relevant guidelines found."

    context = "\n\n".join(f"Rule: {c}" for c in chunks)

    if groq_client is None:
        # No LLM — return retrieved chunks directly
        return f"Relevant guidelines:\n\n{context}"

    prompt = (
        f"You are an assistant for VIT Pune timetable guidelines.\n\n"
        f"Relevant rules from the guidelines:\n{context}\n\n"
        f"Question: {query}\n\n"
        f"Answer based only on the guidelines above:"
    )

    models = ["llama-3.1-8b-instant", "llama3-8b-8192", "gemma2-9b-it"]
    for model in models:
        try:
            resp = groq_client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400,
                temperature=0.2,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            if "429" in str(e) or "rate_limit" in str(e).lower():
                continue
            break

    return f"Relevant guidelines:\n\n{context}"


def is_guideline_query(q: str) -> bool:
    """Detect if a query is about rules/guidelines rather than timetable data."""
    keywords = [
        "rule", "guideline", "constraint", "policy", "norm",
        "allowed", "permitted", "how many hours", "consecutive",
        "hod", "dean", "saturday", "audit", "mdm", "load",
        "what is the rule", "what are the rules", "can faculty",
        "is it allowed", "maximum", "minimum", "gap", "break",
        "when should", "how should", "requirement", "regulation"
    ]
    q_lower = q.lower()
    return any(k in q_lower for k in keywords)
