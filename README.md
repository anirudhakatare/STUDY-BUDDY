# 📚 Study Buddy

A document-based question answering chatbot. Upload your PDF notes, ask questions about them and test yourself. Built with **FastAPI**, **RAG** and **Google Gemini**.

## Features

- Upload PDF notes (click or drag and drop)
- Ask questions and see which pages were searched
- Ask follow-up questions
- Generate a 5-question quiz (Easy, Medium or Hard)
- Light and dark themes

## How it works

```
Upload:   PDF → text → chunks → embeddings → ChromaDB
Question: question → search ChromaDB → matching chunks → Gemini → answer
```

Text is split into 1000-character chunks with a 200-character overlap. The 3 closest chunks are sent to Gemini.

## Tech stack

| Part | Tool |
|---|---|
| Backend | FastAPI, Uvicorn |
| PDF reading | pypdf |
| Vector database | ChromaDB (built-in embedding model) |
| LLM | Gemini (`gemini-3.5-flash-lite`) |
| Frontend | HTML, Tailwind CSS, JavaScript |

## Run locally (Windows PowerShell)

Requires Python 3.14 and a [Gemini API key](https://aistudio.google.com/apikey).

```powershell
py -3.14 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
$env:GEMINI_API_KEY="your-key"
.\venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open http://127.0.0.1:8000. API docs are at `/docs`.

## Deploy on Render

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment variables:** `PYTHON_VERSION=3.14.2`, `GEMINI_API_KEY`, `APP_PASSWORD`

## API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/upload` | Add a PDF |
| GET | `/search` | Find matching chunks |
| GET | `/ask` | Answer a question |
| GET | `/quiz-cards` | Create a quiz |

## Limitations

- Text-based PDFs only; scanned pages are not read
- Summaries use only the 3 closest chunks, not the whole document
- All users share the same notes
- On Render's free plan, uploads are lost when the service sleeps or redeploys

## Author

Anirudha Katare
