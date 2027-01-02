"""Heuristic surface features only. Never use score, topic or provenance as input."""
import re
from collections import Counter
from statistics import fmean

STYLE = ("markdown_per_line", "list_per_line", "avg_sentence_chars",
         "repeat_3gram", "greeting", "summary", "blank_line_rate")
COUNT = ("sentences", "paragraphs", "markdown", "lists")


def style(text):
    lines = text.splitlines() or [""]
    nonempty = [s for s in lines if s.strip()]
    sentences = [s.strip() for s in re.split(r"[.!?。！？\n]+", text) if s.strip()]
    paragraphs = [s for s in re.split(r"\n\s*\n", text) if s.strip()]
    markdown = sum(bool(re.search(r"^\s*#{1,6}\s|[*][*]|__|^\s*~~~|\x60", s)) for s in nonempty)
    lists = sum(bool(re.match(r"^\s*(?:[-+*]|\d+[.)、])\s+", s)) for s in nonempty)
    words = re.findall(r"[\u3400-\u9fff]|[a-z0-9_]+", text.lower())
    triples = Counter(zip(words, words[1:], words[2:]))
    n = max(len(nonempty), 1)
    return dict(sentences=len(sentences), paragraphs=len(paragraphs),
                markdown=markdown, lists=lists, markdown_per_line=markdown/n,
                list_per_line=lists/n, blank_line_rate=1-len(nonempty)/len(lines),
                avg_sentence_chars=fmean(map(len, sentences)) if sentences else 0,
                repeat_3gram=1-len(triples)/sum(triples.values()) if triples else 0,
                greeting=int(bool(re.match(r"^\s*(?:sure\b|certainly\b|of course\b|当然|好的)", text, re.I))),
                summary=int(bool(re.search(r"\bin (?:conclusion|summary)\b|总之|综上|总而言之", text, re.I))))


def style_summary(pairs):
    return {feature: {side: fmean(p[side][feature] for p in pairs)
                      for side in ("chosen", "rejected")} for feature in COUNT + STYLE}
