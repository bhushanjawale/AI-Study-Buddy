"""Flashcard generation from RAG-retrieved study material."""
from backend.rag.rag_pipeline import get_context_for_topic, build_context_text
from backend.ai.llm_service import generate_json
from backend.ai.prompt_templates import build_flashcard_prompt
from backend.ai.fallbacks import make_flashcards
from backend.database import firebase
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def generate_flashcards(user_id: str, topic: str, num_cards: int = 10) -> dict:
    """
    Generate flashcards grounded in the user's uploaded study material.

    Returns:
        {"set_id": str, "topic": str, "flashcards": list[{"front": str, "back": str}]}
    """
    # 1. Retrieve relevant context
    chunks = get_context_for_topic(topic, user_id, top_k=10)
    if not chunks:
        raise ValueError(
            "No relevant study material found for this topic. "
            "Please upload notes related to this topic first."
        )

    context = build_context_text(chunks)

    # 2. Generate flashcards via LLM
    prompt = build_flashcard_prompt(context, topic, num_cards)
    try:
        result = generate_json(prompt)
        cards = result.get("flashcards", [])
    except Exception as e:
        logger.warning(f"LLM unavailable; generating note-grounded fallback flashcards: {e}")
        cards = make_flashcards(context, num_cards)
    if not cards:
        raise ValueError("Flashcard generation returned no cards. Try a different topic.")

    # 3. Save to Firebase
    set_id = firebase.save_flashcards(user_id, topic, cards)
    logger.info(f"Generated {len(cards)} flashcards for user={user_id}, topic={topic}")

    return {
        "set_id": set_id,
        "topic": topic,
        "flashcards": cards,
    }
