"""
Transformation step: splits each RAW_REVIEW text into sentences,
assigns an aspect to each sentence and derives its sentiment measures.
Output goes to the staging table TRANSFORMED_OBSERVATIONS, which every
load_dim_* and load_fact_* script reads from.

Sentence splitting: NLTK sent_tokenize.

Aspect assignment: sentence and keywords are split into words and
reduced to their stems (Porter stemmer), so "park", "parked" and
"parking" match each other but "spa" does not match "spacious".
Keywords are matched as whole words, longest phrases first, and a
word already claimed by a phrase cannot count again ("car park" does
not also count as "park"). Each aspect scores the number of words its
keywords matched; the highest score wins and a tie goes to the aspect
mentioned first in the sentence, then to the alphabetically first
aspect_code. A keyword shared by two aspects scores for both, so the
rest of the sentence decides. A category-aware filter only lets the
matcher consider aspects that can apply to the review's service
category (ASPECTS_BY_CATEGORY in transform_aspect_keywords.py), so a
restaurant review can never receive Breakfast Quality. Keywords of
excluded aspects are ignored entirely. Sentences with no match are dropped,
as are sentences with polarity and subjectivity both 0 (purely
factual statements with no evaluative content).

Measures per sentence:
  polarity_score      VADER compound score, [-1, 1]
  subjectivity_score  TextBlob subjectivity, [0, 1]
  emotion scores      NRC Emotion Lexicon frequencies for the eight
                      Plutchik emotions, clamped to [0, 1]
  sentiment_strength  |polarity| x subjectivity
  model_confidence    always NULL (neither VADER nor TextBlob gives one)

Emotion fallback: when VADER rates a sentence negative (< -0.1) but NRC
finds none of the four negative emotions, a small supplementary
lexicon of domain words NRC does not cover is checked instead. It
never overrides an existing NRC result. A sentence with no emotion
words in either source keeps 0.0 for all eight emotions.

is_edit: 0 for the earliest capture in a thread, 1 for later ones.
"""

import sqlite3
import re
from collections import defaultdict

import nltk
nltk.download("punkt_tab", quiet=True)
from nltk.tokenize import sent_tokenize
from nltk.stem import PorterStemmer

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from textblob import TextBlob
from nrclex import NRCLex

from transform_aspect_keywords import ASPECTS_BY_CATEGORY
from load_dim_service import SERVICE_CATEGORY_MAP

VADER = SentimentIntensityAnalyzer()
STEMMER = PorterStemmer()


# ---- helpers --------------------------------------------------------

def derive_polarity(text):
    return round(VADER.polarity_scores(text)["compound"], 4)


def derive_subjectivity(text):
    return round(TextBlob(text).sentiment.subjectivity, 4)


def derive_emotions(text, polarity):
    emotions = ["joy", "trust", "fear", "surprise",
                "sadness", "disgust", "anger", "anticipation"]
    nrc = NRCLex()
    nrc.load_raw_text(text)
    raw = nrc.affect_frequencies
    # NRCLex normalises by word count, but stacked emotion words can
    # push a value above 1.0, so scores are clamped to the fact table's
    # [0, 1] range.
    scores = {e: min(round(raw.get(e, 0.0), 4), 1.0) for e in emotions}

    # Fallback for negative sentences where NRC found no negative
    # emotion. Only the four negative emotions are checked, because NRC
    # sometimes tags a positive emotion (e.g. anticipation) on a
    # negative sentence, which would otherwise block the fallback.
    negative_emotions = ["sadness", "disgust", "anger", "fear"]
    if all(scores[e] == 0.0 for e in negative_emotions) and polarity < -0.1:
        supplement = apply_supplementary_emotion_lexicon(text)
        if supplement:
            scores.update(supplement)

    return scores


