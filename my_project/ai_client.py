import os
import time
from typing import Optional

try:
    from google import genai
    from google.genai import types
except Exception:
    genai = None
    types = None

API_KEY = os.getenv("GEMINI_API_KEY")
DEFAULT_MODEL = "gemini-flash-lite-latest"


def get_client():
    if not API_KEY:
        return None
    if genai is None:
        return None
    return genai.Client(api_key=API_KEY)


def call_llm(prompt: str, model: str = DEFAULT_MODEL, retries: int = 2) -> str:
    """Call Gemini if available; otherwise return empty string to indicate fallback should be used."""
    if not API_KEY or get_client() is None or types is None:
        return ""
    client = get_client()
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]
    for attempt in range(retries + 1):
        try:
            resp = client.models.generate_content(model=model, contents=contents, config=types.GenerateContentConfig())
            return getattr(resp, "text", str(resp))
        except Exception:
            if attempt == retries:
                raise
            time.sleep(2 ** attempt)


def detect_tags(code: str) -> list:
    """Try to detect language tags using LLM if available, otherwise use pygments heuristics."""
    # Try LLM first
    if API_KEY and genai is not None:
        try:
            prompt = f"Detect programming language(s) for the following code and return a JSON array of short language names:\n\n{code}\n\nOnly return a JSON array."
            resp = call_llm(prompt)
            if resp and resp.strip().startswith("["):
                import json
                try:
                    parsed = json.loads(resp)
                    if isinstance(parsed, list):
                        return parsed
                except Exception:
                    pass
        except Exception:
            pass

    # Fallback heuristics using pygments
    try:
        from pygments.lexers import guess_lexer, ClassNotFound
        lexer = guess_lexer(code)
        return [lexer.name]
    except Exception:
        # simple regex heuristics
        import re
        if re.search(r"\b(def|import|from)\b", code):
            return ["Python"]
        if re.search(r"#include|std::", code):
            return ["C++"]
        if re.search(r"function\s+\w+|console.log", code):
            return ["JavaScript"]
        return ["Unknown"]
