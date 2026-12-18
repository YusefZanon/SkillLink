"""Step 6/7: the user guide is complete, consistent with the backend rules, and chunks well."""
import os
import re
from pathlib import Path

import pytest

from app.api.routes.assistant import limiter
from app.core.config import TOKEN_PACKAGES, settings
from app.schemas.job import CATEGORIES
from app.services import kb_indexing
from app.services.rag import detect_language, is_greeting

KB_DIR = os.environ.get("KB_SOURCE_DIR", "/app/kb")
pytestmark = pytest.mark.skipif(not Path(KB_DIR, "en").is_dir(), reason="guide not mounted")


def _docs(language: str) -> dict[str, kb_indexing.ParsedDoc]:
    return {d.slug: d for _, d in kb_indexing.read_kb_files(KB_DIR) if d.language == language}


def _text(slug: str, language: str) -> str:
    return _docs(language)[slug].body


def test_every_english_page_has_an_arabic_page():
    en, ar = _docs("en"), _docs("ar")
    assert len(en) == 12
    assert set(en) == set(ar)
    for path in Path(KB_DIR).glob("*/*.md"):
        doc = kb_indexing.parse_document(path.read_text(encoding="utf-8"))
        assert doc.slug == path.stem, f"{path}: slug must match the file name"
        assert doc.language == path.parent.name, f"{path}: language must match the folder"
        assert doc.title


def test_arabic_pages_are_arabic():
    for slug, doc in _docs("ar").items():
        assert detect_language(doc.body) == "ar", slug


@pytest.mark.parametrize("language", ["en", "ar"])
def test_numbers_match_backend_rules(language):
    tokens = _text("applying-and-tokens", language)
    for number in (settings.application_token_cost, settings.assistant_token_cost, settings.welcome_bonus):
        assert re.search(rf"(?<!\d){number}(?!\d)", tokens), f"{number} missing from applying-and-tokens/{language}"
    for package in TOKEN_PACKAGES:
        assert package["name"] in tokens
        assert re.search(rf"(?<!\d){package['tokens']}(?!\d)", tokens)
        assert re.search(rf"(?<!\d){package['price_usd']}(?!\d)", tokens)

    assert str(settings.welcome_bonus) in _text("getting-started", language)
    assert str(settings.refresh_token_days) in _text("getting-started", language)
    assert str(settings.max_message_length) in _text("messaging", language)
    assert str(settings.assistant_rate_limit_per_minute) in _text("faq-troubleshooting", language)
    assert str(limiter.limit) in _text("faq-troubleshooting", language)
    assert "8" in _text("getting-started", language)  # password length

    posting = _text("posting-jobs", language)
    for category in CATEGORIES:
        assert category in posting, f"category {category} missing from posting-jobs/{language}"
    for category in CATEGORIES:
        assert category in _text("finding-jobs", language)


@pytest.mark.parametrize("language", ["en", "ar"])
def test_status_names_documented(language):
    apps = _text("saved-jobs-and-applications", language)
    for label in ("Under Review", "Shortlisted", "Accepted", "Rejected", "Withdrawn", "Cancelled"):
        assert label in apps
    posting = _text("posting-jobs", language)
    for label in ("Waiting for Approval", "Not Approved"):
        assert label in posting
    jobs = _text("finding-jobs", language)
    for label in ("Open", "In Progress", "Completed", "Closed"):
        assert label in jobs


def test_chunking_respects_headings_and_size():
    for language in ("en", "ar"):
        for slug, doc in _docs(language).items():
            chunks = kb_indexing.chunk_document(doc)
            assert chunks, slug
            for chunk in chunks:
                assert chunk.section_title.startswith(doc.title)
                body = chunk.content.split("\n\n", 1)[1]
                assert len(body) <= kb_indexing.MAX_CHUNK_CHARS, (slug, chunk.section_title)
                assert not body.lstrip().startswith("#"), "headings must not leak into chunk bodies"


def test_chunker_splits_and_merges():
    doc = kb_indexing.ParsedDoc(slug="t", language="en", title="T", body=(
        "## Big\n\n" + "\n\n".join(["word " * 120] * 6) + "\n\n## Small A\n\nshort\n\n### Tiny\n\ntiny text"
    ))
    chunks = kb_indexing.chunk_document(doc)
    big = [c for c in chunks if c.section_title == "T > Big"]
    assert len(big) >= 2
    small = [c for c in chunks if c.section_title.startswith("T > Small A")]
    assert len(small) == 1 and "tiny text" in small[0].content


def test_parse_document_validation():
    with pytest.raises(kb_indexing.KbFormatError):
        kb_indexing.parse_document("---\nslug: Bad Slug\nlanguage: en\ntitle: X\n---\nbody")
    with pytest.raises(kb_indexing.KbFormatError):
        kb_indexing.parse_document("---\nslug: ok\nlanguage: fr\ntitle: X\n---\nbody")
    doc = kb_indexing.parse_document("# Heading title\n\nbody", "en", "my-doc")
    assert (doc.slug, doc.title) == ("my-doc", "Heading title")


@pytest.mark.parametrize("text,expected", [
    ("How do tokens work?", "en"),
    ("How can I withdraw my application?", "en"),
    ("What is the Token Store?", "en"),
    ("Can a client hire two freelancers?", "en"),
    ("Why was my account suspended", "en"),
    ("how to post a project", "en"),
    ("I forgot my password", "en"),
    ("Is SkillLink free?", "en"),
    ("what does shortlisted mean", "en"),
    ("dark mode", "en"),
    ("كيف تعمل التوكنز؟", "ar"),
    ("كيف أسحب طلبي؟", "ar"),
    ("ما هو متجر التوكنز", "ar"),
    ("هل يمكن للعميل توظيف مستقلين اثنين؟", "ar"),
    ("لماذا تم إيقاف حسابي", "ar"),
    ("كيف أنشر مشروع", "ar"),
    ("نسيت كلمة المرور", "ar"),
    ("هل المنصة مجانية؟", "ar"),
    ("ماذا تعني حالة Shortlisted", "ar"),
    ("الوضع الداكن", "ar"),
    ("كيف أستخدم Token Store في SkillLink؟", "ar"),
    ("ما معنى Under Review", "ar"),
    ("What does تقديم mean on SkillLink?", "en"),
    ("Token Store كيف", "en"),
    ("مرحبا SkillLink", "ar"),
])
def test_language_detection(text, expected):
    assert detect_language(text) == expected


def test_greetings():
    assert is_greeting("Hello!") and is_greeting("مرحباً") and is_greeting("السلام عليكم")
    assert not is_greeting("Hello, how do tokens work?")