# Supplementary negative-emotion lexicon: domain words that NRC does
# not recognise (e.g. "failed", "poor", "deceptive"). Weights are kept
# low (0.1-0.5) because this only adds partial signal.
SUPPLEMENTARY_NEGATIVE_EMOTION_KEYWORDS = {
    "failed":      [("anger", 0.3), ("sadness", 0.2)],
    "poor":        [("disgust", 0.3)],
    "stained":     [("disgust", 0.4)],
    "undercooked": [("disgust", 0.4)],
    "lacking":     [("sadness", 0.2)],
    "frustrating": [("anger", 0.5)],
    "struggled":   [("sadness", 0.2), ("fear", 0.1)],
    "deceptive":   [("anger", 0.5), ("disgust", 0.3)],
    "repetitive":  [("sadness", 0.2)],
    "confusing":   [("fear", 0.2), ("sadness", 0.1)],
    "unusable":    [("anger", 0.3), ("disgust", 0.2)],
}


def apply_supplementary_emotion_lexicon(text):
    """Word-boundary match against SUPPLEMENTARY_NEGATIVE_EMOTION_KEYWORDS.
    Returns a dict of emotion scores if any keyword matched, else None."""
    lower = text.lower()
    found = {}
    for word, emotion_pairs in SUPPLEMENTARY_NEGATIVE_EMOTION_KEYWORDS.items():
        if re.search(r"\b" + re.escape(word) + r"\b", lower):
            for emotion, weight in emotion_pairs:
                found[emotion] = max(found.get(emotion, 0.0), weight)
    return found if found else None


def derive_sentiment_strength(polarity, subjectivity):
    return round(abs(polarity) * subjectivity, 4)


def stem_words(text):
    """Lowercase word stems; hyphens split words ("check-in" -> check, in)."""
    return [STEMMER.stem(w) for w in re.findall(r"[a-z]+", text.lower())]


def compile_keywords(keyword_pairs):
    """Stems each keyword, groups keywords that share a stem (a keyword
    can map to more than one aspect) and orders them longest first."""
    grouped = defaultdict(set)
    for keyword, aspect_code in keyword_pairs:
        grouped[tuple(stem_words(keyword))].add(aspect_code)
    return sorted(((stems, sorted(aspects)) for stems, aspects in grouped.items()),
                  key=lambda r: (-len(r[0]), r[0]))


def load_keywords(conn):
    """Reads RAW_ASPECT_KEYWORD and returns it compiled for matching."""
    cur = conn.cursor()
    cur.execute("SELECT keyword, aspect_code FROM RAW_ASPECT_KEYWORD")
    return compile_keywords(cur.fetchall())


def allowed_aspects_for(service_type):
    """Aspects that can apply to a raw service_type (category-aware filter)."""
    category, _subcategory = SERVICE_CATEGORY_MAP[service_type]
    return set(ASPECTS_BY_CATEGORY[category])


def identify_aspect(sentence, compiled_keywords, allowed_aspects=None):
    """Returns the aspect_code that best matches the sentence, or None
    if no keyword matches (see module docstring for the scoring).
    With allowed_aspects, only those aspects are considered."""
    words = stem_words(sentence)
    claimed = [False] * len(words)
    score = defaultdict(int)
    first_mention = {}
    for stems, aspect_codes in compiled_keywords:
        if allowed_aspects is not None:
            aspect_codes = [a for a in aspect_codes if a in allowed_aspects]
            if not aspect_codes:
                continue
        n = len(stems)
        for i in range(len(words) - n + 1):
            if tuple(words[i:i + n]) == stems and not any(claimed[i:i + n]):
                for j in range(i, i + n):
                    claimed[j] = True
                for aspect_code in aspect_codes:
                    score[aspect_code] += n
                    first_mention[aspect_code] = min(first_mention.get(aspect_code, i), i)
    if not score:
        return None
    best = max(score.values())
    candidates = [a for a, s in score.items() if s == best]
    return min(candidates, key=lambda a: (first_mention[a], a))


