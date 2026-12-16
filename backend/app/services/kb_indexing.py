"""Loads the user guide (markdown), splits it into heading-based chunks and stores embeddings."""
import hashlib
import logging
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import KbChunk, KbDocument
from app.services import llm

log = logging.getLogger(__name__)

MAX_CHUNK_CHARS = 1800
MIN_CHUNK_CHARS = 250
EMBED_BATCH = 16
_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")


@dataclass
class ParsedDoc:
    slug: str
    language: str
    title: str
    body: str


@dataclass
class Chunk:
    section_title: str
    content: str


class KbFormatError(ValueError):
    pass


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_document(text: str, default_language: str | None = None, default_slug: str | None = None) -> ParsedDoc:
    text = text.replace("\r\n", "\n").lstrip("﻿")
    meta: dict = {}
    match = _FRONT_MATTER.match(text)
    if match:
        try:
            meta = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError as exc:
            raise KbFormatError(f"Invalid front matter: {exc}") from exc
        text = text[match.end():]
    slug = str(meta.get("slug") or default_slug or "").strip()
    language = str(meta.get("language") or default_language or "").strip()
    title = str(meta.get("title") or "").strip()
    if not title:
        first = next((line for line in text.splitlines() if line.startswith("# ")), "")
        title = first[2:].strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,99}", slug):
        raise KbFormatError("Slug must be lowercase letters, numbers and dashes.")
    if language not in ("en", "ar"):
        raise KbFormatError("Language must be 'en' or 'ar'.")
    if not title:
        raise KbFormatError("Document needs a title (front matter 'title' or a '# Heading').")
    return ParsedDoc(slug=slug, language=language, title=title, body=text.strip())


def _split_long(text: str) -> list[str]:
    """Splits text at paragraph boundaries so each piece stays under MAX_CHUNK_CHARS."""
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]
    pieces, current = [], ""
    for paragraph in re.split(r"\n\s*\n", text):
        if current and len(current) + len(paragraph) + 2 > MAX_CHUNK_CHARS:
            pieces.append(current.strip())
            current = ""
        while len(paragraph) > MAX_CHUNK_CHARS:
            pieces.append(paragraph[:MAX_CHUNK_CHARS])
            paragraph = paragraph[MAX_CHUNK_CHARS:]
        current = f"{current}\n\n{paragraph}" if current else paragraph
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_document(doc: ParsedDoc) -> list[Chunk]:
    """One chunk per '##'/'###' section (small sections merged, long ones split)."""
    sections: list[tuple[list[str], list[str]]] = []  # (heading path, lines)
    path: list[str] = []
    lines: list[str] = []
    for line in doc.body.splitlines():
        match = _HEADING.match(line)
        if match:
            level, heading = len(match.group(1)), match.group(2).strip()
            if lines and any(l.strip() for l in lines):
                sections.append((list(path), lines))
            lines = []
            if level == 1:
                path = []
            else:
                path = path[: level - 2] + [heading]
            continue
        lines.append(line)
    if lines and any(l.strip() for l in lines):
        sections.append((list(path), lines))

    # Merge sections that are too small into the previous one with the same top-level heading.
    merged: list[tuple[list[str], str]] = []
    for heading_path, body_lines in sections:
        body = "\n".join(body_lines).strip()
        if (merged and len(body) < MIN_CHUNK_CHARS and merged[-1][0][:1] == heading_path[:1]
                and len(merged[-1][1]) + len(body) < MAX_CHUNK_CHARS):
            prev_path, prev_body = merged[-1]
            sub = f"\n\n{heading_path[-1]}:\n" if heading_path and heading_path != prev_path else "\n\n"
            merged[-1] = (prev_path, prev_body + sub + body)
        else:
            merged.append((heading_path, body))

    chunks = []
    for heading_path, body in merged:
        section = " > ".join([doc.title, *heading_path])
        for piece in _split_long(body):
            # The heading path is part of the embedded text: it helps retrieval a lot.
            chunks.append(Chunk(section_title=section, content=f"{section}\n\n{piece}"))
    return chunks


def read_kb_files(kb_dir: str | None = None) -> list[tuple[Path, ParsedDoc]]:
    root = Path(kb_dir or settings.kb_dir)
    docs = []
    for language in ("en", "ar"):
        folder = root / language
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.md")):
            docs.append((path, parse_document(path.read_text(encoding="utf-8"), language, path.stem)))
    return docs


async def sync_files(db: AsyncSession, kb_dir: str | None = None) -> dict:
    """Upserts guide files into kb_documents. Documents edited by an admin are left alone."""
    files = read_kb_files(kb_dir)
    existing = {(d.slug, d.language): d for d in (await db.scalars(select(KbDocument))).all()}
    seen = set()
    created = updated = removed = 0
    for _, doc in files:
        key = (doc.slug, doc.language)
        seen.add(key)
        digest = content_hash(doc.title + "\n" + doc.body)
        current = existing.get(key)
        if current is None:
            db.add(KbDocument(slug=doc.slug, language=doc.language, title=doc.title, content=doc.body,
                              content_hash=digest, source="file"))
            created += 1
        elif current.source == "file" and current.content_hash != digest:
            current.title, current.content, current.content_hash = doc.title, doc.body, digest
            updated += 1
    for key, document in existing.items():
        if document.source == "file" and key not in seen:
            await db.delete(document)
            removed += 1
    await db.commit()
    return {"created": created, "updated": updated, "removed": removed}


async def index_document(db: AsyncSession, document: KbDocument) -> int:
    parsed = ParsedDoc(slug=document.slug, language=document.language, title=document.title, body=document.content)
    chunks = chunk_document(parsed)
    vectors: list[list[float]] = []
    for start in range(0, len(chunks), EMBED_BATCH):
        vectors.extend(await llm.embed([c.content for c in chunks[start:start + EMBED_BATCH]]))
    await db.execute(delete(KbChunk).where(KbChunk.document_id == document.id))
    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(KbChunk(document_id=document.id, language=document.language, chunk_index=index,
                       section_title=chunk.section_title[:300], content=chunk.content, embedding=vector))
    document.indexed_hash = document.content_hash
    await db.commit()
    return len(chunks)


async def index_pending(db: AsyncSession, force: bool = False) -> dict:
    documents = (await db.scalars(select(KbDocument))).all()
    indexed = chunks = 0
    for document in documents:
        if force or document.indexed_hash != document.content_hash:
            chunks += await index_document(db, document)
            indexed += 1
    return {"documents_indexed": indexed, "chunks": chunks}
