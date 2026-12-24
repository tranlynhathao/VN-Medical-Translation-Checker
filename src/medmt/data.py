"""Cleaning and leak-free splitting of line-aligned parallel text.

MedEV ships no document ids, but lines of one article sit next to each other. A held-out sentence
found in the training file therefore removes that line and its neighbours, not the line alone.
"""

import math
import re
import statistics
import unicodedata
from collections import Counter, defaultdict

SHINGLE = 8  # length in words of the runs used to find partial copies
COVER = 0.5  # share of a sentence's runs that makes it a copy
MIN_WORDS = 5  # shorter lines ("Methods:") repeat everywhere and identify no document
WINDOW = 5  # neighbouring lines dropped on each side of a hit
BLOCK = 8  # consecutive lines treated as one document for sampling and confidence intervals

_WORD = re.compile(r"\w+")
_VI_MARK = re.compile(r"[ăâđêôơưàảãạáằẳẵặắầẩẫậấèẻẽẹéềểễệếìỉĩịíòỏõọóồổỗộốờởỡợớùủũụúừửữựứỳỷỹỵý]", re.I)
_DIGITS = re.compile(r"\d+")


def words(text: str) -> list[str]:
    return _WORD.findall(unicodedata.normalize("NFC", text).lower())


def sentence(text: str) -> str:
    """The sentence as a comparable string, or "" when it is too short to identify anything."""
    w = words(text)
    return " ".join(w) if len(w) >= MIN_WORDS else ""


def runs(text: str) -> set[str]:
    """Every run of SHINGLE words in the sentence."""
    w = words(text)
    return {" ".join(w[i : i + SHINGLE]) for i in range(len(w) - SHINGLE + 1)}


class HeldOut:
    """The text a training line must not repeat."""

    def __init__(self, pairs):
        texts = [t for pair in pairs for t in pair]
        self.sentences = {sentence(t) for t in texts} - {""}
        self.runs = set().union(*(runs(t) for t in texts))

    def repeats(self, text: str) -> bool:
        """Same sentence, or at least COVER of its word runs found in the held-out text.

        One shared run is not enough: medical abstracts share long stock phrases.
        """
        if sentence(text) in self.sentences:
            return True
        mine = runs(text)
        return bool(mine) and len(mine & self.runs) / len(mine) >= COVER


def leaked_lines(pairs, held_out, window: int = WINDOW) -> tuple[set[int], set[int]]:
    """Return (lines of `pairs` that repeat `held_out`, those lines plus their neighbours)."""
    held = HeldOut(held_out)
    hits = {i for i, (en, vi) in enumerate(pairs) if held.repeats(en) or held.repeats(vi)}
    dropped = {j for i in hits for j in range(max(0, i - window), min(len(pairs), i + window + 1))}
    return hits, dropped


def flags(en: str, vi: str) -> list[str]:
    """Cheap signs that a pair is broken. They are counts for a table, not proof."""
    out = []
    if not en.strip() or not vi.strip():
        return ["empty"]
    if words(en) == words(vi) and len(words(en)) >= MIN_WORDS:
        out.append("same_text")
    ratio = len(vi) / len(en)
    if max(len(en), len(vi)) > 40 and not 0.4 <= ratio <= 2.5:
        out.append("length_mismatch")
    if len(words(vi)) >= 8 and not _VI_MARK.search(vi):
        out.append("vietnamese_side_not_vietnamese")
    a, b = set(_DIGITS.findall(en)), set(_DIGITS.findall(vi))
    if a and b and not a & b:
        out.append("no_number_in_common")
    return out


def split_report(pairs) -> dict:
    seen, duplicates, counts = set(), 0, {}
    flagged = 0
    for en, vi in pairs:
        key = (" ".join(words(en)), " ".join(words(vi)))
        duplicates += key in seen
        seen.add(key)
        found = flags(en, vi)
        flagged += bool(found)
        for name in found:
            counts[name] = counts.get(name, 0) + 1
    n = len(pairs)
    return {
        "pairs": n,
        "duplicate_pairs": duplicates,
        "duplicate_share": round(duplicates / n, 5) if n else 0,
        "suspect_pairs": flagged,
        "suspect_share": round(flagged / n, 5) if n else 0,
        "suspect_by_kind": dict(sorted(counts.items())),
        "median_english_words": statistics.median(len(words(en)) for en, _ in pairs) if n else 0,
    }


def clean(train, dev, test, window: int = WINDOW):
    """Drop from dev what is in test, and from train what is in dev or test.

    Returns index lists to keep for train and dev, the test set being left whole, plus counts.
    """
    dev_hits, _ = leaked_lines(dev, test, window=0)
    keep_dev = [i for i, (en, vi) in enumerate(dev) if i not in dev_hits and "empty" not in flags(en, vi)]
    hits, dropped = leaked_lines(train, list(dev) + list(test), window)
    seen, keep_train, bad, repeated = set(), [], 0, 0
    for i, (en, vi) in enumerate(train):
        if i in dropped:
            continue
        found = flags(en, vi)
        if found and set(found) - {"no_number_in_common"}:
            bad += 1
            continue
        key = (" ".join(words(en)), " ".join(words(vi)))
        if key in seen:
            repeated += 1
            continue
        seen.add(key)
        keep_train.append(i)
    counts = {
        "train_lines_sharing_text_with_dev_or_test": len(hits),
        "train_lines_removed_with_neighbours": len(dropped),
        "train_broken_pairs_removed": bad,
        "train_duplicates_removed": repeated,
        "dev_lines_sharing_text_with_test": len(dev_hits),
        "train_kept": len(keep_train),
        "dev_kept": len(keep_dev),
    }
    return keep_train, keep_dev, counts


RARE = 60  # a word found in more blocks than this says nothing about which article a block is from


def similar_blocks(held: dict, train: dict, rare: int = RARE):
    """For each held-out block, the training blocks sharing its rare words: (held id, {train id: cosine}).

    MedEV has no document ids. Blocks are BLOCK consecutive lines and TF-IDF cosine over rare words
    stands in for "same article". Both arguments map a block id to the block's English text.
    """
    bags = {b: Counter(w for w in words(t) if len(w) > 3 and not w.isdigit()) for b, t in train.items()}
    df = Counter(w for bag in bags.values() for w in bag)
    idf = {w: math.log(len(bags) / n) for w, n in df.items() if n <= rare}
    index = defaultdict(list)
    for b, bag in bags.items():
        vector = {w: n * idf[w] for w, n in bag.items() if w in idf}
        size = math.sqrt(sum(x * x for x in vector.values())) or 1.0
        for w, x in vector.items():
            index[w].append((b, x / size))
    for h, text in held.items():
        vector = {w: n * idf[w] for w, n in Counter(words(text)).items() if w in idf}
        size = math.sqrt(sum(x * x for x in vector.values())) or 1.0
        score = Counter()
        for w, x in vector.items():
            for b, y in index[w]:
                score[b] += x / size * y
        yield h, score
