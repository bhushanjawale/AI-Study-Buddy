"""Deterministic, note-grounded responses used when an LLM is unavailable.

These helpers keep the study tools useful during local development and whenever
an external model provider is temporarily unavailable.  They never introduce
facts outside the retrieved study material.
"""
from __future__ import annotations

import re


def sentences(text: str, limit: int | None = None) -> list[str]:
    """Return clean, non-trivial sentences from retrieved note text."""
    items = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    result = []
    seen = set()
    for item in items:
        item = " ".join(item.split()).strip(" -\t")
        if len(item) < 25 or item.lower() in seen:
            continue
        seen.add(item.lower())
        result.append(item)
        if limit and len(result) >= limit:
            break
    return result


def answer_from_chunks(question: str, chunks: list[dict], mode: str = "normal") -> str:
    """Create a concise answer from the highest-ranked retrieved excerpts."""
    facts = sentences(" ".join(c.get("text", "") for c in chunks), limit=8)
    if not facts:
        return "I found the notes, but could not extract enough readable text to answer this question."

    prefix = "Based on your uploaded notes"
    if mode == "simple":
        prefix = "In simple terms"
    elif mode == "revision":
        return "## Revision notes\n" + "\n".join(f"- {fact}" for fact in facts[:6])
    elif mode == "exam":
        return "## Key answer\n" + "\n".join(f"- {fact}" for fact in facts[:6])
    elif mode == "quiz":
        return "## Practice questions\n" + "\n".join(
            f"{i + 1}. Explain: {fact}" for i, fact in enumerate(facts[:3])
        )
    return f"{prefix}, here are the key points relevant to “{question}”:\n\n" + "\n".join(
        f"- {fact}" for fact in facts[:6]
    )


def summarize_context(context: str, summary_type: str) -> str:
    facts = sentences(context, limit=12)
    if not facts:
        return "No readable content was found in the selected notes."
    if summary_type == "short":
        return " ".join(facts[:4])
    if summary_type == "exam":
        return "## Quick Summary\n" + " ".join(facts[:3]) + "\n\n## Important Concepts\n" + "\n".join(
            f"- {fact}" for fact in facts[3:10]
        )
    return "\n".join(f"- {fact}" for fact in facts)


def make_flashcards(context: str, count: int) -> list[dict]:
    facts = sentences(context, limit=max(count * 2, count))
    if not facts:
        return []
    cards = []
    for i, fact in enumerate(facts[:count]):
        lead = fact.split(".", 1)[0]
        cards.append({"front": f"What should you remember about this point?\n\n{lead}", "back": fact})
    return cards


def make_quiz(context: str, count: int, question_type: str) -> list[dict]:
    facts = sentences(context, limit=max(count + 3, 8))
    if not facts:
        return []
    questions = []
    for index, fact in enumerate(facts[:count]):
        if question_type == "short_answer":
            questions.append({"question": "State the following key idea from your notes.", "options": [], "correct_answer": fact, "explanation": fact})
            continue
        if question_type == "true_false":
            questions.append({"question": fact, "options": ["True", "False"], "correct_answer": "True", "explanation": "This statement is directly supported by your uploaded notes."})
            continue
        distractors = [candidate for candidate in facts if candidate != fact][:3]
        options = [fact, *distractors]
        questions.append({
            "question": "Which statement is supported by your study material?",
            "options": options,
            "correct_answer": fact,
            "explanation": "The correct option is taken directly from your uploaded notes.",
        })
    return questions
