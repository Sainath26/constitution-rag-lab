"""
This script contains context aware parsing required
The quality of this parsing method should be checked
"""

import re
from pathlib import Path

from pypdf import PdfReader

from vector_store import store_chunks


BASE_DIR = Path(__file__).resolve().parent
PDF_PATH = BASE_DIR / "documents" / "constitution_of_india.pdf"
CHUNK_SIZE = 150
CHUNK_OVERLAP = 30

FIRST_SCHEDULE_RE = re.compile(r"^\d*\[?FIRST SCHEDULE\b")
ARTICLE_RE = re.compile(
    r"^\[?(?P<digits>\d+)(?P<suffix>-?[A-Z]+)?\.\s*(?P<title>.*)"
)
FOOTNOTE_RE = re.compile(
    r"^\d+\.\s*(?:Subs\.|Ins\.|Added\b|Omitted\b|See\b|"
    r"Arts?\.?\s|Cls?\.?\s|The words?\b|The brackets\b|Original Part\b)",
    re.IGNORECASE,
)

PART_STARTS = {
    "1": ("PART I", "THE UNION AND ITS TERRITORY"),
    "5": ("PART II", "CITIZENSHIP"),
    "12": ("PART III", "FUNDAMENTAL RIGHTS"),
    "36": ("PART IV", "DIRECTIVE PRINCIPLES OF STATE POLICY"),
    "51A": ("PART IVA", "FUNDAMENTAL DUTIES"),
    "52": ("PART V", "THE UNION"),
    "152": ("PART VI", "THE STATES"),
    "239": ("PART VIII", "THE UNION TERRITORIES"),
    "243": ("PART IX", "THE PANCHAYATS"),
    "243P": ("PART IXA", "THE MUNICIPALITIES"),
    "243ZH": ("PART IXB", "THE CO-OPERATIVE SOCIETIES"),
    "244": ("PART X", "THE SCHEDULED AND TRIBAL AREAS"),
    "245": ("PART XI", "RELATIONS BETWEEN THE UNION AND THE STATES"),
    "264": ("PART XII", "FINANCE, PROPERTY, CONTRACTS AND SUITS"),
    "301": (
        "PART XIII",
        "TRADE, COMMERCE AND INTERCOURSE WITHIN THE TERRITORY OF INDIA",
    ),
    "308": ("PART XIV", "SERVICES UNDER THE UNION AND THE STATES"),
    "323A": ("PART XIVA", "TRIBUNALS"),
    "324": ("PART XV", "ELECTIONS"),
    "330": ("PART XVI", "SPECIAL PROVISIONS RELATING TO CERTAIN CLASSES"),
    "343": ("PART XVII", "OFFICIAL LANGUAGE"),
    "352": ("PART XVIII", "EMERGENCY PROVISIONS"),
    "361": ("PART XIX", "MISCELLANEOUS"),
    "368": ("PART XX", "AMENDMENT OF THE CONSTITUTION"),
    "369": (
        "PART XXI",
        "TEMPORARY, TRANSITIONAL AND SPECIAL PROVISIONS",
    ),
    "393": (
        "PART XXII",
        "SHORT TITLE, COMMENCEMENT, AUTHORITATIVE TEXT IN HINDI AND REPEALS",
    ),
}


# Extract text from every PDF page while preserving physical page numbers.
def extract_pages(pdf_path):
    reader = PdfReader(pdf_path)
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        pages.append({
            "page_number": page_number,
            "text": (page.extract_text() or "").strip(),
        })

    return pages


# Keep the Preamble and Articles, stopping before the First Schedule.
def select_core_pages(pages):
    core_pages = []
    constitution_started = False
    first_schedule_found = False

    for page in pages:
        text = page["text"]

        if not constitution_started:
            if "WE, THE PEOPLE OF INDIA" not in text:
                continue
            constitution_started = True

        lines = text.splitlines()
        if any(FIRST_SCHEDULE_RE.match(line.strip()) for line in lines):
            first_schedule_found = True
            break

        core_pages.append(page)

    if not constitution_started:
        raise ValueError("Could not find the Preamble")
    if not first_schedule_found:
        raise ValueError("Could not find the First Schedule")

    return core_pages


# cleans the page lines and removes footnotes and empty lines
def clean_page_lines(text):
    lines = []

    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        if FOOTNOTE_RE.match(line):
            break

        lines.append(line)

    return lines


# Recognize an Article heading and repair PDF-specific number prefixes.
def detect_article_heading(line, previous_key):
    # Remove amendment markers such as 3[, 3*[, and the PDF's star glyph.
    detection_line = re.sub(r"^[\d*\uf02a]+\[", "", line)
    match = ARTICLE_RE.match(detection_line)
    if not match:
        return None

    digits = match.group("digits")
    suffix = match.group("suffix") or ""
    normalized_suffix = suffix.replace("-", "")

    # A footnote digit is sometimes fused to an Article: 731D means 31D.
    for cut_position in range(len(digits)):
        candidate_digits = digits[cut_position:]
        candidate_key = (int(candidate_digits), normalized_suffix)

        follows_previous = candidate_key > previous_key
        reasonable_jump = candidate_key[0] <= previous_key[0] + 5
        if follows_previous and reasonable_jump:
            return {
                "number": candidate_digits + suffix,
                "title": match.group("title").strip(),
                "key": candidate_key,
            }

    return None


# Convert an Article's collected lines into one cleaned text field.
def finish_article(article):
    article["text"] = " ".join(article.pop("lines"))
    return article


