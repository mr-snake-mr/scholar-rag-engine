from pypdf import PdfReader


def extract_pdf(file):

    reader = PdfReader(file)

    pages = []

    for page in reader.pages:

        page_text = page.extract_text() or ""

        page_text = " ".join(page_text.split())

        if page_text:
            pages.append(page_text)

    return "\n".join(pages)
