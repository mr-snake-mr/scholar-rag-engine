from pypdf import PdfReader
import re

def extract_pdf(file):

    reader = PdfReader(file)

    text = ""

    for page in reader.pages:

        page_text = page.extract_text() or ""

        # remove extra whitespace
        page_text = re.sub(r"\s+", " ", page_text)

        # remove exam formatting noise
        page_text = re.sub(r"CO\d+", "", page_text)
        page_text = re.sub(r"K\d+", "", page_text)
        page_text = re.sub(r"\d+ Marks", "", page_text)

        text += page_text + "\n"

    return text