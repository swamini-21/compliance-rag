import re

MAX_CHARS = 2000                                   # about 400-500 tokens
SENTENCE_END = re.compile(r"(?<=[.;:])\s+")        # split after . ; or : plus a space


def pack(pieces, max_chars, sep):
    """Greedily join pieces into groups no longer than max_chars."""
    groups, current = [], ""
    for piece in pieces:
        if current and len(current) + len(sep) + len(piece) > max_chars:
            groups.append(current)
            current = piece
        else:
            current = f"{current}{sep}{piece}" if current else piece
    if current:
        groups.append(current)
    return groups


def split_text(text, max_chars=MAX_CHARS):
    if len(text) <= max_chars:
        return [text]
    pieces = []
    for paragraph in text.split("\n"):
        if len(paragraph) <= max_chars:
            pieces.append(paragraph)
        else:                                      # one paragraph too long: split by sentence
            pieces.extend(pack(SENTENCE_END.split(paragraph), max_chars, " "))
    return pack(pieces, max_chars, "\n")


def split_chunk(chunk, max_chars=MAX_CHARS):
    parts = split_text(chunk["text"], max_chars)
    return [{**chunk, "text": text, "part": f"{i + 1}/{len(parts)}"}
            for i, text in enumerate(parts)]