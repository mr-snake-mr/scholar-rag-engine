import re

EXAM_HEADER = re.compile(
    r"^(unit\s+[ivx\d]+|co\s*\d|april/?may|semester)\b|\b\d+\s*marks\b\.?$",
    re.IGNORECASE
)


def chunk_text(text, source, chunk_size=120):

    sentences = re.split(r"(?<=[.!?])\s+", text)

    chunks = []
    current = []
    length = 0

    for s in sentences:

        s = s.strip()

        if not s:
            continue

        if EXAM_HEADER.search(s):
            continue

        words = s.split()

        if len(words) < 5:
            continue

        if length + len(words) > chunk_size and current:

            chunks.append({
                "source": source,
                "text": " ".join(current)
            })

            current = []
            length = 0

        current.append(s)
        length += len(words)

    if current:
        chunks.append({
            "source": source,
            "text": " ".join(current)
        })

    return chunks
