"""Structured natural-language proof blueprint and bounded local-search helpers.

Protocol (stable): a formal_proof solver response starts with PROOF: on its
own line and contains exactly one fenced json code block with:
  {"protocol": "mathbench-proof-blueprint-v1", "final": "<id>",
   "lemmas": [{"id", "statement", "proof", "deps", "search_terms"}, ...]}
All validation, cycle checks, and bounded local search live here so they can be
tested offline without any model or Lean installation.
"""
from __future__ import annotations

import heapq
import json
import re
import time

BLUEPRINT_PROTOCOL = "mathbench-proof-blueprint-v1"
SEARCH_INDEX_PROTOCOL = "mathbench-proof-search-index-v1"

MAX_LEMMAS = 64
MAX_ID_CHARS = 128
MAX_SEARCH_TERMS = 8
MAX_TERM_CHARS = 200
MAX_QUERIES = 12
MAX_QUERIES_PER_LEMMA = 2
MAX_LINES_PER_QUERY = 4
MAX_CANDIDATES = 24
MAX_CANDIDATE_CHARS = 240
MAX_INDEX_PROMPT_CHARS = 4000
MAX_RAW_SEARCH_CHARS = 4000
MAX_SUPPLEMENTAL_QUERIES = 4
MAX_SUPPLEMENTAL_CANDIDATES = 8

FENCE_START = "```"
FENCE_RE = re.compile(r"```[ \t]*([A-Za-z0-9_-]*)[ \t]*\r?\n(.*?)```", re.S)

BLUEPRINT_INSTRUCTIONS = f"""Structured proof blueprint (protocol {BLUEPRINT_PROTOCOL}):
Your final response MUST start with PROOF: on its own line, contain the complete
natural-language proof, and include exactly one fenced json code block with this
schema:
{{
  "protocol": "{BLUEPRINT_PROTOCOL}",
  "final": "<final lemma id>",
  "lemmas": [
    {{"id": "<unique id>", "statement": "<precise lemma statement>",
      "proof": "<complete proof of this lemma>", "deps": ["<lemma id>", ...],
      "search_terms": ["<Mathlib search term>", ...]}}
  ]
}}
Rules: lemmas is a nonempty list (at most {MAX_LEMMAS}); every id is unique and
nonempty; statement and proof are nonempty; deps lists existing ids only (no
self-dependency, no duplicate ids, acyclic); search_terms is a nonempty list
(at most {MAX_SEARCH_TERMS}) of suggested local Mathlib search terms; final
names an existing lemma and its dependency closure must cover every lemma.
The whole proof must be complete; do not use INCOMPLETE PROOF:. The blueprint
is a natural-language review artifact, not Lean certification."""