# Group page lines into complete Articles and attach Part and page metadata.
def build_articles(core_pages):
    articles = []
    current_article = None
    current_part = None
    current_part_title = None
    previous_key = (0, "")
    articles_started = False

    for page in core_pages:
        page_number = page["page_number"]

        for line in clean_page_lines(page["text"]):
            if line == "PART I":
                articles_started = True
                continue
            if not articles_started:
                continue

            heading = detect_article_heading(line, previous_key)
            if heading:
                if current_article:
                    articles.append(finish_article(current_article))

                article_number = heading["number"]
                if article_number in PART_STARTS:
                    current_part, current_part_title = PART_STARTS[article_number]
                if current_part is None:
                    raise ValueError(f"No Part found for Article {article_number}")

                current_article = {
                    "article_number": article_number,
                    "part": current_part,
                    "part_title": current_part_title,
                    "page_start": page_number,
                    "page_end": page_number,
                    "lines": [f"{article_number}. {heading['title']}"],
                }
                previous_key = heading["key"]
                continue

            if current_article:
                current_article["lines"].append(line)
                current_article["page_end"] = page_number

    if current_article:
        articles.append(finish_article(current_article))

    return articles


# Split long text into overlapping word groups.
def split_words(text, chunk_size, overlap):
    if chunk_size <= overlap:
        raise ValueError("Chunk size must be greater than overlap")

    words = text.split()
    if len(words) <= chunk_size:
        return [text]

    chunks = []
    start = 0

    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))

        if end == len(words):
            break

        start = end - overlap

    return chunks


# Create Article-aware chunks with retrieval and citation metadata.
def make_chunks(articles):
    chunks = []

    for article in articles:
        pieces = split_words(
            article["text"],
            CHUNK_SIZE,
            CHUNK_OVERLAP,
        )

        for index, piece in enumerate(pieces):
            context = (
                f"{article['part']} - {article['part_title']}\n"
                f"Article {article['article_number']}\n"
                f"PDF pages {article['page_start']}-{article['page_end']}"
            )

            chunks.append({
                "text": f"{context}\n\n{piece}",
                "metadata": {
                    "source": PDF_PATH.name,
                    "section_type": "article",
                    "article_number": article["article_number"],
                    "part": article["part"],
                    "part_title": article["part_title"],
                    "page_start": article["page_start"],
                    "page_end": article["page_end"],
                    "chunk_index": index,
                    "chunk_count": len(pieces),
                },
            })

    return chunks


# Verify chunk sizes, ordering, counts, and overlap within each Article.
def validate_chunks(chunks):
    chunks_by_article = {}

    for chunk in chunks:
        metadata = chunk["metadata"]
        content = chunk["text"].split("\n\n", 1)[1]
        assert content.strip()
        assert len(content.split()) <= CHUNK_SIZE
        assert metadata["section_type"] == "article"

        chunks_by_article.setdefault(
            metadata["article_number"], []
        ).append(chunk)

    assert len(chunks_by_article) == 504

    for article_chunks in chunks_by_article.values():
        article_chunks.sort(
            key=lambda chunk: chunk["metadata"]["chunk_index"]
        )
        assert all(
            chunk["metadata"]["chunk_count"] == len(article_chunks)
            for chunk in article_chunks
        )

        for previous, current in zip(article_chunks, article_chunks[1:]):
            previous_words = previous["text"].split("\n\n", 1)[1].split()
            current_words = current["text"].split("\n\n", 1)[1].split()
            assert previous_words[-CHUNK_OVERLAP:] == current_words[:CHUNK_OVERLAP]


# Verify the expected Article count, ordering, uniqueness, and Part mappings.
def validate_articles(articles):
    numbers = [article["article_number"] for article in articles]

    assert len(numbers) == 504
    assert len(numbers) == len(set(numbers))
    assert numbers[0] == "1"
    assert numbers[-1] == "395"
    assert all(article["text"].strip() for article in articles)

    expected_parts = {
        "21": "PART III",
        "51A": "PART IVA",
        "239A": "PART VIII",
        "243P": "PART IXA",
        "370": "PART XXI",
        "395": "PART XXII",
    }
    by_number = {article["article_number"]: article for article in articles}

    for number, expected_part in expected_parts.items():
        assert by_number[number]["part"] == expected_part


# Run the local PDF parsing and validation workflow.
def main():
    pages = extract_pages(PDF_PATH)
    core_pages = select_core_pages(pages)
    articles = build_articles(core_pages)
    validate_articles(articles)

    print(
        f"Chunking with a maximum of {CHUNK_SIZE} words "
        f"and {CHUNK_OVERLAP} words of overlap."
    )
    chunks = make_chunks(articles)
    validate_chunks(chunks)
    stored_count = store_chunks(chunks, PDF_PATH.name)

    print(f"Stored {stored_count} chunks in local Chroma.")

    # print(f"Parsed {len(articles)} Articles from PDF pages "
    #       f"{core_pages[0]['page_number']}-{core_pages[-1]['page_number']}.")
    # print(f"Created {len(chunks)} chunks from {len(articles)} Articles.")

    # by_number = {article["article_number"]: article for article in articles}
    # for number in ["21", "51A", "239A", "370", "395"]:
    #     article = by_number[number]
    #     article_chunks = [
    #         chunk
    #         for chunk in chunks
    #         if chunk["metadata"]["article_number"] == number
    #     ]
    #     content_sizes = [
    #         len(chunk["text"].split("\n\n", 1)[1].split())
    #         for chunk in article_chunks
    #     ]
    #     print(
    #         f"Article {number}: {article['part']} - {article['part_title']} "
    #         f"(pages {article['page_start']}-{article['page_end']}, "
    #         f"{len(article_chunks)} chunk(s), words {content_sizes})"
    #     )


if __name__ == "__main__":
    main()
