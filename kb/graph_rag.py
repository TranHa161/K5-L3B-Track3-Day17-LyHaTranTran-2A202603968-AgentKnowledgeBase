"""Part 6 — GraphRAG: answer by walking the knowledge graph, not by ranking chunks.

    seeds     entities/symbols named in the question  +  pages BM25 likes best
    expand    breadth-first walk up to `hops`, skipping structural edges and hub nodes
    textualize  typed facts  "head -[REL]-> tail  (source; evidence)"  + best chunk per reached page

Global/community summaries (Edge et al., 2024) are a stretch goal; this is the *local* variant.

    python -m kb.graph_rag "Can I use the 3D view together with map mode?"
    python -m kb.graph_rag --related "map mode"
"""
from __future__ import annotations

import argparse
import re
from collections import deque
from functools import lru_cache

from . import llm
from .flat_rag import generate
from .graph_build import canon, load
from .retriever import get_retriever, tokenize

SKIP_RELATIONS = {"IN_SECTION", "NEXT", "MEMBER_OF"}   # structural: they connect everything to everything
HUB_DEGREE = 40                                        # do not expand *through* nodes busier than this
MAX_FACTS = 40
MAX_PAGES = 6
FACT_RELATIONS = {"RELATED", "LINKS_TO", "MENTIONS"}   # non-llm edges worth showing as facts
_STRUCTURAL_TYPES = {"Page", "Section", "Object"}


@lru_cache(maxsize=1)
def graph():
    return load()


def _label(g, n: str) -> str:
    return g.nodes[n].get("label", n)


# --------------------------------------------------------------------------- seeds
def seeds(question: str, g=None, k_pages: int = 3) -> list[str]:
    """Return seed node ids for the question, most specific first, no duplicates:
      1. every Symbol / Entity node whose canonical label occurs in the question
         (match whole words; for single-word labels require length >= 4 to avoid noise),
      2. the pages of the top-`k_pages` BM25 chunks for the question ("page:<slug>").
    """
    g = g or graph()
    out: list[str] = []

    # 1) entity / symbol labels found in the question, longest label first
    by_label: dict[str, list[str]] = {}
    for n, d in g.nodes(data=True):
        if d.get("type") not in _STRUCTURAL_TYPES and not n.startswith(("page:", "section:", "obj:")):
            key = canon(str(d.get("label", "")))
            if key and (" " in key or "." in key or len(key) >= 4):
                by_label.setdefault(key, []).append(n)
    text = " " + canon(question) + " "
    for key in sorted(by_label, key=len, reverse=True):
        pat = re.compile(r"(?<![\w])" + re.escape(key) + r"(?![\w])")
        m = pat.search(text)
        if not m:
            continue
        text = text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]   # 'map' can't re-match 'map mode'
        for n in sorted(by_label[key]):            # sym: before ent: -> API node first
            if n not in out:
                out.append(n)

    # 2) pages of the top BM25 chunks
    added = 0
    for c in get_retriever().search(question, max(k_pages * 4, 10)):
        node = f"page:{c['slug']}"
        if node in g and node not in out:
            out.append(node)
            added += 1
            if added >= k_pages:
                break
    return out


# --------------------------------------------------------------------------- expand
def expand(g, start: list[str], hops: int = 2) -> tuple[set[str], list[tuple]]:
    """Breadth-first walk from the seeds over edges in BOTH directions (g.out_edges and
    g.in_edges), up to `hops` steps. Ignore edges whose relation is in SKIP_RELATIONS.
    A node with total degree > HUB_DEGREE may be reached but is not expanded further
    (seeds are always expanded). Returns (visited nodes, list of traversed edges as
    (u, v, data) tuples, each edge once)."""
    start = [s for s in dict.fromkeys(start) if s in g]
    seed_set = set(start)
    visited: set[str] = set(start)
    edges: list[tuple] = []
    seen_edges: set[tuple] = set()
    queue = deque((s, 0) for s in start)
    while queue:
        n, depth = queue.popleft()
        if depth >= hops:
            continue
        if n not in seed_set and g.degree(n) > HUB_DEGREE:   # reached, but do not walk through hubs
            continue
        for u, v, k, d in list(g.out_edges(n, keys=True, data=True)) + list(g.in_edges(n, keys=True, data=True)):
            if d.get("relation") in SKIP_RELATIONS:
                continue
            if (u, v, k) not in seen_edges:
                seen_edges.add((u, v, k))
                edges.append((u, v, d))
            other = v if u == n else u
            if other not in visited:
                visited.add(other)
                queue.append((other, depth + 1))
    return visited, edges


# --------------------------------------------------------------------------- textualize
def _edge_score(d: dict, question_tokens: set[str], g, u, v) -> float:
    """Prefer semantic (llm) edges and edges whose endpoints share words with the question."""
    words = set(tokenize(_label(g, u) + " " + _label(g, v)))
    return {"llm": 3.0, "derived": 1.0}.get(d.get("layer"), 0.5) + len(words & question_tokens)