class BlueprintError(ValueError):
    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def validate_blueprint(obj):
    """Validate and normalize a blueprint object; raise BlueprintError(errors)."""
    errors = []
    if not isinstance(obj, dict):
        raise BlueprintError(["blueprint must be a JSON object"])
    required = {"protocol", "final", "lemmas"}
    for key in sorted(required - set(obj)):
        errors.append(f"missing blueprint field {key!r}")
    for key in sorted(set(obj) - required):
        errors.append(f"unexpected blueprint field {key!r}")
    if obj.get("protocol") != BLUEPRINT_PROTOCOL:
        errors.append(f"protocol must be {BLUEPRINT_PROTOCOL!r}")
    lemmas_raw = obj.get("lemmas")
    if not isinstance(lemmas_raw, list) or not lemmas_raw:
        errors.append("lemmas must be a nonempty list")
        lemmas_raw = []
    if len(lemmas_raw) > MAX_LEMMAS:
        errors.append(f"lemmas may contain at most {MAX_LEMMAS} entries")

    normalized = []
    ids = []
    seen_ids = set()
    lemma_fields = {"id", "statement", "proof", "deps", "search_terms"}
    for index, lemma in enumerate(lemmas_raw):
        where = f"lemmas[{index}]"
        if not isinstance(lemma, dict):
            errors.append(f"{where} must be an object")
            continue
        for key in sorted(lemma_fields - set(lemma)):
            errors.append(f"{where}: missing field {key!r}")
        for key in sorted(set(lemma) - lemma_fields):
            errors.append(f"{where}: unexpected field {key!r}")

        lid = lemma.get("id")
        if not isinstance(lid, str) or not lid.strip():
            errors.append(f"{where}.id must be a nonempty string")
            lid = None
        else:
            if lid != lid.strip():
                errors.append(f"{where}.id must not have surrounding whitespace")
            lid = lid.strip()
            if len(lid) > MAX_ID_CHARS:
                errors.append(f"{where}.id is too long (max {MAX_ID_CHARS} characters)")
            if lid in seen_ids:
                errors.append(f"duplicate lemma id {lid!r}")
            else:
                seen_ids.add(lid)
                ids.append(lid)

        statement = lemma.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            errors.append(f"{where}.statement must be a nonempty string")
        proof = lemma.get("proof")
        if not isinstance(proof, str) or not proof.strip():
            errors.append(f"{where}.proof must be a nonempty string")

        deps_raw = lemma.get("deps")
        deps = []
        if not isinstance(deps_raw, list):
            errors.append(f"{where}.deps must be a list of lemma ids")
            deps_raw = []
        else:
            used_deps = set()
            for dep_index, dep in enumerate(deps_raw):
                if not isinstance(dep, str) or not dep.strip():
                    errors.append(f"{where}.deps[{dep_index}] must be a nonempty string")
                    continue
                dep = dep.strip()
                if dep in used_deps:
                    errors.append(f"{where}.deps contains duplicate id {dep!r}")
                    continue
                used_deps.add(dep)
                deps.append(dep)
                if lid is not None and dep == lid:
                    errors.append(f"{where}.deps must not contain its own id {lid!r}")

        terms_raw = lemma.get("search_terms")
        terms = []
        if not isinstance(terms_raw, list) or not terms_raw:
            errors.append(f"{where}.search_terms must be a nonempty list")
            terms_raw = []
        elif len(terms_raw) > MAX_SEARCH_TERMS:
            errors.append(f"{where}.search_terms may contain at most {MAX_SEARCH_TERMS} terms")
        else:
            seen_terms = set()
            for term_index, term in enumerate(terms_raw):
                if not isinstance(term, str) or not term.strip():
                    errors.append(f"{where}.search_terms[{term_index}] must be a nonempty string")
                    continue
                term = " ".join(term.split())
                if len(term) > MAX_TERM_CHARS:
                    errors.append(f"{where}.search_terms[{term_index}] is too long")
                    continue
                key = term.casefold()
                if key in seen_terms:
                    continue
                seen_terms.add(key)
                terms.append(term)

        normalized.append({
            "id": lid,
            "statement": statement.strip() if isinstance(statement, str) else "",
            "proof": proof.strip() if isinstance(proof, str) else "",
            "deps": deps,
            "search_terms": terms,
        })

    id_set = set(ids)
    for lemma in normalized:
        lid = lemma["id"]
        if lid is None:
            continue
        for dep in lemma["deps"]:
            if dep not in id_set:
                errors.append(f"lemma {lid!r} depends on unknown lemma id {dep!r}")
    graph = {lemma["id"]: [d for d in lemma["deps"] if d in id_set] for lemma in normalized if lemma["id"]}
    color = {}
    stack = []
    cycle = []

    def visit(node):
        color[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if nxt == node:
                continue
            if color.get(nxt, 0) == 0:
                if visit(nxt):
                    return True
            elif color.get(nxt) == 1:
                start = stack.index(nxt)
                cycle.extend(stack[start:] + [nxt])
                return True
        stack.pop()
        color[node] = 2
        return False

    if not cycle:
        for node in graph:
            if color.get(node, 0) == 0 and visit(node):
                break
    if cycle:
        errors.append("dependency cycle: " + " -> ".join(cycle))

    final = obj.get("final")
    if not isinstance(final, str) or not final.strip():
        errors.append("final must be a nonempty lemma id")
        final = None
    else:
        if final != final.strip():
            errors.append("final must not have surrounding whitespace")
        final = final.strip()
        if final not in id_set:
            errors.append(f"final lemma id {final!r} does not exist")
        else:
            covered = set()
            todo = [final]
            while todo:
                node = todo.pop()
                if node in covered:
                    continue
                covered.add(node)
                todo.extend(graph.get(node, []))
            missing = [lid for lid in ids if lid not in covered]
            if missing:
                errors.append(
                    "final node dependency closure does not cover lemmas: " + ", ".join(missing)
                )
    if errors:
        raise BlueprintError(errors)
    return {
        "protocol": BLUEPRINT_PROTOCOL,
        "final": final,
        "lemmas": normalized,
    }


def parse_proof_submission(text):
    """Parse a solver response into full proof + validated blueprint."""
    raw = (text or "").strip()
    errors = []
    lines = raw.splitlines()
    if not lines or lines[0].strip() == "INCOMPLETE PROOF:":
        errors.append("submission must be a complete proof starting with PROOF: on its own line; INCOMPLETE PROOF: is not accepted")
    elif lines[0].strip() != "PROOF:":
        errors.append("submission must start with PROOF: on its own line")
    if "INCOMPLETE PROOF:" in raw and not any("INCOMPLETE PROOF:" in e for e in errors):
        errors.append("INCOMPLETE PROOF: is not accepted")
    blocks = [(m.start(), m.end(), m.group(1).lower(), m.group(2)) for m in FENCE_RE.finditer(raw)]
    json_blocks = [b for b in blocks if b[2] in {"json", "blueprint", "blueprint-json"}]
    blueprint = None
    blueprint_block = ""
    if len(json_blocks) != 1:
        errors.append(
            "submission must include exactly one fenced json code block containing the blueprint "
            f"(found {len(json_blocks)})"
        )
    else:
        start, end, _lang, body = json_blocks[0]
        blueprint_block = raw[start:end]
        try:
            obj = json.loads(body)
        except (TypeError, ValueError) as exc:
            errors.append(f"blueprint JSON is invalid: {exc}")
        else:
            try:
                blueprint = validate_blueprint(obj)
            except BlueprintError as exc:
                errors.extend(f"blueprint: {msg}" for msg in exc.errors)
    if json_blocks:
        start, end = json_blocks[0][0], json_blocks[0][1]
        without_block = (raw[:start] + raw[end:]).strip()
        body_text = "\n".join(without_block.splitlines()[1:]).strip()
    else:
        body_text = "\n".join(raw.splitlines()[1:]).strip()
    if not body_text:
        errors.append("PROOF body must be nonempty outside the blueprint block")
    return {
        "proof_text": raw,
        "proof_body": body_text,
        "blueprint": blueprint,
        "blueprint_block": blueprint_block,
        "errors": errors,
    }


def topological_order(blueprint):
    """Return lemma ids in dependency order (dependencies first)."""
    lemmas = blueprint.get("lemmas") or []
    order_index = {lemma["id"]: i for i, lemma in enumerate(lemmas)}
    indegree = {lemma["id"]: len([d for d in lemma.get("deps", []) if d in order_index]) for lemma in lemmas}
    children = {lid: [] for lid in order_index}
    for lemma in lemmas:
        for dep in lemma.get("deps", []):
            if dep in order_index:
                children[dep].append(lemma["id"])
    ready = [(order_index[lid], lid) for lid, deg in indegree.items() if deg == 0]
    heapq.heapify(ready)
    out = []
    while ready:
        _, lid = heapq.heappop(ready)
        out.append(lid)
        for child in children.get(lid, []):
            indegree[child] -= 1
            if indegree[child] == 0:
                heapq.heappush(ready, (order_index[child], child))
    if len(out) != len(order_index):
        raise BlueprintError(["dependency graph contains a cycle"])
    return out


def parse_missing_lemma(text, max_queries=6):
    raw = (text or "").strip()
    if not raw.startswith("MISSING_LEMMA:"):
        return {"matched": False}
    payload = raw[len("MISSING_LEMMA:"):].strip()
    fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n?```", payload, re.S)
    if fence:
        payload = fence.group(1).strip()
    try:
        obj = json.loads(payload)
    except ValueError as exc:
        return {"matched": True, "error": f"MISSING_LEMMA must be followed by a JSON object: {exc}"}
    if not isinstance(obj, dict):
        return {"matched": True, "error": "MISSING_LEMMA payload must be a JSON object"}
    extra = sorted(set(obj) - {"queries", "reason"})
    if extra:
        return {"matched": True, "error": "unexpected MISSING_LEMMA field(s): " + ", ".join(extra)}
    queries = obj.get("queries")
    if not isinstance(queries, list) or not queries:
        return {"matched": True, "error": "MISSING_LEMMA requires a nonempty queries list"}
    if len(queries) > max_queries:
        return {"matched": True, "error": f"MISSING_LEMMA allows at most {max_queries} queries"}
    clean = []
    seen = set()
    for index, q in enumerate(queries):
        if not isinstance(q, str) or not q.strip():
            return {"matched": True, "error": f"MISSING_LEMMA queries[{index}] must be a nonempty string"}
        q = " ".join(q.split())
        if len(q) > MAX_TERM_CHARS:
            return {"matched": True, "error": f"MISSING_LEMMA queries[{index}] is too long"}
        if q.casefold() in seen:
            continue
        seen.add(q.casefold())
        clean.append(q)
    reason = obj.get("reason", "")
    if not isinstance(reason, str):
        return {"matched": True, "error": "MISSING_LEMMA reason must be a string"}
    return {"matched": True, "queries": clean, "reason": reason.strip(), "error": None}


def parse_math_gap(text, lemma_ids=None):
    raw = (text or "").strip()
    if not raw.startswith("MATH_GAP:"):
        return {"matched": False}
    payload = raw[len("MATH_GAP:"):].strip()
    fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n?```", payload, re.S)
    if fence:
        payload = fence.group(1).strip()
    try:
        obj = json.loads(payload)
    except ValueError as exc:
        return {"matched": True, "error": f"MATH_GAP must be followed by a JSON object: {exc}"}
    if not isinstance(obj, dict):
        return {"matched": True, "error": "MATH_GAP payload must be a JSON object"}
    extra = sorted(set(obj) - {"node", "reason"})
    if extra:
        return {"matched": True, "error": "unexpected MATH_GAP field(s): " + ", ".join(extra)}
    node = obj.get("node")
    reason = obj.get("reason")
    if not isinstance(node, str) or not node.strip():
        return {"matched": True, "error": "MATH_GAP requires a nonempty node id"}
    if not isinstance(reason, str) or not reason.strip():
        return {"matched": True, "error": "MATH_GAP requires a nonempty reason"}
    node = node.strip()
    if lemma_ids is not None and node not in set(lemma_ids):
        return {
            "matched": True,
            "error": f"MATH_GAP node {node!r} is not in the current blueprint ids: {', '.join(lemma_ids)}",
        }
    return {"matched": True, "node": node, "reason": reason.strip(), "error": None}


def _clean_queries(entries, max_queries):
    cleaned = []
    seen = set()
    truncated = False
    for label, raw_query in entries:
        if not isinstance(raw_query, str):
            continue
        query = " ".join(raw_query.split())
        if not query:
            continue
        key = query.casefold()
        if key in seen:
            continue
        if len(cleaned) >= max_queries:
            truncated = True
            break
        seen.add(key)
        cleaned.append((label, query))
    return cleaned, truncated


def _run_queries(search_fn, entries, *, max_queries, max_candidates, max_lines_per_query):
    cleaned, truncated = _clean_queries(entries, max_queries)
    queries = []
    candidates = []
    seen_candidates = set()
    for label, query in cleaned:
        if len(candidates) >= max_candidates:
            truncated = True
            break
        started = time.monotonic()
        try:
            result = search_fn(query)
            seconds = time.monotonic() - started
            if isinstance(result, dict):
                ok = bool(result.get("ok", True))
                text = str(result.get("text") or "")
                error = None if ok else (text[:300] or "search failed")
            else:
                ok = True
                text = str(result or "")
                error = None
        except TimeoutError:
            raise
        except Exception as exc:  # noqa: BLE001 - reported as a failed candidate lookup
            seconds = time.monotonic() - started
            ok = False
            text = ""
            error = f"{type(exc).__name__}: {exc}"[:300]
        record = {
            "lemma": label,
            "query": query,
            "ok": ok,
            "error": error,
            "seconds": round(seconds, 3),
        }
        queries.append(record)
        if not ok:
            continue
        added = 0
        for raw_line in text[:MAX_RAW_SEARCH_CHARS].splitlines():
            line = " ".join(raw_line.strip().split())
            if not line:
                continue
            lower = line.lower()
            if lower.startswith("local matches for ") or lower.startswith("no local matches for "):
                continue
            if "local mathlib grep failed" in lower:
                continue
            if line.startswith(FENCE_START):
                continue
            if len(line) > MAX_CANDIDATE_CHARS:
                line = line[: MAX_CANDIDATE_CHARS - 3] + "..."
            key = line.casefold()
            if key in seen_candidates:
                continue
            if len(candidates) >= max_candidates:
                truncated = True
                break
            if added >= max_lines_per_query:
                break
            seen_candidates.add(key)
            added += 1
            candidates.append({
                "status": "candidate",
                "lemma": label,
                "query": query,
                "text": line,
            })
        if added >= max_lines_per_query:
            truncated = True
    return {
        "protocol": SEARCH_INDEX_PROTOCOL,
        "queries": queries,
        "candidates": candidates,
        "truncated": truncated,
    }


def build_search_index(
    item,
    blueprint,
    search_fn,
    *,
    version=None,
    max_queries=MAX_QUERIES,
    max_queries_per_lemma=MAX_QUERIES_PER_LEMMA,
    max_candidates=MAX_CANDIDATES,
    max_lines_per_query=MAX_LINES_PER_QUERY,
):
    """Traverse the blueprint in dependency order and run bounded local searches."""
    order = topological_order(blueprint)
    by_id = {lemma["id"]: lemma for lemma in blueprint["lemmas"]}
    entries = []
    for lid in order:
        terms = by_id[lid].get("search_terms") or []
        for term in terms[:max_queries_per_lemma]:
            entries.append((lid, term))
    result = _run_queries(
        search_fn,
        entries,
        max_queries=max_queries,
        max_candidates=max_candidates,
        max_lines_per_query=max_lines_per_query,
    )
    result.update({
        "version": version,
        "mode": "blueprint-prefetch",
        "item_id": item.get("id") if isinstance(item, dict) else None,
        "order": order,
        "limits": {
            "max_queries": max_queries,
            "max_queries_per_lemma": max_queries_per_lemma,
            "max_candidates": max_candidates,
            "max_lines_per_query": max_lines_per_query,
        },
        "candidate_policy": "unverified-candidates",
    })
    return result


def supplemental_search(
    queries,
    search_fn,
    *,
    lemma="diagnostic",
    max_queries=MAX_SUPPLEMENTAL_QUERIES,
    max_candidates=MAX_SUPPLEMENTAL_CANDIDATES,
    max_lines_per_query=3,
):
    entries = [(lemma, q) for q in (queries or []) if isinstance(q, str)]
    result = _run_queries(
        search_fn,
        entries,
        max_queries=max_queries,
        max_candidates=max_candidates,
        max_lines_per_query=max_lines_per_query,
    )
    result.update({
        "mode": "supplemental",
        "lemma": lemma,
        "limits": {
            "max_queries": max_queries,
            "max_candidates": max_candidates,
            "max_lines_per_query": max_lines_per_query,
        },
        "candidate_policy": "unverified-candidates",
    })
    return result


def format_search_candidates(
    index,
    *,
    title="Local Mathlib search candidates (UNVERIFIED CANDIDATES from local lean_search; not facts, verify with lean_check):",
    max_chars=MAX_INDEX_PROMPT_CHARS,
):
    lines = [title]
    candidates = index.get("candidates") or []
    if not candidates:
        lines.append("- (no candidates)")
    used = len(lines[0])
    for cand in candidates:
        line = f"- [candidate] lemma={cand.get('lemma')} query=({cand.get('query')}): {cand.get('text')}"
        if used + len(line) + 1 > max_chars:
            lines.append("- (candidate list truncated to stay bounded)")
            break
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines)


