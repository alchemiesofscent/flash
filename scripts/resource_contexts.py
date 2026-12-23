#!/usr/bin/env python3
"""Take the Greek example sentences of a vocab file from an open TEI text.

The vocab files in docs/data were first built from another digital text of
the same printed editions. This script keeps every word, level, definition,
translation and ID, and replaces only `contexts[].sentence` (with its
highlight offsets) by the same passage as it stands in the open TEI file
given on the command line. A context whose passage cannot be found there,
or whose highlighted word is absent from it, is removed and reported.

Usage (from the repository root):

    python3 scripts/resource_contexts.py \
        texts/tlg0059.tlg004.perseus-grc2.xml docs/data/tlg0059004.json

Add --check to verify, without writing, that every sentence in the vocab
file occurs in the TEI text.
"""

import argparse
import difflib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict

from lxml import etree

TEI = "http://www.tei-c.org/ns/1.0"
SKIP = {"note", "bibl", "label", "speaker", "teiHeader", "head", "gap"}
BLOCK = {"p", "l", "div", "said", "sp", "quote", "cit", "lg"}


def _letters():
    """Greek letters and combining marks, without the spacing accents,
    breathings and punctuation that share the Greek blocks."""
    spans = []
    for lo, hi in ((0x0300, 0x036F), (0x0370, 0x03FF), (0x1F00, 0x1FFF)):
        for cp in range(lo, hi + 1):
            if unicodedata.category(chr(cp))[0] in "LM":
                if spans and spans[-1][1] == cp - 1:
                    spans[-1][1] = cp
                else:
                    spans.append([cp, cp])
    return "".join(f"\\u{a:04X}-\\u{b:04X}" if a != b else f"\\u{a:04X}" for a, b in spans)


GREEK = re.compile(f"[{_letters()}]+")
MIN_RATIO = 0.9
PAD = 6


def norm(token):
    """Letters only: no accents, breathings or case; final sigma folded."""
    decomposed = unicodedata.normalize("NFD", token)
    letters = "".join(c for c in decomposed if unicodedata.category(c)[0] == "L")
    return letters.lower().replace("ς", "σ")


def tokens_of(text):
    """(start, end, normalised) for each run of Greek letters."""
    found = []
    for m in GREEK.finditer(text):
        n = norm(m.group())
        if n:
            found.append((m.start(), m.end(), n))
    return found


def flat_text(xml_path):
    """The Greek of the edition as one string, and the reference at each offset.

    Editorial deletions are shown as [..] and additions as <..>, as printed.
    """
    root = etree.parse(xml_path).getroot()
    body = root.find(f".//{{{TEI}}}body")
    parts = []
    marks = []  # (offset, ref)
    length = 0

    def put(s):
        nonlocal length
        if s:
            s = unicodedata.normalize("NFC", s)
            parts.append(s)
            length += len(s)

    def walk(el):
        if not isinstance(el.tag, str):
            return
        name = etree.QName(el).localname
        if name in SKIP:
            return
        if name == "div" and el.get("n") and el.get("subtype") in ("section", "bekker_page"):
            marks.append((length, el.get("n")))
        if name == "milestone":
            if el.get("unit") == "page" and el.get("n"):
                marks.append((length, el.get("n")))
            return
        if name in BLOCK:
            put(" ")
        if name == "del":
            put("[")
        if name == "add":
            put("<")
        put(el.text)
        for child in el:
            walk(child)
            put(child.tail)
        if name == "del":
            put("]")
        if name == "add":
            put(">")
        if name in BLOCK:
            put(" ")

    walk(body)
    # Each piece is already NFC. Joining pieces can very rarely compose one
    # more character; the reference marks may then sit a character late,
    # which only affects the choice between otherwise equal matches.
    text = unicodedata.normalize("NFC", "".join(parts))
    return text, marks


def ref_at(marks, offset):
    ref = ""
    for pos, name in marks:
        if pos > offset:
            break
        ref = name
    return ref


