from __future__ import annotations

import html
import re


def unescape(text: str) -> str:
    return html.unescape(text).replace("\u00a0", " ")


def _strip_tags(fragment: str) -> str:
    """Drop tags and unescape entities, keeping the fragment's own whitespace."""
    s = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    s = re.sub(r"</(p|div|pre|li|tr|h[1-6]|blockquote)\s*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return unescape(s)


def _normalize(text: str) -> str:
    s = re.sub(r"[ \t]+\n", "\n", text)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def text_of(fragment: str) -> str:
    """Flatten an HTML fragment to text, keeping block boundaries as newlines."""
    return _normalize(_strip_tags(fragment))


def balanced(text: str, start: int, tag: str = "div") -> str:
    """Return the outer HTML of the element whose opening tag starts at `start`."""
    open_re = re.compile(rf"<{tag}\b", re.I)
    close_re = re.compile(rf"</{tag}\s*>", re.I)
    depth = 0
    i = start
    while True:
        opening = open_re.search(text, i)
        closing = close_re.search(text, i)
        if closing is None:
            raise ValueError(f"unbalanced <{tag}> starting at {start}")
        if opening is not None and opening.start() < closing.start():
            depth += 1
            i = opening.end()
        else:
            depth -= 1
            i = closing.end()
            if depth == 0:
                return text[start:i]


def find_element(text: str, pattern: str, tag: str = "div") -> str | None:
    match = re.search(pattern, text, re.I)
    if not match:
        return None
    return balanced(text, match.start(), tag)


def inner_html(outer: str) -> str:
    first = outer.index(">") + 1
    close = outer.rindex(f"</")
    return outer[first:close]


def stmt_parts(block: str) -> list[dict]:
    """Parse a `<div class="stmt">` block into labelled text/code parts."""
    parts: list[dict] = []
    for match in re.finditer(r'<div class="stmt-part"\s*>', block):
        part = balanced(block, match.start())
        label_match = re.search(r'<div class="stmt-lbl">(.*?)</div>', part, re.S)
        label = text_of(label_match.group(1)) if label_match else ""
        # A single labelled question can interleave prose and several diagrams.
        nodes = re.finditer(r'<div class="stmt-text"\s*>|<pre class="stmt-code"[^>]*>', part)
        for node in nodes:
            if node.group().startswith("<pre"):
                pre = balanced(part, node.start(), "pre")
                code = re.search(r"<code\b[^>]*>(.*?)</code>", pre, re.S)
                if not code:
                    raise ValueError("Malformed statement code block")
                kind, body = "code", unescape(code.group(1)).strip("\n")
            else:
                kind = "text"
                body = math_text(inner_html(balanced(part, node.start())))
            if body.strip():
                parts.append({"label": label, "kind": kind, "text": body})
                label = ""
    return parts


MTX_RE = re.compile(r'<span class="(?:mtx|mxi)"[^>]*>', re.I)


def open_tag(element: str) -> str:
    """The opening tag of `element`, honouring `>` inside quoted attribute values."""
    quote: str | None = None
    for index, char in enumerate(element):
        if quote:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == ">":
            return element[: index + 1]
    return element


def _inner_of(element: str) -> str:
    """Inner HTML of `element`, honouring `>` inside quoted attribute values."""
    return element[len(open_tag(element)) : element.rindex("</")]


def attr_value(tag: str, name: str) -> str | None:
    """Read one double-quoted attribute out of an opening tag."""
    match = re.search(rf'\b{re.escape(name)}="([^"]*)"', tag, re.I)
    return unescape(match.group(1)) if match else None


def math_text(fragment: str) -> str:
    """Flatten prose that mixes text with KaTeX-rendered math.

    Every `<span class="mtx">` / `<span class="mxi">` element is replaced by its
    `data-src` attribute (the LaTeX source), falling back to `aria-label`, so the
    formulas survive instead of collapsing into rendered glyph soup.
    """
    out: list[str] = []
    pos = 0
    while True:
        match = MTX_RE.search(fragment, pos)
        if not match:
            out.append(_strip_tags(fragment[pos:]))
            break
        out.append(_strip_tags(fragment[pos : match.start()]))
        try:
            element = balanced(fragment, match.start(), "span")
        except ValueError:
            out.append(_strip_tags(fragment[match.start() :]))
            break
        tag = open_tag(element)
        src = attr_value(tag, "data-src") or attr_value(tag, "aria-label")
        out.append(src if src is not None else math_text(_inner_of(element)))
        pos = match.start() + len(element)
    return _normalize("".join(out))


def why_hard_text(card: str) -> str:
    """Text of an item page's `<div class="card" id="why">` note, formulas as LaTeX."""
    body = inner_html(card)
    body = re.sub(r'<span class="eyebrow">.*?</span>', "", body, flags=re.S | re.I)
    return math_text(body)

