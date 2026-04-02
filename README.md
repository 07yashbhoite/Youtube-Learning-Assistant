# 🎓 YouTube Learning Assistant

> Transform any YouTube video into structured notes, summaries, timestamps, and an interactive quiz — powered by AI.

![Chrome Extension](https://img.shields.io/badge/Chrome-Extension-blue?logo=googlechrome)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi)
![Groq](https://img.shields.io/badge/AI-Groq%20%7C%20OpenAI-orange)
![Python](https://img.shields.io/badge/Python-3.10+-yellow?logo=python)

---

## What it does

Open any YouTube video, click **Analyze Video**, and get:

| Feature | Description |
|---|---|
| 📄 **Summary** | 3–5 sentence overview of the entire video |
| ✅ **Key Points** | 5 most important takeaways |
| 📝 **Structured Notes** | Topic-by-topic notes with headings |
| ⏱ **Timeline** | Clickable timestamps that jump to that moment in the video |
| 🧠 **Quiz** | 5 multiple-choice questions with instant feedback |

---



## Project Structure

```
youtube-learning-assistant/
├── extension/               # Chrome Extension (Manifest V3)
│   ├── manifest.json        # Extension config
│   ├── content.js           # Sidebar UI injected into YouTube
│   ├── styles.css           # Sidebar styles
│   ├── popup.html/js        # Toolbar popup
│   ├── background.js        # Service worker
│   └── icons/               # Extension icons
│
└── backend/                 # Python FastAPI server
    ├── main.py              # API server + AI logic + transcript fetching
    ├── requirements.txt     # Python dependencies
    ├── .env.example         # Environment variable template
    └── test_main.py         # 16 tests
```

---

## Setup

### Prerequisites
- Python 3.10+
- Google Chrome
- A free Groq API key → [console.groq.com](https://console.groq.com/keys)

---

### 1. Backend

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Set up environment
copy .env.example .env       # Windows
cp .env.example .env         # Mac/Linux
```

Open `.env` and add your Groq key:
```
GROQ_API_KEY=gsk_your-key-here
GROQ_MODEL=llama-3.3-70b-versatile
PORT=8000
```

Start the server:
```bash
python main.py
```

Verify it works → open in browser: **http://localhost:8000/health**

Test transcript fetch: **http://localhost:8000/transcript/aircAruvnKk**

---

### 2. Chrome Extension

1. Open Chrome → go to `chrome://extensions/`
2. Enable **Developer Mode** (top-right toggle)
3. Click **Load unpacked**
4. Select the `extension/` folder
5. Extension appears in your toolbar ✅

---

### 3. Use It

1. Open any YouTube video with captions (CC)
2. Click the extension icon in the toolbar
3. Click **Switch to YouTube Tab**
4. Click **Analyze Video** in the sidebar
5. Wait ~5 seconds for results

---

## How It Works

```
User clicks "Analyze Video"
        │
        ▼
Extension sends video_id to backend
        │
        ▼
Backend fetches transcript (youtube-transcript-api)
        │
        ▼
Backend sends transcript to Groq/OpenAI
        │
        ▼
AI returns structured JSON (summary, notes, quiz...)
        │
        ▼
Extension renders results in sidebar
```

The transcript is fetched **server-side** — this bypasses YouTube's browser Content Security Policy (CSP) which blocks extensions from reading caption data directly.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | Yes (or OpenAI) | Free key from console.groq.com |
| `GROQ_MODEL` | No | Default: `llama-3.3-70b-versatile` |
| `OPENAI_API_KEY` | Yes (or Groq) | Paid key from platform.openai.com |
| `OPENAI_MODEL` | No | Default: `gpt-4o-mini` |
| `PORT` | No | Default: `8000` |

---

## Tests

```bash
cd backend
pytest test_main.py -v
```

16 tests — no API key or internet required (all external calls are mocked).

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Sidebar not appearing | Reload extension at `chrome://extensions/`, refresh YouTube tab |
| "Cannot reach backend" | Make sure `python main.py` is running |
| "No transcript found" | Video must have CC captions enabled |
| Server error 500 | Check terminal for error details |
| API key not working | Verify `.env` is in `backend/` folder and server was restarted |

---

## Contributing

Pull requests are welcome! For major changes, open an issue first.

1. Fork the repo
2. Create your branch: `git checkout -b feature/my-feature`
3. Commit: `git commit -m "Add my feature"`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

---



## Author

**Yash Bhoite**
- GitHub: [@07yashbhoite](https://github.com/07yashbhoite)

---

## Acknowledgements

- [Groq](https://groq.com) — blazing fast free AI inference
- [FastAPI](https://fastapi.tiangolo.com) — Python web framework
- [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) — transcript fetching
- [OpenAI Python SDK](https://github.com/openai/openai-python) — used as Groq-compatible client
