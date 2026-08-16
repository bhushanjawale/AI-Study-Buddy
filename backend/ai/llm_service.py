"""
LLM service — provider-agnostic interface.
Primary: Groq (groq SDK). Swap provider via LLM_PROVIDER env var.
"""
import os
import json
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_gemini_client = None
_gemini_model_name = "gemini-2.0-flash"
_groq_client = None
_groq_model_name = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def init_llm():
    """Initialize the LLM client. Called once at app startup."""
    global _gemini_client, _groq_client
    provider = os.getenv("LLM_PROVIDER", "groq").lower()

    if provider == "gemini":
        try:
            from google import genai
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY not set in environment.")
            if not api_key.startswith("AIza"):
                raise ValueError(
                    "GEMINI_API_KEY is not a valid Gemini API key. "
                    "Create one in Google AI Studio; Gemini keys normally start with 'AIza'."
                )
            _gemini_client = genai.Client(api_key=api_key)
            logger.info(f"Gemini LLM initialized (model: {_gemini_model_name}).")
        except Exception as e:
            logger.error(f"LLM initialization failed: {e}")
            raise
    elif provider == "groq":
        try:
            from groq import Groq
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key or not api_key.startswith("gsk_"):
                raise ValueError("GROQ_API_KEY is not set or is invalid.")
            _groq_client = Groq(api_key=api_key)
            logger.info(f"Groq LLM initialized (model: {_groq_model_name}).")
        except Exception as e:
            logger.error(f"LLM initialization failed: {e}")
            raise
    else:
        raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")


def generate_text(prompt: str, temperature: float = 0.3) -> str:
    """
    Generate text from the configured LLM.
    Returns the response string or raises on failure.
    """
    provider = os.getenv("LLM_PROVIDER", "groq").lower()
    if provider == "gemini":
        return _gemini_generate(prompt, temperature)
    if provider == "groq":
        return _groq_generate(prompt, temperature)
    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")


def generate_json(prompt: str, temperature: float = 0.2) -> dict:
    """
    Generate and parse a JSON response from the LLM.
    Raises ValueError if the response is not valid JSON.
    """
    raw = generate_text(prompt, temperature)
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.error(f"LLM returned invalid JSON: {e}\nRaw: {raw[:500]}")
        raise ValueError(f"LLM did not return valid JSON: {e}")


# ── Provider implementations ──────────────────────────────────────────────────

def _gemini_generate(prompt: str, temperature: float) -> str:
    if _gemini_client is None:
        raise RuntimeError("Gemini client not initialized. Call init_llm() first.")
    try:
        from google.genai import types
        response = _gemini_client.models.generate_content(
            model=_gemini_model_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=temperature),
        )
        return response.text
    except Exception as e:
        logger.error(f"Gemini generation error: {e}")
        raise RuntimeError(f"AI generation failed: {e}")


def _groq_generate(prompt: str, temperature: float) -> str:
    """Generate text through Groq's OpenAI-compatible chat completion API."""
    if _groq_client is None:
        raise RuntimeError("Groq client not initialized. Call init_llm() first.")
    try:
        response = _groq_client.chat.completions.create(
            model=_groq_model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("Groq returned an empty response.")
        return content
    except Exception as e:
        logger.error(f"Groq generation error: {e}")
        raise RuntimeError(f"AI generation failed: {e}")
