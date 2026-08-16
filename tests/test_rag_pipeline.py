"""
Tests for the core RAG pipeline components.
Run with: pytest tests/ -v
"""
import os
import sys
import tempfile
import numpy as np
import pytest

# Ensure backend is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── Chunker Tests ─────────────────────────────────────────────────────────────

from backend.rag.chunker import chunk_pages, _clean_text, _split_sentences, _build_chunks


class TestChunker:
    def test_clean_text_removes_extra_whitespace(self):
        assert _clean_text("hello   world") == "hello world"

    def test_split_sentences_basic(self):
        text = "Hello world. This is a test. Another sentence."
        sentences = _split_sentences(text)
        assert len(sentences) >= 2

    def test_build_chunks_returns_list(self):
        sentences = ["Sentence one.", "Sentence two.", "Sentence three."]
        chunks = _build_chunks(sentences)
        assert isinstance(chunks, list)
        assert len(chunks) >= 1

    def test_chunk_pages_metadata(self):
        pages = [{"page": 1, "text": "Python lists are ordered and mutable. They support indexing."}]
        chunks = chunk_pages(pages, "doc_001", "user_001", "test.txt")
        assert len(chunks) >= 1
        chunk = chunks[0]
        assert chunk["document_id"] == "doc_001"
        assert chunk["user_id"] == "user_001"
        assert chunk["filename"] == "test.txt"
        assert chunk["page"] == 1
        assert "chunk_id" in chunk
        assert "text" in chunk

    def test_chunk_pages_multiple_pages(self):
        pages = [
            {"page": 1, "text": "First page content about machine learning."},
            {"page": 2, "text": "Second page content about neural networks."},
        ]
        chunks = chunk_pages(pages, "doc_002", "user_001", "ml.txt")
        assert len(chunks) >= 2

    def test_chunk_ids_are_unique(self):
        pages = [{"page": 1, "text": " ".join([f"Sentence {i}." for i in range(100)])}]
        chunks = chunk_pages(pages, "doc_003", "user_001", "big.txt")
        ids = [c["chunk_id"] for c in chunks]
        assert len(ids) == len(set(ids))


# ── Loader Tests ──────────────────────────────────────────────────────────────

from backend.rag.loaders.txt_loader import load_txt


