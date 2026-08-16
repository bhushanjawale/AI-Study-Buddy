"""
All LLM prompt templates in one place.
Each function returns a fully-formed prompt string.
"""

RAG_SYSTEM_PROMPT = """You are an AI Study Buddy helping a student learn.

Answer the student's question using ONLY the provided study material context below.
Use simple, student-friendly language.
Do NOT invent facts not supported by the context.
If the answer cannot be found in the provided material, say exactly:
"I couldn't find enough relevant information in your uploaded study material. Try asking differently or upload additional notes."
Always cite which document/page your answer comes from."""


def build_rag_prompt(question: str, context_chunks: list[dict], mode: str = "normal") -> str:
    """Build a complete RAG prompt with retrieved context."""
    context_text = _format_context(context_chunks)
    mode_instruction = _mode_instruction(mode)

    return f"""{RAG_SYSTEM_PROMPT}

{mode_instruction}

--- STUDY MATERIAL CONTEXT ---
{context_text}
--- END CONTEXT ---

Student Question: {question}

Answer:"""


def build_summary_prompt(text: str, summary_type: str = "bullet") -> str:
    formats = {
        "short": "Write a concise 3-5 sentence summary.",
        "detailed": "Write a detailed summary covering all major concepts.",
        "bullet": "Summarize as bullet points grouped by topic.",
        "exam": """Format as exam revision notes with these sections:
## Quick Summary
## Key Terms
## Important Concepts
## Exam Focus Points""",
    }
    instruction = formats.get(summary_type, formats["bullet"])

    return f"""You are an AI Study Buddy. {instruction}

Use simple, student-friendly language. Be concise and accurate.

TEXT TO SUMMARIZE:
{text[:8000]}

Summary:"""


def build_quiz_prompt(context: str, topic: str, difficulty: str,
                      num_questions: int, question_type: str) -> str:
    type_instructions = {
        "mcq": "multiple-choice questions with 4 options (A, B, C, D). Mark the correct answer.",
        "true_false": "true/false questions.",
        "short_answer": "short-answer questions with a concise expected answer.",
    }
    type_instr = type_instructions.get(question_type, type_instructions["mcq"])

    return f"""You are an AI Study Buddy generating a quiz from study material.

Generate exactly {num_questions} {difficulty}-difficulty {type_instr}
Topic: {topic}

Rules:
- Base questions ONLY on the provided study material.
- Include an explanation for each answer.
- Include the source reference (filename and page if available).
- Return ONLY valid JSON — no markdown, no extra text.

JSON format:
{{
  "questions": [
    {{
      "question": "...",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "correct_answer": "A. Full text of the correct option",
      "explanation": "...",
      "source": "filename, Page X"
    }}
  ]
}}
For multiple choice, correct_answer must exactly match one item in options; do not return only A, B, C, or D.
For true/false: options = ["True", "False"], correct_answer = "True" or "False".
For short_answer: options = [], correct_answer = "expected answer text".

STUDY MATERIAL:
{context[:6000]}

JSON:"""


def build_flashcard_prompt(context: str, topic: str, num_cards: int = 10) -> str:
    return f"""You are an AI Study Buddy creating flashcards from study material.

Generate exactly {num_cards} flashcards for the topic: {topic}

Rules:
- Base flashcards ONLY on the provided study material.
- Front: a clear question or term.
- Back: a concise, accurate answer or definition.
- Return ONLY valid JSON — no markdown, no extra text.

JSON format:
{{
  "flashcards": [
    {{"front": "...", "back": "..."}}
  ]
}}

STUDY MATERIAL:
{context[:6000]}

JSON:"""


def build_recommendation_prompt(weak_topics: list[str], quiz_history: list[dict]) -> str:
    topics_str = ", ".join(weak_topics) if weak_topics else "None identified yet"
    return f"""You are an AI Study Buddy providing personalized study recommendations.

Weak topics identified: {topics_str}
Recent quiz performance: {quiz_history[-3:] if quiz_history else 'No quizzes yet'}

Provide 3-5 specific, actionable study recommendations.
Be encouraging and practical. Keep it concise."""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _format_context(chunks: list[dict]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk.get("filename", "Unknown")
        page = chunk.get("page")
        page_str = f", Page {page}" if page else ""
        parts.append(f"[{i}] Source: {source}{page_str}\n{chunk['text']}")
    return "\n\n".join(parts) if parts else "No context available."


def _mode_instruction(mode: str) -> str:
    instructions = {
        "normal": "Explain clearly and accurately.",
        "simple": "Explain as if teaching a complete beginner. Use very simple words and short sentences.",
        "exam": """Structure your answer for exam preparation:
1. Definition
2. Key Points
3. Example
4. Advantages / Disadvantages (if applicable)
5. Important exam note""",
        "example": "Explain using a real-world analogy or concrete example.",
        "revision": "Give concise revision notes with bullet points. Focus on what's most important to remember.",
        "quiz": "Generate 3 practice questions based on the context and the student's question topic.",
    }
    return instructions.get(mode, instructions["normal"])