def create_staging_table(conn):
    conn.executescript("""
        DROP TABLE IF EXISTS TRANSFORMED_OBSERVATIONS;
        CREATE TABLE TRANSFORMED_OBSERVATIONS (
            obs_id              INTEGER PRIMARY KEY,
            raw_capture_id       TEXT NOT NULL,
            raw_thread_id        TEXT NOT NULL,
            captured_at           TEXT NOT NULL,
            is_edit              INTEGER NOT NULL,  -- 1 if not earliest capture in thread
            platform_id          TEXT NOT NULL,
            platform_name         TEXT NOT NULL,
            platform_url          TEXT,
            service_source_id    TEXT NOT NULL,
            service_name          TEXT NOT NULL,
            service_type           TEXT NOT NULL,
            municipality_name     TEXT,
            star_rating_official  REAL,
            price_tier_raw        TEXT,
            review_group_id       TEXT NOT NULL,
            review_text            TEXT NOT NULL,
            star_rating_reviewer  REAL,
            language_raw            TEXT,
            reviewer_nationality  TEXT,
            reviewer_age_group     TEXT,
            reviewer_gender         TEXT,
            trip_type_raw            TEXT,
            trip_purpose_raw       TEXT,
            sentence               TEXT NOT NULL,
            aspect_code             TEXT NOT NULL,
            polarity_score          REAL NOT NULL,
            subjectivity_score      REAL NOT NULL,
            joy_score               REAL NOT NULL,
            trust_score             REAL NOT NULL,
            fear_score              REAL NOT NULL,
            surprise_score          REAL NOT NULL,
            sadness_score           REAL NOT NULL,
            disgust_score           REAL NOT NULL,
            anger_score             REAL NOT NULL,
            anticipation_score      REAL NOT NULL,
            sentiment_strength      REAL NOT NULL,
            model_confidence        REAL          -- always NULL (VADER/TextBlob produce none)
        );
    """)