class Source:
    def __init__(self, xml_path):
        self.text, self.marks = flat_text(xml_path)
        self.toks = tokens_of(self.text)
        self.norms = [t[2] for t in self.toks]
        self.grams = defaultdict(list)
        for i in range(len(self.norms) - 2):
            self.grams[tuple(self.norms[i:i + 3])].append(i)
        self.single = defaultdict(list)
        for i, n in enumerate(self.norms):
            self.single[n].append(i)

    def locate(self, wanted, ref):
        """Best (first, last, ratio) token span for a list of normalised tokens."""
        m = len(wanted)
        if m == 0:
            return None
        starts = Counter()
        if m >= 3:
            for j in range(m - 2):
                for pos in self.grams.get(tuple(wanted[j:j + 3]), ()):
                    starts[pos - j] += 1
        else:
            for pos in self.single.get(wanted[0], ()):
                if self.norms[pos:pos + m] == wanted:
                    starts[pos] += 1
        if not starts:
            return None
        best = None
        top = starts.most_common(1)[0][1]
        candidates = [s for s, votes in starts.items() if votes >= max(1, top - 1)]
        for start in candidates[:200]:
            lo = max(0, start - PAD)
            hi = min(len(self.norms), start + m + PAD)
            window = self.norms[lo:hi]
            blocks = [b for b in difflib.SequenceMatcher(None, wanted, window, autojunk=False)
                      .get_matching_blocks() if b.size]
            if not blocks:
                continue
            matched = sum(b.size for b in blocks)
            first = lo + blocks[0].b - blocks[0].a
            last = lo + blocks[-1].b + blocks[-1].size - 1 + (m - blocks[-1].a - blocks[-1].size)
            first = max(first, 0)
            last = min(last, len(self.norms) - 1)
            ratio = matched / m
            same_ref = ref_at(self.marks, self.toks[first][0]) == ref
            key = (ratio, same_ref, -abs((last - first + 1) - m))
            if best is None or key > best[0]:
                best = (key, first, last, ratio)
        if best is None:
            return None
        return best[1], best[2], best[3]

    def passage(self, first, last):
        """The text from token `first` to token `last`, with attached punctuation."""
        a = self.toks[first][0]
        b = self.toks[last][1]
        while a > 0 and self.text[a - 1] in "[<(“\"—":
            a -= 1
        while b < len(self.text) and not self.text[b].isspace() and not GREEK.match(self.text[b]):
            b += 1
        return re.sub(r"\s+", " ", self.text[a:b]).strip()


def close_enough(length, ratio):
    """Accept a passage when at most a tenth of its words, or two words in a
    short one, have no counterpart."""
    unmatched = round(length * (1 - ratio))
    return ratio >= MIN_RATIO or unmatched <= 2


def rehighlight(old_sentence, old_start, form, new_sentence):
    """Offsets of the same occurrence of the highlighted word in the new sentence."""
    target = norm(form)
    old = tokens_of(old_sentence)
    ordinal = 0
    for s, e, n in old:
        if n == target:
            if s <= old_start < e or s >= old_start:
                break
            ordinal += 1
    hits = [(s, e) for s, e, n in tokens_of(new_sentence) if n == target]
    if hits:
        return hits[min(ordinal, len(hits) - 1)]
    # The builder highlights by substring, so a form can sit inside a longer
    # word. Keep that behaviour: take the same occurrence of the substring.
    needle = form.lower()
    hay_old, hay_new = old_sentence.lower(), new_sentence.lower()
    if not needle or len(hay_new) != len(new_sentence):
        return None
    before = hay_old.count(needle, 0, old_start) if len(hay_old) == len(old_sentence) else 0
    found = [m.start() for m in re.finditer(re.escape(needle), hay_new)]
    if not found:
        return None
    start = found[min(before, len(found) - 1)]
    return start, start + len(needle)


def resource(source, data):
    report = Counter()
    emptied = []
    for word in data["words"]:
        kept = []
        for ctx in word.get("contexts") or []:
            report["contexts"] += 1
            old = unicodedata.normalize("NFC", ctx["sentence"])
            wanted = [n for _, _, n in tokens_of(old)]
            found = source.locate(wanted, ctx.get("ref", ""))
            if found is None or not close_enough(len(wanted), found[2]):
                report["removed: passage not found"] += 1
                continue
            first, last, ratio = found
            sentence = source.passage(first, last)
            span = rehighlight(old, ctx["highlight_start"], ctx["form"], sentence)
            if span is None:
                report["removed: word not in passage"] += 1
                continue
            report["same words" if ratio == 1.0 and last - first + 1 == len(wanted)
                   else "wording differs"] += 1
            shown = sentence[span[0]:span[1]]
            if shown.lower() != ctx["form"].lower():
                report["form respelled"] += 1
                ctx["form"] = shown
            ctx["sentence"] = sentence
            ctx["highlight_start"], ctx["highlight_end"] = span
            kept.append(ctx)
        if word.get("contexts") is not None:
            if word["contexts"] and not kept:
                emptied.append(word["lemma"])
            word["contexts"] = kept
    return report, emptied


def check(source, data):
    haystack = re.sub(r"\s+", " ", source.text)
    missing = 0
    total = 0
    for word in data["words"]:
        for ctx in word.get("contexts") or []:
            total += 1
            if re.sub(r"\s+", " ", ctx["sentence"]) not in haystack:
                missing += 1
    return total, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("xml_path")
    parser.add_argument("json_path")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    source = Source(args.xml_path)
    with open(args.json_path, encoding="utf-8") as fh:
        raw = fh.read()
    data = json.loads(raw)

    if args.check:
        total, missing = check(source, data)
        print(f"{total} sentences, {missing} not found in {args.xml_path}")
        sys.exit(1 if missing else 0)

    report, emptied = resource(source, data)
    indent = 2 if raw.startswith("{\n  \"") else None
    with open(args.json_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=indent)
        if raw.endswith("\n"):
            fh.write("\n")
    for key, value in sorted(report.items()):
        print(f"  {key}: {value}")
    print(f"  words left without an example sentence: {len(emptied)}")
    if emptied:
        print("   ", ", ".join(emptied[:40]))


if __name__ == "__main__":
    main()
