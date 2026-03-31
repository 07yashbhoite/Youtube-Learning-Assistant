"""
main.py — YouTube Learning Assistant Backend v3.1
Supports both Groq (free) and OpenAI. Groq is used if GROQ_API_KEY is set.

Run: python main.py
"""

import os, re, json, asyncio, logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator
from openai import AsyncOpenAI
from dotenv import load_dotenv
import uvicorn

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(title="YouTube Learning Assistant", version="3.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── AI client — Groq or OpenAI ────────────────────────────────────────────────
_ai_client = None
_ai_model  = None

def get_ai_client():
    global _ai_client, _ai_model
    if _ai_client is not None:
        return _ai_client

    groq_key   = os.getenv("GROQ_API_KEY",   "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    if groq_key:
        # Groq uses the same API shape as OpenAI — just a different base_url
        _ai_client = AsyncOpenAI(
            api_key=groq_key,
            base_url="https://api.groq.com/openai/v1",
        )
        _ai_model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        log.info(f"AI provider: Groq  |  model: {_ai_model}")
    elif openai_key:
        _ai_client = AsyncOpenAI(api_key=openai_key)
        _ai_model  = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        log.info(f"AI provider: OpenAI  |  model: {_ai_model}")
    else:
        raise HTTPException(
            status_code=500,
            detail=(
                "No API key found.\n\n"
                "Add one of these to backend/.env and restart:\n\n"
                "  GROQ_API_KEY=gsk_...      (free — console.groq.com)\n"
                "  OPENAI_API_KEY=sk-...     (paid — platform.openai.com)"
            )
        )
    return _ai_client

def get_model() -> str:
    get_ai_client()
    return _ai_model

# ── Request / Response models ─────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    video_id: str
    title: str = ""

    @field_validator("video_id")
    @classmethod
    def clean_video_id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("video_id cannot be empty")
        m = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", v)
        if m:
            return m.group(1)
        if re.match(r"^[A-Za-z0-9_-]{11}$", v):
            return v
        raise ValueError(f"Invalid video_id: '{v}'")

class AnalyzeResponse(BaseModel):
    summary:    str
    key_points: list[str]
    notes:      list[dict]
    timestamps: list[dict]
    quiz:       list[dict]

# ── Transcript fetching ───────────────────────────────────────────────────────
def fetch_transcript(video_id: str) -> str:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api._errors import (
            TranscriptsDisabled, NoTranscriptFound,
            VideoUnavailable, CouldNotRetrieveTranscript,
        )
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="Run: pip install youtube-transcript-api"
        )

    api = YouTubeTranscriptApi()
    transcript = None
    last_error = None

    for langs in [["en", "en-US", "en-GB"], None]:
        try:
            transcript = api.fetch(video_id, languages=langs) if langs else api.fetch(video_id)
            break
        except (NoTranscriptFound, CouldNotRetrieveTranscript) as e:
            last_error = e
        except TranscriptsDisabled:
            raise HTTPException(status_code=422, detail=f"Captions are disabled for '{video_id}'.")
        except VideoUnavailable:
            raise HTTPException(status_code=422, detail=f"Video '{video_id}' is unavailable.")
        except Exception as e:
            last_error = e

    if transcript is None:
        raise HTTPException(
            status_code=422,
            detail=(
                f"No transcript found for '{video_id}'.\n\n"
                f"Reason: {last_error}\n\n"
                "Make sure the video has CC captions enabled."
            )
        )

    lines = []
    for snippet in transcript:
        start = getattr(snippet, "start", 0)
        text  = getattr(snippet, "text", "").replace("\n", " ").strip()
        if not text:
            continue
        sec = int(start)
        lines.append(f"[{sec//60:02d}:{sec%60:02d}] {text}")

    full = "\n".join(lines)
    full = re.sub(r"\[Music\]",    "", full, flags=re.IGNORECASE)
    full = re.sub(r"\[Applause\]", "", full, flags=re.IGNORECASE)
    full = re.sub(r"\[Laughter\]", "", full, flags=re.IGNORECASE)
    full = re.sub(r"&#39;",  "'", full)
    full = re.sub(r"&amp;",  "&", full)
    full = re.sub(r" {2,}",  " ", full).strip()

    if len(full) < 50:
        raise HTTPException(status_code=422, detail="Transcript is empty or too short.")

    log.info(f"Transcript ready: {len(full)} chars, {len(lines)} lines")
    return full[:14000]

# ── AI prompt & call ──────────────────────────────────────────────────────────
SYSTEM_PROMPT = """\
You are an expert educational content analyst.
Analyze the YouTube video transcript and return a JSON object.
Return ONLY valid JSON — no markdown, no code fences, no extra text.

Required structure:
{
  "summary": "3-5 sentence paragraph summarizing the video",
  "key_points": ["point 1", "point 2", "point 3", "point 4", "point 5"],
  "notes": [
    {"heading": "Topic Name", "content": "Detailed notes for this topic."}
  ],
  "timestamps": [
    {"time": "MM:SS", "topic": "What is covered at this point"}
  ],
  "quiz": [
    {
      "question": "A question based on the content",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "answer": "Exact text of the correct option"
    }
  ]
}

Rules:
- key_points: exactly 5
- notes: 4-6 items
- timestamps: 5-8 items in MM:SS format
- quiz: exactly 5 questions with 4 options each
- answer must be the EXACT text of one of the options
"""

async def run_ai_analysis(title: str, transcript: str) -> dict:
    prompt = f"Video Title: {title}\n\nTranscript:\n{transcript}"
    client = get_ai_client()
    model  = get_model()
    last_err = None

    for attempt in range(1, 4):
        try:
            log.info(f"AI request attempt {attempt}/3 (model: {model})")
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
                temperature=0.3,
                max_tokens=4000,
                response_format={"type": "json_object"},
            )
            raw = resp.choices[0].message.content or ""
            return parse_ai_response(raw)
        except HTTPException:
            raise
        except Exception as e:
            last_err = e
            log.warning(f"AI attempt {attempt} failed: {e}")
            if attempt < 3:
                await asyncio.sleep(2 ** attempt)

    raise last_err or RuntimeError("All AI attempts failed")


