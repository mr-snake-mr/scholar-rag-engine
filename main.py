from pathlib import Path

from fastapi import FastAPI, Form, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

from chunking import chunk_text
from ingestion import extract_pdf
from llm import extractive_answer, generate_answer
from reranker import rerank
from retrieval_colbert import ColBERTRetriever
from scraper import scrape_url

BASE_DIR = Path(__file__).resolve().parent
INDEX_HTML = BASE_DIR / "templates" / "index.html"

app = FastAPI(title="Scholar RAG Engine")

retriever = ColBERTRetriever()

chat_memory = []


@app.get("/", response_class=HTMLResponse)
async def home():
    return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))


@app.get("/health")
async def health():
    return {"status": "ok", "chunks": len(retriever.chunks)}


@app.post("/upload")
async def upload(file: UploadFile):

    try:
        text = extract_pdf(file.file)
    except Exception as exc:
        return JSONResponse(
            {"status": "Could not read that PDF", "error": str(exc)},
            status_code=400
        )

    if not text.strip():
        return JSONResponse(
            {"status": "That PDF has no readable text. Scanned pages need OCR."},
            status_code=400
        )

    chunks = chunk_text(text, file.filename or "document")

    if not chunks:
        return JSONResponse(
            {"status": "That PDF has no usable text."},
            status_code=400
        )

    retriever.build_index(retriever.chunks + chunks)

    return {"status": "PDF indexed, " + str(len(chunks)) + " chunks"}


@app.post("/scrape")
async def scrape(url: str = Form(...)):

    try:
        text = scrape_url(url)
    except Exception as exc:
        return JSONResponse(
            {"status": "Could not read that page", "error": str(exc)},
            status_code=400
        )

    chunks = chunk_text(text, url)

    if not chunks:
        return JSONResponse(
            {"status": "That page has no usable text."},
            status_code=400
        )

    retriever.build_index(retriever.chunks + chunks)

    return {"status": "Website indexed, " + str(len(chunks)) + " chunks"}


@app.post("/chat")
async def chat(message: str = Form(...)):

    global chat_memory

    retrieved = retriever.query(message, k=25)

    if not retrieved:
        return {"answer": "Please index a document first."}

    reranked = rerank(message, retrieved)
    top_chunks = reranked[:3]

    context = "\n\n".join(c["text"] for c in top_chunks)

    history = ""
    for m in chat_memory[-4:]:
        history += m["role"] + ": " + m["content"] + "\n"

    try:
        answer = generate_answer(context, message, history)
    except Exception:
        answer = extractive_answer(context, message)

    chat_memory.append({"role": "user", "content": message})
    chat_memory.append({"role": "assistant", "content": answer})

    return {
        "answer": answer,
        "chunks": top_chunks
    }
