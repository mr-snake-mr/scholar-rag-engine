# Scholar RAG Engine

Ask a question over your own PDFs or a web page and get an answer built from the passages that were retrieved, not from whatever the model half remembers. The retrieved passages are returned with the answer so you can check them.

Built and tested on exam and lecture notes (PDF), plus arbitrary web pages.

## How it works

1. **Ingest** - `ingestion.py` reads a PDF page by page with pypdf, collapses whitespace and strips exam paper noise (course codes like CO1, marks lines).
2. **Chunk** - `chunking.py` splits into sentences, drops short fragments (under 5 words) and exam-paper lines (APRIL/MAY, CO1, Marks, Bloom, Unit, Semester), then packs sentences into chunks of about 120 words. Every chunk keeps its source name.
3. **Embed** - `retrieval_colbert.py` loads `sentence-transformers/all-MiniLM-L6-v2`. Token embeddings are produced with torch, and a FAISS `IndexFlatIP` is built over the mean-pooled chunk vectors.
4. **Retrieve** - at query time the question and each chunk are embedded, scored with MaxSim (for each question token take the best chunk-token match, then sum), and the top k are returned. MaxSim is the ColBERT-style late interaction; the score is computed over token embeddings rather than a single vector.
5. **Rerank** - `reranker.py` scores question/chunk pairs with the cross-encoder `cross-encoder/ms-marco-MiniLM-L-6-v2` and sorts by that score.
6. **Answer** - `llm.py` sends the top two chunks (900 characters each) to Gemini (`gemini-2.5-flash`) with an instruction to answer directly and not describe the context. If the LLM call fails, the app returns the best chunk text instead of an error.
7. **Serve** - `main.py` is a FastAPI app with a small Jinja2 template in `templates/`.

## Files

| File | Role |
|---|---|
| `main.py` | FastAPI app, routes and wiring |
| `ingestion.py` | PDF text extraction and clean-up |
| `chunking.py` | sentence split, noise filter, chunk packing, context compression helper |
| `retrieval_colbert.py` | token embeddings, FAISS index, MaxSim query |
| `reranker.py` | cross-encoder reranking |
| `llm.py` | Gemini answer generation |
| `scraper.py` | fetches a URL and keeps h1, h2, h3, p, li text |
| `templates/` | index page |
| `Dockerfile` | python 3.10 image, pre-downloads both models, uvicorn on port 7860 |

## Endpoints

| Method | Path | Input | Returns |
|---|---|---|---|
| GET | `/` | - | the web page |
| POST | `/upload` | `file` (PDF) | `{"status": "indexed"}` and rebuilds the index |
| POST | `/scrape` | `url` (form field) | `{"status": "webpage indexed"}` and rebuilds the index |
| POST | `/ask` | `question` (form field) | `{"answer": ..., "chunks": [...]}`; the two chunks used for the answer are returned |

## Run locally

```bash
pip install -r requirements.txt
set GOOGLE_API_KEY=your_key_here
uvicorn main:app --host 0.0.0.0 --port 7860
```

Then open `http://localhost:7860`, upload a PDF, and ask a question.

With Docker:

```bash
docker build -t scholar-rag .
docker run -p 7860:7860 -e GOOGLE_API_KEY=your_key_here scholar-rag
```

## Notes and limits

- No API key, no answers: `/ask` needs `GOOGLE_API_KEY` for the Gemini call, otherwise it returns the fallback chunk text.
- The index is rebuilt on every upload or scrape; it is not persisted to disk.
- MaxSim scoring loops over chunks in Python and re-embeds each one per query, so a large corpus is slow. The FAISS index is built but the query path does not use it yet.
- The noise filters in `ingestion.py` and `chunking.py` target exam paper formatting. They will drop lines that contain words like "Unit" or "Marks" from other kinds of documents too.
- One collection is served per process: a new `/upload` replaces the previous index.
- Chunk size is 120 words by default, k is 25 for retrieval and only the top 2 chunks reach the model.
