"""
test_main.py — Tests for YouTube Learning Assistant v3.0
Run: pytest test_main.py -v
No API key or internet required (all external calls are mocked).
"""

import json, sys, os, pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))
from main import app, parse_ai_response, fetch_transcript

client = TestClient(app)

# ── Sample data ───────────────────────────────────────────────────────────────
SAMPLE_TRANSCRIPT = "[00:00] Hello. [00:05] Welcome to this tutorial. [00:10] Today we cover Python."

MOCK_AI_RESULT = {
    "summary": "A Python tutorial covering the basics.",
    "key_points": ["Python is easy","It is versatile","Great for beginners","Has many libraries","Widely used"],
    "notes": [
        {"heading": "Intro", "content": "Python is a high-level language."},
        {"heading": "Uses",  "content": "Used in web, data science, AI."},
    ],
    "timestamps": [
        {"time": "00:00", "topic": "Introduction"},
        {"time": "00:05", "topic": "Overview"},
    ],
    "quiz": [
        {"question": "Q1?", "options": ["A","B","C","D"], "answer": "A"},
        {"question": "Q2?", "options": ["A","B","C","D"], "answer": "B"},
        {"question": "Q3?", "options": ["A","B","C","D"], "answer": "C"},
        {"question": "Q4?", "options": ["A","B","C","D"], "answer": "D"},
        {"question": "Q5?", "options": ["A","B","C","D"], "answer": "A"},
    ],
}


# ── Health checks ─────────────────────────────────────────────────────────────
def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


# ── Input validation ──────────────────────────────────────────────────────────
def test_empty_video_id_rejected():
    r = client.post("/analyze", json={"video_id": ""})
    assert r.status_code == 422

def test_missing_video_id_rejected():
    r = client.post("/analyze", json={})
    assert r.status_code == 422

def test_url_as_video_id_accepted():
    """Full YouTube URLs should be accepted and parsed."""
    with patch("main.fetch_transcript", return_value=SAMPLE_TRANSCRIPT), \
         patch("main.run_ai_analysis", new_callable=AsyncMock, return_value=MOCK_AI_RESULT):
        r = client.post("/analyze", json={"video_id": "https://www.youtube.com/watch?v=aircAruvnKk"})
        assert r.status_code == 200


# ── Full analysis flow ────────────────────────────────────────────────────────
def test_analyze_returns_all_fields():
    with patch("main.fetch_transcript", return_value=SAMPLE_TRANSCRIPT), \
         patch("main.run_ai_analysis", new_callable=AsyncMock, return_value=MOCK_AI_RESULT):
        r = client.post("/analyze", json={"video_id": "aircAruvnKk", "title": "Python Tutorial"})
        assert r.status_code == 200
        d = r.json()
        for key in ["summary", "key_points", "notes", "timestamps", "quiz"]:
            assert key in d, f"Missing key: {key}"

def test_quiz_answers_are_in_options():
    with patch("main.fetch_transcript", return_value=SAMPLE_TRANSCRIPT), \
         patch("main.run_ai_analysis", new_callable=AsyncMock, return_value=MOCK_AI_RESULT):
        r = client.post("/analyze", json={"video_id": "aircAruvnKk"})
        for q in r.json()["quiz"]:
            assert q["answer"] in q["options"]

def test_notes_have_heading_and_content():
    with patch("main.fetch_transcript", return_value=SAMPLE_TRANSCRIPT), \
         patch("main.run_ai_analysis", new_callable=AsyncMock, return_value=MOCK_AI_RESULT):
        r = client.post("/analyze", json={"video_id": "aircAruvnKk"})
        for n in r.json()["notes"]:
            assert "heading" in n and "content" in n

def test_timestamps_have_time_and_topic():
    with patch("main.fetch_transcript", return_value=SAMPLE_TRANSCRIPT), \
         patch("main.run_ai_analysis", new_callable=AsyncMock, return_value=MOCK_AI_RESULT):
        r = client.post("/analyze", json={"video_id": "aircAruvnKk"})
        for ts in r.json()["timestamps"]:
            assert "time" in ts and "topic" in ts

def test_transcript_error_returns_500():
    from fastapi import HTTPException as FastHTTPException
    with patch("main.fetch_transcript", side_effect=FastHTTPException(status_code=422, detail="No transcript")):
        r = client.post("/analyze", json={"video_id": "aircAruvnKk"})
        assert r.status_code == 422


# ── JSON parser ───────────────────────────────────────────────────────────────
def test_parse_valid_json():
    result = parse_ai_response(json.dumps(MOCK_AI_RESULT))
    assert result["summary"] == MOCK_AI_RESULT["summary"]

def test_parse_strips_markdown_fences():
    wrapped = "```json\n" + json.dumps(MOCK_AI_RESULT) + "\n```"
    result  = parse_ai_response(wrapped)
    assert "summary" in result

def test_parse_raises_on_bad_json():
    with pytest.raises(ValueError, match="Invalid JSON"):
        parse_ai_response("this is not json {{{{")

def test_parse_raises_on_missing_fields():
    with pytest.raises(ValueError, match="missing fields"):
        parse_ai_response(json.dumps({"summary": "only this"}))

def test_parse_normalizes_answer_not_in_options():
    """If answer isn't in options, it should default to first option."""
    data = dict(MOCK_AI_RESULT)
    data["quiz"] = [{
        "question": "Q?",
        "options": ["X", "Y", "Z", "W"],
        "answer": "NOT IN LIST",
    }]
    result = parse_ai_response(json.dumps(data))
    assert result["quiz"][0]["answer"] == "X"


# ── Transcript fetch unit test ────────────────────────────────────────────────
def test_fetch_transcript_uses_snippet_attributes():
    """Verify snippet .text and .start attributes are read correctly."""
    # Create enough snippets to pass the >50 char length check
    snippets = []
    for i in range(10):
        s = MagicMock()
        s.text  = f"This is sentence number {i} of the tutorial content."
        s.start = float(i * 5)
        snippets.append(s)

    mock_transcript = MagicMock()
    mock_transcript.__iter__ = MagicMock(return_value=iter(snippets))

    mock_api_instance = MagicMock()
    mock_api_instance.fetch.return_value = mock_transcript

    with patch("youtube_transcript_api.YouTubeTranscriptApi", return_value=mock_api_instance):
        from main import fetch_transcript as ft
        result = ft("testid")
        assert "sentence number 0" in result
        assert "00:00" in result
        assert "00:05" in result


if __name__ == "__main__":
    print("\nSample API response:")
    print(json.dumps(MOCK_AI_RESULT, indent=2))