class TestTxtLoader:
    def test_load_txt_basic(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("Hello world. This is a test document.", encoding="utf-8")
        pages = load_txt(str(f))
        assert len(pages) == 1
        assert pages[0]["page"] == 1
        assert "Hello world" in pages[0]["text"]

    def test_load_txt_empty_raises(self, tmp_path):
        f = tmp_path / "empty.txt"
        f.write_text("", encoding="utf-8")
        with pytest.raises(RuntimeError):
            load_txt(str(f))

    def test_load_txt_unicode(self, tmp_path):
        f = tmp_path / "unicode.txt"
        f.write_text("Café résumé naïve", encoding="utf-8")
        pages = load_txt(str(f))
        assert len(pages) == 1


# ── Prompt Template Tests ─────────────────────────────────────────────────────

from backend.ai.prompt_templates import (
    build_rag_prompt, build_summary_prompt,
    build_quiz_prompt, build_flashcard_prompt
)


class TestPromptTemplates:
    def _sample_chunks(self):
        return [
            {"text": "Python lists are mutable.", "filename": "Python.txt", "page": 1},
            {"text": "Tuples are immutable.", "filename": "Python.txt", "page": 2},
        ]

    def test_rag_prompt_contains_question(self):
        prompt = build_rag_prompt("What is a list?", self._sample_chunks())
        assert "What is a list?" in prompt

    def test_rag_prompt_contains_context(self):
        prompt = build_rag_prompt("What is a list?", self._sample_chunks())
        assert "Python lists are mutable" in prompt

    def test_rag_prompt_contains_source(self):
        prompt = build_rag_prompt("What is a list?", self._sample_chunks())
        assert "Python.txt" in prompt

    def test_rag_prompt_modes(self):
        for mode in ["normal", "simple", "exam", "example", "revision"]:
            prompt = build_rag_prompt("test question", self._sample_chunks(), mode)
            assert "test question" in prompt

    def test_summary_prompt_types(self):
        for stype in ["short", "detailed", "bullet", "exam"]:
            prompt = build_summary_prompt("Some text content.", stype)
            assert "Some text content" in prompt

    def test_quiz_prompt_contains_topic(self):
        prompt = build_quiz_prompt("context text", "Machine Learning", "medium", 5, "mcq")
        assert "Machine Learning" in prompt
        assert "5" in prompt

    def test_flashcard_prompt_contains_topic(self):
        prompt = build_flashcard_prompt("context text", "Python", 10)
        assert "Python" in prompt
        assert "10" in prompt


# ── Validator Tests ───────────────────────────────────────────────────────────

from backend.utils.validators import validate_query, allowed_file


class TestValidators:
    def test_empty_query_invalid(self):
        ok, err = validate_query("")
        assert not ok
        assert err

    def test_whitespace_query_invalid(self):
        ok, err = validate_query("   ")
        assert not ok

    def test_short_query_invalid(self):
        ok, err = validate_query("hi")
        assert not ok

    def test_valid_query(self):
        ok, err = validate_query("What is machine learning?")
        assert ok
        assert err == ""

    def test_too_long_query_invalid(self):
        ok, err = validate_query("x" * 2001)
        assert not ok

    def test_allowed_file_extensions(self):
        assert allowed_file("notes.pdf")
        assert allowed_file("notes.txt")
        assert allowed_file("notes.docx")
        assert allowed_file("notes.pptx")

    def test_disallowed_file_extensions(self):
        assert not allowed_file("script.py")
        assert not allowed_file("image.jpg")
        assert not allowed_file("data.csv")
        assert not allowed_file("noextension")


# ── RAG Retriever Tests (with mock vector store) ──────────────────────────────

class TestRetriever:
    def test_empty_query_returns_empty(self, monkeypatch):
        from backend.rag import retriever
        result = retriever.retrieve("", "user_001")
        assert result == []

    def test_has_relevant_context_true(self):
        from backend.rag.retriever import has_relevant_context
        chunks = [{"score": 0.8}, {"score": 0.3}]
        assert has_relevant_context(chunks)

    def test_has_relevant_context_false(self):
        from backend.rag.retriever import has_relevant_context
        chunks = [{"score": 0.1}, {"score": 0.05}]
        assert not has_relevant_context(chunks)

    def test_has_relevant_context_empty(self):
        from backend.rag.retriever import has_relevant_context
        assert not has_relevant_context([])


# ── Quiz Scoring Tests ────────────────────────────────────────────────────────

class TestQuizScoring:
    """Test quiz scoring logic without Firebase/LLM dependencies."""

    def _score(self, answers, questions):
        """Inline scoring logic mirroring quiz_generator.submit_quiz."""
        correct = 0
        for ans in answers:
            idx = ans.get("question_index", 0)
            if idx < len(questions):
                if ans.get("selected", "").strip() == questions[idx].get("correct_answer", "").strip():
                    correct += 1
        total = len(questions)
        return correct, round((correct / total * 100) if total > 0 else 0, 1)

    def test_perfect_score(self):
        questions = [
            {"question": "Q1", "correct_answer": "A"},
            {"question": "Q2", "correct_answer": "B"},
        ]
        answers = [
            {"question_index": 0, "selected": "A"},
            {"question_index": 1, "selected": "B"},
        ]
        score, acc = self._score(answers, questions)
        assert score == 2
        assert acc == 100.0

    def test_letter_key_matches_full_option_text(self):
        from backend.quiz.quiz_generator import _answers_match

        assert _answers_match(
            "A. Neural networks", "A", ["A. Neural networks", "B. Decision trees"]
        )

    def test_answer_comparison_ignores_case_and_extra_whitespace(self):
        from backend.quiz.quiz_generator import _answers_match

        assert _answers_match("  TRUE ", "true", ["True", "False"])

    def test_zero_score(self):
        questions = [{"question": "Q1", "correct_answer": "A"}]
        answers = [{"question_index": 0, "selected": "B"}]
        score, acc = self._score(answers, questions)
        assert score == 0
        assert acc == 0.0

    def test_partial_score(self):
        questions = [
            {"question": "Q1", "correct_answer": "A"},
            {"question": "Q2", "correct_answer": "B"},
            {"question": "Q3", "correct_answer": "C"},
            {"question": "Q4", "correct_answer": "D"},
        ]
        answers = [
            {"question_index": 0, "selected": "A"},
            {"question_index": 1, "selected": "X"},
            {"question_index": 2, "selected": "C"},
            {"question_index": 3, "selected": "X"},
        ]
        score, acc = self._score(answers, questions)
        assert score == 2
        assert acc == 50.0


class TestOfflineStudyFallbacks:
    """The core study features remain useful if the hosted LLM is unavailable."""

    SAMPLE = (
        "Machine learning enables systems to learn patterns from data. "
        "Supervised learning uses labelled examples. "
        "Unsupervised learning finds structure in unlabelled data. "
        "A decision tree splits data according to feature values."
    )

    def test_summary_uses_note_sentences(self):
        from backend.ai.fallbacks import summarize_context
        result = summarize_context(self.SAMPLE, "bullet")
        assert "Supervised learning" in result

    def test_flashcards_are_created_from_notes(self):
        from backend.ai.fallbacks import make_flashcards
        cards = make_flashcards(self.SAMPLE, 3)
        assert len(cards) == 3
        assert all(card["front"] and card["back"] for card in cards)

    def test_quiz_has_correct_answers_in_options(self):
        from backend.ai.fallbacks import make_quiz
        questions = make_quiz(self.SAMPLE, 3, "mcq")
        assert len(questions) == 3
        assert all(q["correct_answer"] in q["options"] for q in questions)
