import pytest

from src.plugins.transform.content_summarize.utils import (
    _process_key_points,
    _split_text_into_chunks,
    _combine_results,
    SummarizeResult,
    ThemeModel,
)


def test_process_key_points_handles_dicts():
    data = [
        {"title": "Launch HN"},
        {"background": "A", "problem": "B"},
        "simple point",
        123,
    ]
    processed = _process_key_points(data)
    assert processed[0] == "Launch HN"
    assert "background:" in processed[1]
    assert processed[2] == "simple point"
    assert processed[3] == "123"


def test_split_text_into_chunks():
    text = "a" * 50
    chunks = _split_text_into_chunks(text, max_tokens=5)  # ~20 chars
    assert len(chunks) == 3
    assert "".join(chunks) == text


def test_combine_results_deduplicates():
    r1 = SummarizeResult(
        summary="s1",
        key_points=["a", "b"],
        themes=[ThemeModel(name="t1", description="", relevance=0.5)],
        metadata={},
    )
    r2 = SummarizeResult(
        summary="s2",
        key_points=["b", "c"],
        themes=[ThemeModel(name="t1", description="", relevance=0.9)],
        metadata={},
    )
    combined = _combine_results([r1, r2], 10, 5)
    assert combined.summary == "s1 s2"
    assert combined.key_points == ["a", "b", "c"]
    assert combined.themes[0].relevance == 0.9
    assert combined.metadata["chunks_processed"] == 2
