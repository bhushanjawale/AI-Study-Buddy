"""Quiz generation from RAG-retrieved study material."""
import re
import uuid
from datetime import datetime, timezone

from backend.rag.rag_pipeline import get_context_for_topic, build_context_text
from backend.ai.llm_service import generate_json
from backend.ai.prompt_templates import build_quiz_prompt
from backend.ai.fallbacks import make_quiz
from backend.database import firebase
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def _answers_match(selected: str, correct_answer: str, options: list | None = None) -> bool:
    """Compare answer text while accepting legacy A/B/C/D answer keys."""
    def resolve_option(value: str) -> str:
        value = str(value or "").strip()
        match = re.fullmatch(r"([A-Za-z])\s*[.)\]:-]?", value)
        if match and options:
            index = ord(match.group(1).upper()) - ord("A")
            if 0 <= index < len(options):
                return str(options[index]).strip()
        return value

    def normalize(value: str) -> str:
        return " ".join(resolve_option(value).casefold().split())

    return bool(normalize(selected)) and normalize(selected) == normalize(correct_answer)


def generate_quiz(user_id: str, topic: str, difficulty: str = "medium",
                  num_questions: int = 5, question_type: str = "mcq") -> dict:
    """
    Generate a quiz grounded in the user's uploaded study material.

    Returns:
        {"quiz_id": str, "topic": str, "questions": list, "sources": list}
    """
    # 1. Retrieve relevant context
    chunks = get_context_for_topic(topic, user_id, top_k=10)
    if not chunks:
        raise ValueError(
            "No relevant study material found for this topic. "
            "Please upload notes related to this topic first."
        )

    context = build_context_text(chunks)
    sources = list({c.get("filename") for c in chunks})

    # 2. Generate questions via LLM
    prompt = build_quiz_prompt(context, topic, difficulty, num_questions, question_type)
    try:
        result = generate_json(prompt)
        questions = result.get("questions", [])
    except Exception as e:
        logger.warning(f"LLM unavailable; generating note-grounded fallback quiz: {e}")
        questions = make_quiz(context, num_questions, question_type)
    if not questions:
        raise ValueError("Quiz generation returned no questions. Try a different topic.")

    quiz_id = str(uuid.uuid4())
    return {
        "quiz_id": quiz_id,
        "topic": topic,
        "difficulty": difficulty,
        "question_type": question_type,
        "questions": questions,
        "sources": sources,
    }


def submit_quiz(user_id: str, quiz_id: str, topic: str, answers: list[dict],
                questions: list[dict], difficulty: str = "medium") -> dict:
    """
    Score a submitted quiz and identify weak areas.

    answers: [{"question_index": int, "selected": str}]
    questions: original question list from generate_quiz

    Returns scoring result with weak topic analysis.
    """
    correct = 0
    results = []

    for ans in answers:
        idx = ans.get("question_index", 0)
        if idx >= len(questions):
            continue
        q = questions[idx]
        is_correct = _answers_match(
            ans.get("selected", ""), q.get("correct_answer", ""), q.get("options")
        )
        if is_correct:
            correct += 1
        results.append({
            "question": q.get("question"),
            "selected": ans.get("selected"),
            "correct_answer": q.get("correct_answer"),
            "explanation": q.get("explanation", ""),
            "is_correct": is_correct,
        })

    total = len(questions)
    score = correct
    accuracy = round((correct / total * 100) if total > 0 else 0, 1)

    # Determine performance level
    if accuracy < 50:
        performance = "needs_significant_revision"
        recommendation = f"You need significant revision on {topic}. Review your notes carefully."
    elif accuracy < 70:
        performance = "needs_practice"
        recommendation = f"Keep practicing {topic}. Focus on the questions you got wrong."
    elif accuracy < 85:
        performance = "good_understanding"
        recommendation = f"Good understanding of {topic}! Review the incorrect answers to strengthen further."
    else:
        performance = "strong_understanding"
        recommendation = f"Excellent work on {topic}! You have a strong understanding."

    quiz_result = {
        "quiz_id": quiz_id,
        "uid": user_id,
        "topic": topic,
        "score": score,
        "total_questions": total,
        "accuracy": accuracy,
        "difficulty": difficulty,
        "performance": performance,
        "recommendation": recommendation,
        "results": results,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    firebase.save_quiz_result(quiz_result)
    logger.info(f"Quiz submitted: user={user_id}, topic={topic}, score={score}/{total}")
    return quiz_result
