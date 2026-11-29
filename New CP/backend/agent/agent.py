import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv
from groq import Groq
from backend.agent.router import route_query
from backend.tools.rag_guidelines import is_guideline_query, answer_guideline_query

load_dotenv()

_client = None

# Pre-build RAG index on startup
try:
    from backend.tools.rag_guidelines import _get_embeddings
    _get_embeddings()
except Exception:
    pass

def _get_client():
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY", "")
        if api_key and api_key != "your_groq_api_key_here":
            _client = Groq(api_key=api_key)
    return _client

SYSTEM_CONTEXT = (
    "You are a timetable assistant for the Computer Engineering Department at VIT Pune. "
    "You answer queries about TY (Third Year) divisions A, B, C, D schedules, faculty, and rooms. "
    "IMPORTANT RULES: "
    "1. When timetable data is provided to you, you MUST use it to answer — never say data is unavailable. "
    "2. Present the data clearly and concisely. "
    "3. If the data says 'No lectures found', then say there is no class at that time. "
    "4. Never make up or assume any schedule information not present in the provided data."
)

# Groq free models to try in order
GROQ_MODELS = ["llama-3.1-8b-instant", "llama3-8b-8192", "gemma2-9b-it"]

def ask(query: str, chat_history: list = None) -> str:
    # 1. Check if it's a guidelines/rules question → RAG pipeline
    if is_guideline_query(query):
        client = _get_client()
        return answer_guideline_query(query, groq_client=client)

    # 2. Tool-based router for timetable data
    tool_result, needs_llm = route_query(query)

    # Direct answer — skip LLM entirely
    if tool_result and not needs_llm:
        return tool_result

    # Tool data exists — return it directly, no LLM needed for formatting
    # LLM only adds latency and risk of hallucination when data is already clean
    if tool_result:
        return tool_result

    # No tool result — pure conversational query, use LLM
    client = _get_client()
    if client is None:
        return "Please set GROQ_API_KEY in your .env file to enable AI responses."

    messages = [{"role": "system", "content": SYSTEM_CONTEXT}]
    if chat_history:
        for msg in chat_history[-4:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": query})

    for model in GROQ_MODELS:
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=512,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            err = str(e)
            if "429" in err or "rate_limit" in err.lower() or "quota" in err.lower():
                continue
            break

    return "I couldn't find information for that query. Try asking about a specific faculty, room, or division."


if __name__ == "__main__":
    print("🎓 VIT Computer Dept — Timetable AI Assistant")
    print("Type 'exit' to quit\n")
    history = []
    while True:
        query = input("You: ").strip()
        if query.lower() in ["exit", "quit"]:
            break
        response = ask(query, history)
        print(f"AI: {response}\n")
        history.append({"role": "user", "content": query})
        history.append({"role": "assistant", "content": response})
