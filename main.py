import json
import os
from io import BytesIO

import chromadb
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from google import genai
from pypdf import PdfReader

app = FastAPI(title="Study Buddy")
MODEL = "gemini-3.5-flash-lite"

db = chromadb.PersistentClient(path="chroma_db")  # saved in this folder
collection = db.get_or_create_collection("study_buddy")


def split_text(text, size=1000, overlap=200):
    """Cut text into overlapping pieces so ideas aren't lost at the edges."""
    pieces = []
    start = 0
    while start < len(text):
        pieces.append(text[start:start + size])
        if start + size >= len(text):
            break
        start += size - overlap
    return pieces


@app.post("/upload")
async def upload(file: UploadFile):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file.")

    data = await file.read()
    try:
        reader = PdfReader(BytesIO(data))
        new_chunks = []
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            for piece in split_text(text):
                new_chunks.append(
                    {"file": file.filename, "page": number, "text": piece}
                )
    except Exception:
        raise HTTPException(400, "Could not read this PDF.")

    if not new_chunks:
        raise HTTPException(400, "No text found. Is this a scanned PDF?")

    collection.delete(where={"file": file.filename})  # replace an older upload
    collection.add(
        ids=[f"{file.filename}-{i}" for i in range(len(new_chunks))],
        documents=[c["text"] for c in new_chunks],
        metadatas=[{"file": c["file"], "page": c["page"]} for c in new_chunks],
    )
    return {
        "file": file.filename,
        "pages": len(reader.pages),
        "chunks": len(new_chunks),
        "preview": new_chunks[0]["text"][:300],
    }


@app.get("/search")
def search(question: str):
    if collection.count() == 0:
        raise HTTPException(400, "Upload a PDF first.")

    found = collection.query(query_texts=[question], n_results=3)
    return [
        {"file": meta["file"], "page": meta["page"], "text": text}
        for text, meta in zip(found["documents"][0], found["metadatas"][0])
    ]


@app.get("/ask")
def ask(question: str, last_question: str = "", last_answer: str = ""):
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(500, "GEMINI_API_KEY is not set in this terminal.")

    # include the last question so follow-ups find the right pages
    found = search(f"{last_question} {question}".strip())
    context = "\n\n".join(f"[Page {c['page']}]\n{c['text']}" for c in found)
    prompt = (
        "Answer using only the context below. Mention the page number. "
        "If the answer is not there, say you don't know.\n\n"
        f"Context:\n{context}\n\n"
        f"Previous question: {last_question}\nPrevious answer: {last_answer}\n\n"
        f"Question: {question}"
    )
    try:
        client = genai.Client()  # keep a reference until the reply arrives
        reply = client.interactions.create(
            model=MODEL,
            input=prompt,
            generation_config={"thinking_level": "low"},  # faster replies
        )
    except Exception as error:
        raise HTTPException(502, f"Gemini request failed: {error}")

    return {
        "answer": reply.output_text,
        "sources": sorted({(c["file"], c["page"]) for c in found}),
    }


@app.get("/quiz")
def quiz(topic: str):
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(500, "GEMINI_API_KEY is not set in this terminal.")

    found = search(topic)
    context = "\n\n".join(f"[Page {c['page']}]\n{c['text']}" for c in found)
    prompt = (
        "Using only the context below, write 5 multiple-choice questions about "
        "the topic, each with options A to D on separate lines. After all the "
        "questions, write a line containing only ===, then the correct answers "
        "with page numbers. If the context does not cover the topic, say so.\n\n"
        f"Context:\n{context}\n\nTopic: {topic}"
    )
    try:
        client = genai.Client()
        reply = client.interactions.create(model=MODEL, input=prompt)
    except Exception as error:
        raise HTTPException(502, f"Gemini request failed: {error}")

    questions, _, answers = reply.output_text.partition("===")
    return {"questions": questions.strip(), "answers": answers.strip()}


@app.get("/")
def home():
    return FileResponse(os.path.join(os.path.dirname(__file__), "index.html"))


@app.get("/quiz-cards")
def quiz_cards(topic: str, level: str = "Medium"):
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(500, "GEMINI_API_KEY is not set in this terminal.")

    context = "\n\n".join(f"[Page {c['page']}]\n{c['text']}" for c in search(topic))
    prompt = (
        f"Using only the context, write 5 {level} multiple-choice questions on "
        f"'{topic}'. Reply with only a JSON list. Each item has q (text), "
        "options (4 strings), answer (index 0-3 of the correct one), why (one "
        "sentence) and page (number). Use [] if the topic is not covered.\n\n"
        f"Context:\n{context}"
    )
    try:
        client = genai.Client()
        text = client.interactions.create(model=MODEL, input=prompt).output_text
        questions = json.loads(text[text.index("["):text.rindex("]") + 1])
    except Exception as error:
        raise HTTPException(502, f"Couldn't make the quiz: {error}")
    if not questions:
        raise HTTPException(404, "Your notes don't seem to cover that topic.")
    return {"questions": questions}
