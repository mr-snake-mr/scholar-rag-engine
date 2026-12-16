import os
import re
from difflib import SequenceMatcher

import requests

GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1/models/"
    "gemini-2.5-flash:generateContent"
)

STOPWORDS = {
    "what", "which", "who", "whom", "whose", "when", "where", "why", "how",
    "is", "are", "was", "were", "be", "been", "being", "am", "do", "does",
    "did", "the", "a", "an", "and", "or", "but", "if", "of", "in", "on",
    "at", "to", "for", "from", "by", "with", "about", "as", "it", "its",
    "this", "that", "these", "those", "there", "here", "can", "could",
    "should", "would", "will", "shall", "you", "your", "me", "my", "i",
    "he", "she", "they", "them", "his", "her", "their", "not", "no", "yes",
    "tell", "give", "show", "explain", "describe", "any", "some", "please"
}


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 20]


def query_terms(question):
    words = re.findall(r"[A-Za-z0-9']+", question.lower())
    terms = [w for w in words if len(w) > 2 and w not in STOPWORDS]
    return terms or words


def term_hit(term, low_sentence, words):

    if term in low_sentence:
        return True

    for word in words:
        if abs(len(word) - len(term)) > 2:
            continue
        if SequenceMatcher(None, term, word).ratio() >= 0.8:
            return True

    return False


def extractive_answer(context, question):

    terms = query_terms(question)

    sentences = []
    for block in context.split("\n"):
        sentences.extend(split_sentences(block))

    if not sentences:
        return context.strip()[:600]

    scored = []
    for position, sentence in enumerate(sentences):

        low = sentence.lower()
        words = set(re.findall(r"[a-z0-9']+", low))

        score = 0
        for term in terms:
            if term_hit(term, low, words):
                score += 2

        if re.search(r"\d", sentence):
            score += 1

        scored.append((score, -position, sentence))

    scored.sort(reverse=True)

    best = scored[0][0]

    if best < 2:
        return "This is not in the indexed documents."

    picked = []
    for score, _, sentence in scored:
        if score < best:
            break
        if sentence not in picked:
            picked.append(sentence)
        if len(picked) == 2:
            break

    if not picked:
        picked = [scored[0][2]]

    return " ".join(picked)


def generate_answer(context, question, history=""):

    if not GEMINI_API_KEY:
        return extractive_answer(context, question)

    prompt = (
        "Answer the question using only the context below.\n"
        "If the context does not contain the answer, say that it is not in the documents.\n"
        "Do not describe the context. Give the answer directly.\n\n"
        "Previous conversation:\n" + (history.strip() or "(none)") + "\n\n"
        "Context:\n" + context + "\n\n"
        "Question:\n" + question + "\n\n"
        "Answer:\n"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 400
        }
    }

    try:
        response = requests.post(
            GEMINI_URL + "?key=" + GEMINI_API_KEY,
            json=payload,
            timeout=60
        )

        if response.status_code != 200:
            return extractive_answer(context, question)

        data = response.json()

        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return extractive_answer(context, question)