def transform(conn, keyword_pairs):
    cur = conn.cursor()

    # is_edit: any capture later than the earliest one in its thread
    cur.execute("""
        SELECT raw_capture_id,
               captured_at != MIN(captured_at) OVER (PARTITION BY raw_thread_id
                                                      ORDER BY captured_at
                                                      ROWS BETWEEN UNBOUNDED PRECEDING
                                                               AND UNBOUNDED FOLLOWING)
               AS is_edit
        FROM RAW_REVIEW
    """)
    is_edit_map = {row[0]: int(row[1]) for row in cur.fetchall()}

    # review_group_id is taken directly from raw_thread_id

    cur.execute("SELECT * FROM RAW_REVIEW")
    raw_rows = cur.fetchall()
    col_names = [d[0] for d in cur.description]
    col = {name: idx for idx, name in enumerate(col_names)}

    obs_id = 1
    observations = []
    unmatched_sentences = 0
    filtered_by_category = 0  # sentences the filter kept from an invalid aspect
    total_sentences = 0

    for row in raw_rows:
        capture_id = row[col["raw_capture_id"]]
        thread_id = row[col["raw_thread_id"]]
        captured_at = row[col["captured_at"]]
        review_text = row[col["review_text"]]
        is_edit = is_edit_map[capture_id]
        allowed = allowed_aspects_for(row[col["service_type"]])

        sentences = sent_tokenize(review_text)
        total_sentences += len(sentences)

        for sentence in sentences:
            aspect_code = identify_aspect(sentence, keyword_pairs, allowed)
            unfiltered = identify_aspect(sentence, keyword_pairs)
            if unfiltered is not None and unfiltered not in allowed:
                filtered_by_category += 1
            if aspect_code is None:
                unmatched_sentences += 1
                continue

            polarity = derive_polarity(sentence)
            subjectivity = derive_subjectivity(sentence)

            # drop purely factual sentences ("Breakfast is served at 7am")
            if polarity == 0.0 and subjectivity == 0.0:
                unmatched_sentences += 1
                continue

            emotions = derive_emotions(sentence, polarity)
            strength = derive_sentiment_strength(polarity, subjectivity)

            observations.append((
                obs_id,
                capture_id,
                thread_id,
                captured_at,
                is_edit,
                row[col["platform_id"]],
                row[col["platform_name"]],
                row[col["platform_url"]],
                row[col["service_source_id"]],
                row[col["service_name"]],
                row[col["service_type"]],
                row[col["municipality_name"]],
                row[col["star_rating_official"]],
                row[col["price_tier_raw"]],
                thread_id,           # review_group_id = raw_thread_id
                review_text,
                row[col["star_rating_reviewer"]],
                row[col["language_raw"]],
                row[col["reviewer_nationality"]],
                row[col["reviewer_age_group"]],
                row[col["reviewer_gender"]],
                row[col["trip_type_raw"]],
                row[col["trip_purpose_raw"]],
                sentence,
                aspect_code,
                polarity,
                subjectivity,
                emotions["joy"],
                emotions["trust"],
                emotions["fear"],
                emotions["surprise"],
                emotions["sadness"],
                emotions["disgust"],
                emotions["anger"],
                emotions["anticipation"],
                strength,
                None,                # model_confidence always NULL
            ))
            obs_id += 1

    conn.executemany("""
        INSERT INTO TRANSFORMED_OBSERVATIONS VALUES
        (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, observations)
    conn.commit()

    return len(observations), total_sentences, unmatched_sentences, filtered_by_category


def main():
    conn = sqlite3.connect("warehouse.db")
    conn.execute("PRAGMA foreign_keys = ON;")

    print("Creating staging table...")
    create_staging_table(conn)

    print("Loading keyword dictionary...")
    keyword_pairs = load_keywords(conn)
    print(f"  {len(keyword_pairs)} distinct keyword stems loaded "
          f"(keywords sharing a stem, e.g. 'order' and 'orders', are merged).")

    print("Running transformation...")
    n_obs, n_sent, n_unmatched, n_filtered = transform(conn, keyword_pairs)

    print(f"\nTransformation complete.")
    print(f"  Total sentences processed : {n_sent}")
    print(f"  Sentences matched (observations): {n_obs}")
    print(f"  Sentences unmatched (dropped)   : {n_unmatched}")
    print(f"  Kept from a category-invalid aspect by the filter: {n_filtered}")
    print(f"  Match rate: {n_obs/n_sent:.1%}")

    cur = conn.cursor()
    cur.execute("SELECT aspect_code, COUNT(*) FROM TRANSFORMED_OBSERVATIONS GROUP BY aspect_code ORDER BY COUNT(*) DESC LIMIT 10")
    print("\nTop 10 aspects by observation count:")
    for row in cur.fetchall():
        print(f"  {row[0]:25s} {row[1]}")

    cur.execute("""
        SELECT AVG(polarity_score), AVG(subjectivity_score), AVG(sentiment_strength)
        FROM TRANSFORMED_OBSERVATIONS
    """)
    avg = cur.fetchone()
    print(f"\nMean polarity   : {avg[0]:.4f}")
    print(f"Mean subjectivity: {avg[1]:.4f}")
    print(f"Mean strength   : {avg[2]:.4f}")

    # spot check: one observation in full
    cur.execute("SELECT sentence, aspect_code, polarity_score, subjectivity_score, joy_score, anger_score, sentiment_strength FROM TRANSFORMED_OBSERVATIONS LIMIT 1")
    row = cur.fetchone()
    print(f"\nSample observation:")
    print(f"  Sentence    : {row[0]}")
    print(f"  Aspect      : {row[1]}")
    print(f"  Polarity    : {row[2]}")
    print(f"  Subjectivity: {row[3]}")
    print(f"  Joy         : {row[4]}")
    print(f"  Anger       : {row[5]}")
    print(f"  Strength    : {row[6]}")

    conn.close()


if __name__ == "__main__":
    main()