def parse_ai_response(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text  = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    text = text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON from AI: {e}. Raw: {raw[:300]}")

    required = ["summary", "key_points", "notes", "timestamps", "quiz"]
    missing  = [k for k in required if k not in data]
    if missing:
        raise ValueError(f"AI response missing fields: {missing}")

    data["summary"]    = str(data.get("summary") or "")
    data["key_points"] = [str(p) for p in (data.get("key_points") or [])]

    notes = []
    for n in (data.get("notes") or []):
        if isinstance(n, dict):
            notes.append({"heading": str(n.get("heading", "")), "content": str(n.get("content", ""))})
    data["notes"] = notes

    timestamps = []
    for t in (data.get("timestamps") or []):
        if isinstance(t, dict):
            timestamps.append({"time": str(t.get("time", "00:00")), "topic": str(t.get("topic", ""))})
    data["timestamps"] = timestamps

    quiz = []
    for q in (data.get("quiz") or []):
        if isinstance(q, dict) and q.get("options"):
            opts = [str(o) for o in q["options"]]
            ans  = str(q.get("answer", ""))
            if ans not in opts and opts:
                ans = opts[0]
            quiz.append({"question": str(q.get("question", "")), "options": opts, "answer": ans})
    data["quiz"] = quiz
    return data

# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/")
async def root():
    groq_key   = bool(os.getenv("GROQ_API_KEY"))
    openai_key = bool(os.getenv("OPENAI_API_KEY"))
    provider   = "groq" if groq_key else ("openai" if openai_key else "none")
    return {"status": "ok", "version": "3.1.0", "provider": provider}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/transcript/{video_id}")
async def test_transcript(video_id: str):
    transcript = fetch_transcript(video_id)
    return {
        "video_id": video_id,
        "chars":    len(transcript),
        "lines":    transcript.count("\n") + 1,
        "preview":  transcript[:600] + ("..." if len(transcript) > 600 else ""),
    }

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest):
    log.info(f"analyze → video_id={req.video_id!r}  title={req.title[:50]!r}")
    transcript = fetch_transcript(req.video_id)
    title      = req.title.strip() or f"YouTube Video ({req.video_id})"
    try:
        result = await run_ai_analysis(title, transcript)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI error: {str(e)}")
    log.info(f"analyze ✓ video_id={req.video_id!r}")
    return result

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    groq_set   = bool(os.getenv("GROQ_API_KEY"))
    openai_set = bool(os.getenv("OPENAI_API_KEY"))
    provider   = "Groq  (free)" if groq_set else ("OpenAI" if openai_set else "⚠ NO KEY SET")
    print()
    print("=" * 55)
    print("  YouTube Learning Assistant — Backend v3.1")
    print(f"  Provider:   {provider}")
    print(f"  Server:     http://localhost:{port}")
    print(f"  Health:     http://localhost:{port}/health")
    print(f"  Test:       http://localhost:{port}/transcript/aircAruvnKk")
    print("=" * 55)
    print()
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True, log_level="info")
