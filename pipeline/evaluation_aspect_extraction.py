"""
Evaluation: accuracy of the aspect extraction step.

Every generated sentence comes from a fragment whose true aspect is
known, so the keyword matcher in transform_reviews.py can be checked
against that ground truth.

  Part 1  fragment library. Each fragment is tested once for every
          service category its aspect can appear in, with the
          category-aware filter applied as in the pipeline:
          development dictionary on set 1  (in-sample)
          development dictionary on set 2  (held-out: generalisation)
          production dictionary on set 1 and set 2 (in-sample after the
          maintenance pass)
  Part 2  the generated reviews as processed by the pipeline: how many
          sentences the category-aware filter kept from an aspect their
          service category cannot have, and how many observations
          loaded into TRANSFORMED_OBSERVATIONS carry the correct aspect
  Part 3  most frequent errors on the held-out set

"Wrong" means a sentence was given another aspect and is loaded under
it. "Unmatched" means no keyword matched; the sentence is dropped and
produces no fact.

Run from the folder containing warehouse.db, after run_pipeline.py.
"""

import sqlite3
from collections import Counter

from nltk.tokenize import sent_tokenize

from extract_source_fragments import FRAGMENTS, FRAGMENTS_SET_1, FRAGMENTS_SET_2
from transform_aspect_keywords import DEVELOPMENT_KEYWORDS, KEYWORDS, ASPECTS_BY_CATEGORY
from transform_reviews import compile_keywords, identify_aspect, allowed_aspects_for


def score(fragments, compiled):
    """One test case per (fragment, category the aspect can appear in)."""
    results = []
    for aspect, _tier, text in fragments:
        for category, aspects in ASPECTS_BY_CATEGORY.items():
            if aspect in aspects:
                results.append((aspect, identify_aspect(text, compiled, set(aspects))))
    correct = sum(1 for true, pred in results if pred == true)
    unmatched = sum(1 for _true, pred in results if pred is None)
    wrong = len(results) - correct - unmatched
    return correct, wrong, unmatched, results


def print_line(label, fragments, compiled):
    correct, wrong, unmatched, results = score(fragments, compiled)
    n = len(results)
    print(f"  {label:44s} correct {correct:3d}/{n} ({correct/n:5.1%})  "
          f"wrong {wrong:3d} ({wrong/n:5.1%})  unmatched {unmatched:3d} ({unmatched/n:5.1%})")


def part1_fragment_library():
    print("Part 1: Fragment library")
    print("-" * 60)
    dev = compile_keywords(DEVELOPMENT_KEYWORDS)
    prod = compile_keywords(KEYWORDS)
    print("  (test cases = fragment x each service category its aspect applies to)")
    print(f"  Development dictionary: {len(DEVELOPMENT_KEYWORDS)} keywords")
    print_line("set 1 (development, in-sample)", FRAGMENTS_SET_1, dev)
    print_line("set 2 (held-out)", FRAGMENTS_SET_2, dev)
    print(f"  Production dictionary: {len(KEYWORDS)} keywords")
    print_line("set 1", FRAGMENTS_SET_1, prod)
    print_line("set 2 (in-sample after maintenance)", FRAGMENTS_SET_2, prod)
    print_line("both sets", FRAGMENTS, prod)
    print()


def part2_loaded_observations(cur):
    print("Part 2: Generated reviews as processed by the pipeline")
    print("-" * 60)
    true_aspect = {text: aspect for aspect, _tier, text in FRAGMENTS}
    prod = compile_keywords(KEYWORDS)

    cur.execute("SELECT review_text, service_type FROM RAW_REVIEW")
    n_sentences = 0
    n_invalid = 0
    for review_text, service_type in cur.fetchall():
        allowed = allowed_aspects_for(service_type)
        for sentence in sent_tokenize(review_text):
            n_sentences += 1
            unfiltered = identify_aspect(sentence, prod)
            if unfiltered is not None and unfiltered not in allowed:
                n_invalid += 1
    print(f"  Sentences generated: {n_sentences}")
    print(f"  Kept by the category-aware filter from an aspect their service "
          f"category cannot have: {n_invalid} ({n_invalid/n_sentences:.1%})")

    cur.execute("SELECT sentence, aspect_code FROM TRANSFORMED_OBSERVATIONS")
    rows = cur.fetchall()
    known = [(true_aspect[s], a) for s, a in rows if s in true_aspect]
    correct = sum(1 for t, a in known if t == a)
    print(f"  Observations loaded: {len(rows)}")
    print(f"  Assigned the correct aspect: {correct} ({correct/len(known):.1%})")
    confusions = Counter((t, a) for t, a in known if t != a)
    if confusions:
        print("  Most frequent wrong assignments (true -> assigned):")
        for (t, a), n in confusions.most_common(5):
            print(f"    {t:22s} -> {a:22s} {n}")
    print()


def part3_heldout_confusions():
    print("Part 3: Held-out set, development dictionary - errors by type")
    print("-" * 60)
    _c, _w, _u, results = score(FRAGMENTS_SET_2, compile_keywords(DEVELOPMENT_KEYWORDS))
    print(f"  (counted over {len(results)} fragment x category test cases)")
    missed = Counter(true for true, pred in results if pred is None)
    wrong = Counter((true, pred) for true, pred in results if pred is not None and pred != true)
    print("  Aspects most often unmatched:")
    for aspect, n in missed.most_common(5):
        print(f"    {aspect:22s} {n}")
    print("  Most frequent wrong assignments (true -> assigned):")
    for (t, a), n in wrong.most_common(5):
        print(f"    {t:22s} -> {a:22s} {n}")
    print()


def main():
    conn = sqlite3.connect("warehouse.db")
    cur = conn.cursor()

    print("=" * 60)
    print("ASPECT EXTRACTION ACCURACY")
    print("=" * 60 + "\n")

    part1_fragment_library()
    part2_loaded_observations(cur)
    part3_heldout_confusions()

    conn.close()


if __name__ == "__main__":
    main()