def textualize(g, question: str, nodes: set[str], edges: list[tuple]) -> tuple[str, list[str]]:
    """Turn the subgraph into LLM context. Returns (context text, page slugs used).

    * Facts: keep llm-layer and RELATED/LINKS_TO/MENTIONS edges, rank them with _edge_score,
      keep the top MAX_FACTS, one line each:
          Chart.layout -[REQUIRES]-> chart.load   [graph-nexus-api-chart-layout] "evidence..."
      (llm edges carry an evidence quote; other edges just the source slug).
    * Passages: for the reached pages (page:<slug> nodes), rank them by how many kept facts
      cite them, keep MAX_PAGES, and add the best BM25 chunk *from that page* for the question.
      Format passages as "[slug] text" so generate() can cite them.
    """
    q_tokens = set(tokenize(question))

    # --- facts: semantic + a few useful structural relations, ranked
    kept = [(u, v, d) for u, v, d in edges
            if d.get("layer") == "llm" or d.get("relation") in FACT_RELATIONS]
    kept.sort(key=lambda e: _edge_score(e[2], q_tokens, g, e[0], e[1]), reverse=True)
    facts, seen_lines = [], set()
    cites: dict[str, int] = {}
    for u, v, d in kept:
        line = f"{_label(g, u)} -[{d.get('relation')}]-> {_label(g, v)}   [{d.get('source', '')}]"
        if d.get("layer") == "llm" and d.get("evidence"):
            line += f' "{d["evidence"]}"'
        if line in seen_lines:
            continue
        seen_lines.add(line)
        facts.append(line)
        cited = {d.get("source")} | {n[len("page:"):] for n in (u, v) if n.startswith("page:")}
        for slug in cited:
            if slug and f"page:{slug}" in g:
                cites[slug] = cites.get(slug, 0) + 1
        if len(facts) >= MAX_FACTS:
            break

    # --- passages: reached pages ranked by citations in kept facts, tie-break by BM25 rank
    hits = get_retriever().search(question, 200)
    best_chunk: dict[str, dict] = {}
    for c in hits:
        best_chunk.setdefault(c["slug"], c)
    bm25_rank = {slug: i for i, slug in enumerate(best_chunk)}
    reached = {n[len("page:"):] for n in nodes if n.startswith("page:")}
    candidates = sorted(reached, key=lambda s: (-cites.get(s, 0), bm25_rank.get(s, len(bm25_rank)), s))
    pages, passages = [], []
    for slug in candidates:
        chunk = best_chunk.get(slug)
        if chunk is None:
            continue
        pages.append(slug)
        passages.append(f"[{slug}] {chunk['text']}")
        if len(pages) >= MAX_PAGES:
            break

    parts = []
    if facts:
        parts.append("Knowledge-graph facts (head -[RELATION]-> tail [source page] \"evidence\"):\n"
                     + "\n".join(facts))
    if passages:
        parts.append("Passages:\n\n" + "\n\n".join(passages))
    return "\n\n".join(parts), pages


# --------------------------------------------------------------------------- answer
def answer(question: str, hops: int = 2, hybrid: bool = False) -> dict:
    """GraphRAG answer. hybrid=True also appends the flat-RAG top-4 chunks (graph + text)."""
    g = graph()
    start = seeds(question, g)
    nodes, edges = expand(g, start, hops)
    context, pages = textualize(g, question, nodes, edges)
    if hybrid:
        extra = [c for c in get_retriever().search(question, 4) if c["slug"] not in pages]
        context += "\n\n" + "\n\n".join(f"[{c['slug']}] {c['text']}" for c in extra)
        pages += list(dict.fromkeys(c["slug"] for c in extra))
    return {"answer": generate(question, context), "pages": pages, "seeds": start[:10],
            "subgraph": {"nodes": len(nodes), "edges": len(edges)},
            "context_tokens": llm.approx_tokens(context)}


def related(entity: str, g=None) -> list[str]:
    """Every semantic (llm-layer) edge touching an entity, for exploration in class."""
    g = g or graph()
    key = canon(entity)
    nodes = [n for n, d in g.nodes(data=True) if canon(d.get("label", "")) == key]
    out = []
    for n in nodes:
        for u, v, d in list(g.out_edges(n, data=True)) + list(g.in_edges(n, data=True)):
            if d.get("layer") == "llm":
                out.append(f"{_label(g, u)} -[{d['relation']}]-> {_label(g, v)}  [{d['source']}]")
    return sorted(set(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--related")
    ap.add_argument("--hybrid", action="store_true")
    args = ap.parse_args()
    if args.related:
        print("\n".join(related(args.related)) or "(no semantic edges: did you build with the LLM layer?)")
    else:
        q = " ".join(args.question) or "Can I use the 3D view together with map mode?"
        out = answer(q, hybrid=args.hybrid)
        print(out["answer"], "\n\npages:", ", ".join(out["pages"]))
        print("seeds:", out["seeds"], "| subgraph:", out["subgraph"])