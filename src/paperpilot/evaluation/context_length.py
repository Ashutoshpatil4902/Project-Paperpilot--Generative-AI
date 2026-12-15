"""How long are QASPER papers in tokens? Input for the whole-paper baseline (Team Guide §6, §8.1).

The whole-paper baseline sends the full paper to the LLM, and the guide asks us to
record how many papers exceed the model's context limit. The model is chosen by Part 1
in week 2, so we count tokens now for several common context sizes and pick the right
row once the model is known.

Token counts use tiktoken's ``o200k_base`` encoding as a provider-neutral estimate;
other providers' tokenizers differ by roughly 10-20 %, so treat limits close to the
boundary as uncertain.
"""
from __future__ import annotations

import statistics
from typing import Callable, Iterable, Mapping

CONTEXT_LIMITS = (8_000, 16_000, 32_000, 128_000)
PROMPT_OVERHEAD = 500  # instructions + question + answer budget, in tokens


def paper_text(paper: Mapping) -> str:
    """The text the whole-paper baseline would send: title, abstract, sections, captions."""
    parts = [paper.get("title") or "", paper.get("abstract") or ""]
    full_text = paper.get("full_text") or {}
    for name, paragraphs in zip(full_text.get("section_name") or [],
                                full_text.get("paragraphs") or []):
        parts.append(name or "")
        parts.extend(p for p in paragraphs if isinstance(p, str))
    figures = paper.get("figures_and_tables") or {}
    parts.extend(c for c in (figures.get("caption") or []) if isinstance(c, str))
    return "\n\n".join(p for p in parts if p)


def count_lengths(papers: Iterable[Mapping], count_tokens: Callable[[str], int]) -> dict[str, int]:
    return {str(p["id"]): count_tokens(paper_text(p)) for p in papers}


def summarize(lengths: Mapping[str, int], limits=CONTEXT_LIMITS,
              overhead: int = PROMPT_OVERHEAD) -> dict:
    values = sorted(lengths.values())
    if not values:
        raise ValueError("no papers")
    n = len(values)

    def pct(q):
        return values[min(n - 1, round(q * (n - 1)))]

    return {
        "papers": n,
        "tokens": {"mean": round(statistics.fmean(values)), "median": pct(0.5),
                   "p90": pct(0.9), "p95": pct(0.95), "max": values[-1]},
        "prompt_overhead_tokens": overhead,
        "exceeding_limit": {
            str(limit): {"papers": sum(v + overhead > limit for v in values),
                         "share": round(sum(v + overhead > limit for v in values) / n, 4)}
            for limit in limits
        },
    }


def tiktoken_counter(encoding: str = "o200k_base") -> Callable[[str], int]:
    import tiktoken  # imported lazily so the tests need no download
    enc = tiktoken.get_encoding(encoding)
    return lambda text: len(enc.encode(text, disallowed_special=()))
