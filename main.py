from fastapi import FastAPI, UploadFile, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from ingestion import extract_pdf
from chunking import chunk_text, compress_context
from retrieval_colbert import ColBERTRetriever
from reranker import rerank
from llm import generate_answer
from scraper import scrape_url

app = FastAPI()

templates = Jinja2Templates(directory="templates")

retriever = ColBERTRetriever()


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):

    return templates.TemplateResponse(
        "index.html",
        {"request": request}
    )


@app.post("/upload")
async def upload(file: UploadFile):

    text = extract_pdf(file.file)

    chunks = chunk_text(text, file.filename)

    retriever.build_index(chunks)

    print("Index built with", len(chunks), "chunks")

    return {"status": "indexed"}

@app.post("/scrape")
async def scrape(url: str = Form(...)):

    text = scrape_url(url)

    chunks = chunk_text(text, url)

    retriever.build_index(chunks)

    return {"status": "webpage indexed"}


@app.post("/ask")
async def ask(question: str = Form(...)):

    retrieved = retriever.query(question, k=25)

    if not retrieved:
        return {
            "answer":"Upload a PDF first",
            "chunks":[]
        }

    reranked = rerank(question, retrieved)

    top_chunks = reranked[:2]

    context = "\n\n".join(
    c["text"][:900]
    for c in top_chunks
    )   
    context = context.replace("\n"," ")

    try:

        answer = generate_answer(context, question)

    except Exception as e:

        print("LLM ERROR:", e)

        answer = (
            "⚠️ LLM unavailable. Showing best result:\n\n"
            + top_chunks[0]["text"][:600]
        )

    return {
        "answer":answer,
        "chunks":top_chunks
    }