UNKNOWN_LEMMA_PATTERNS = (
    re.compile(r"unknown\s+(?:identifier|constant|declaration|namespace|module|package|type|name|field)\s+[\x60\x27\x22]([^\x60\x27\x22]+)[\x60\x27\x22]", re.I),
    re.compile(r"unknown\s+(?:identifier|constant|declaration|namespace)\s+([A-Za-z_][\w.\x27]*)", re.I),
)


def extract_unknown_lemma_queries(grade_result, limit=MAX_SUPPLEMENTAL_QUERIES):
    """Extract identifiers named by 'unknown ...' compiler diagnostics."""
    texts = []
    if not isinstance(grade_result, dict):
        return []
    for err in grade_result.get("errors") or []:
        if isinstance(err, dict):
            texts.append(str(err.get("message") or ""))
            for extra in err.get("extra") or []:
                texts.append(str(extra))
        else:
            texts.append(str(err))
    for note in grade_result.get("notes") or []:
        texts.append(str(note))
    joined = "\n".join(texts)
    out = []
    seen = set()
    for pattern in UNKNOWN_LEMMA_PATTERNS:
        for match in pattern.finditer(joined):
            name = match.group(1).strip()
            if not name:
                continue
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            out.append(name)
            if len(out) >= limit:
                return out
    return out
