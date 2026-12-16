import faiss
import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModel.from_pretrained(MODEL_NAME)

model.eval()


class ColBERTRetriever:

    def __init__(self):

        self.chunks = []
        self.doc_embeddings = []
        self.index = None

    def embed(self, text):

        inputs = tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            padding=True,
            max_length=256
        )

        with torch.no_grad():
            outputs = model(**inputs)

        return outputs.last_hidden_state.squeeze(0).numpy()

    def build_index(self, chunks):

        self.chunks = chunks
        self.doc_embeddings = [self.embed(c["text"]) for c in chunks]

        vectors = np.array(
            [emb.mean(axis=0) for emb in self.doc_embeddings],
            dtype="float32"
        )

        faiss.normalize_L2(vectors)

        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)

    def query(self, question, k=20):

        if not self.chunks:
            return []

        q_emb = self.embed(question)

        scores = []
        for d_emb in self.doc_embeddings:
            sim = np.matmul(q_emb, d_emb.T)
            scores.append(float(sim.max(axis=1).sum()))

        order = np.argsort(scores)[::-1][:k]

        return [self.chunks[i] for i in order]
