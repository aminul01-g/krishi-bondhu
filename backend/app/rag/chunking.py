"""Configurable text chunking.

Strategies:
* ``fixed`` — hard character windows with overlap.
* ``recursive`` — paragraph -> sentence -> character fallback (default).
* ``paragraph`` — whole paragraphs merged up to chunk_size (long ones split).
* ``sentence`` — sentences merged up to chunk_size (long ones split).
All strategies keep ``overlap`` characters of trailing context where sensible.
"""

from __future__ import annotations

import re

# Evidence (rag_baseline_r2): 1000-char chunks span multiple topics and
# halved retrieval hit-rate vs 400 on multi-section documents; 600 balances
# context completeness against topic bleed.
DEFAULT_CHUNK_SIZE = 600
DEFAULT_OVERLAP = 150
STRATEGIES = ("fixed", "recursive", "paragraph", "sentence")

_SENTENCE_RE = re.compile(r"(?<=[.!?।])\s+|\n{2,}")


def normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _sentences(text: str) -> list[str]:
    parts = [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]
    return parts or [text.strip()]


def _hard_split(piece: str, chunk_size: int, overlap: int) -> list[str]:
    if len(piece) <= chunk_size:
        return [piece]
    out: list[str] = []
    step = max(1, chunk_size - max(0, overlap))
    start = 0
    while start < len(piece):
        out.append(piece[start:start + chunk_size])
        if start + chunk_size >= len(piece):
            break
        start += step
    return out


def _merge_units(units: list[str], chunk_size: int, overlap: int, separator: str = "\n\n") -> list[str]:
    chunks: list[str] = []
    current = ""
    for unit in units:
        if len(unit) > chunk_size:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_hard_split(unit, chunk_size, overlap))
            continue
        candidate = f"{current}{separator}{unit}" if current else unit
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            chunks.append(current)
            tail = current[-overlap:] if overlap and current else ""
            current = f"{tail}{separator}{unit}" if tail else unit
            if len(current) > chunk_size:
                chunks.extend(_hard_split(current, chunk_size, overlap))
                current = ""
    if current:
        chunks.append(current)
    return [c.strip() for c in chunks if c.strip()]


def chunk_text(text: str, strategy: str = "recursive", chunk_size: int = DEFAULT_CHUNK_SIZE,
               overlap: int = DEFAULT_OVERLAP) -> list[str]:
    chunk_size = max(50, int(chunk_size or DEFAULT_CHUNK_SIZE))
    overlap = max(0, min(int(overlap or 0), chunk_size // 2))
    text = normalize_whitespace(text or "")
    if not text:
        return []
    strategy = (strategy or "recursive").lower()
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown chunking strategy '{strategy}'. Supported: {', '.join(STRATEGIES)}")
    if strategy == "fixed":
        return _hard_split(text, chunk_size, overlap)
    if strategy == "paragraph":
        return _merge_units(_paragraphs(text), chunk_size, overlap, "\n\n") or _hard_split(text, chunk_size, overlap)
    if strategy == "sentence":
        sents: list[str] = []
        for para in _paragraphs(text):
            sents.extend(_sentences(para))
        return _merge_units(sents, chunk_size, overlap, " ") or _hard_split(text, chunk_size, overlap)
    # recursive: paragraphs, breaking long ones into sentences, then hard split
    units: list[str] = []
    for para in _paragraphs(text):
        if len(para) <= chunk_size:
            units.append(para)
        else:
            units.extend(_merge_units(_sentences(para), chunk_size, overlap, " "))
    return _merge_units(units, chunk_size, overlap, "\n\n") or _hard_split(text, chunk_size, overlap)
