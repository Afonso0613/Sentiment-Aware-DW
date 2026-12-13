"""
Walkthrough: Ana's investigation of restaurants and bars in the Algarve.

Four queries run in order, each prompted by the previous result:
  Step 1  Algarve by service category (polarity, subjectivity, strength)
  Step 2  Restaurant/Bar by aspect (inconclusive, every aspect too thin)
  Step 3  Restaurant/Bar by property, with the negative emotions and the
          count of positive and negative observations
  Step 4  the two weakest properties by aspect category

Positive and negative observations use VADER's usual cut-offs of +0.05
and -0.05 on the compound score.

Run from the folder containing warehouse.db, after run_pipeline.py.
"""

import sqlite3

STEP1 = """
SELECT s.service_category,
       ROUND(AVG(f.polarity_score),3) AS avg_polarity,
       ROUND(AVG(f.subjectivity_score),3) AS avg_subjectivity,
       ROUND(AVG(f.sentiment_strength),3) AS avg_strength, COUNT(*) AS n
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_LOCATION l ON s.location_key = l.location_key
WHERE l.region = 'Algarve'
GROUP BY s.service_category
ORDER BY avg_polarity DESC
"""

STEP2 = """
SELECT a.aspect_name,
       ROUND(AVG(f.polarity_score),3) AS avg_polarity, COUNT(*) AS n
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_LOCATION l ON s.location_key = l.location_key
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
WHERE l.region = 'Algarve' AND s.service_category = 'Restaurant/Bar'
GROUP BY a.aspect_name
ORDER BY avg_polarity ASC
"""

STEP3 = """
SELECT s.service_name, l.municipality,
       ROUND(AVG(f.polarity_score),3) AS avg_polarity,
       ROUND(AVG(f.subjectivity_score),3) AS avg_subjectivity,
       ROUND(AVG(f.sentiment_strength),3) AS avg_strength,
       ROUND(AVG(f.anger_score),3) AS avg_anger,
       ROUND(AVG(f.sadness_score),3) AS avg_sadness,
       ROUND(AVG(f.disgust_score),3) AS avg_disgust,
       ROUND(AVG(f.fear_score),3) AS avg_fear,
       SUM(f.polarity_score > 0.05) AS positive_obs,
       SUM(f.polarity_score < -0.05) AS negative_obs,
       COUNT(DISTINCT f.review_key) AS reviews, COUNT(*) AS n
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_LOCATION l ON s.location_key = l.location_key
WHERE l.region = 'Algarve' AND s.service_category = 'Restaurant/Bar'
GROUP BY s.service_name, l.municipality
ORDER BY avg_polarity ASC
"""

STEP3_WITHOUT_TWO = """
SELECT ROUND(AVG(f.polarity_score),3), COUNT(*)
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_LOCATION l ON s.location_key = l.location_key
WHERE l.region = 'Algarve' AND s.service_category = 'Restaurant/Bar'
  AND s.service_name NOT IN ('Albufeira Sunset Bar', 'Tavira Riverside Restaurant')
"""

STEP4 = """
SELECT s.service_name, a.aspect_category,
       SUM(f.polarity_score < -0.05) AS negative_obs,
       SUM(f.polarity_score > 0.05) AS positive_obs,
       ROUND(AVG(f.polarity_score),3) AS avg_polarity, COUNT(*) AS n
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
WHERE s.service_name IN ('Albufeira Sunset Bar', 'Tavira Riverside Restaurant')
GROUP BY s.service_name, a.aspect_category
ORDER BY s.service_name, avg_polarity ASC
"""

STEP4_TEXT = """
SELECT s.service_name, a.aspect_name, ROUND(f.polarity_score,3), r.review_text
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
JOIN D_REVIEW r ON f.review_key = r.review_key
WHERE s.service_name IN ('Albufeira Sunset Bar', 'Tavira Riverside Restaurant')
  AND f.polarity_score < -0.05
ORDER BY s.service_name, f.polarity_score
"""


def step1(cur):
    print("Step 1: Algarve by service category")
    print("-" * 60)
    for cat, pol, subj, strength, n in cur.execute(STEP1):
        print(f"  {cat:15s} polarity={pol:.3f}  subjectivity={subj:.3f}  strength={strength:.3f}  n={n}")
    print()


def step2(cur):
    print("Step 2: Restaurant/Bar by aspect (inconclusive)")
    print("-" * 60)
    rows = cur.execute(STEP2).fetchall()
    for aspect, pol, n in rows:
        print(f"  {aspect:22s} polarity={pol:+.3f}  n={n}")
    print(f"  {len(rows)} aspects, largest sample n={max(r[2] for r in rows)}"
          "  <- every aspect too thin to rank")
    print()


def step3(cur):
    print("Step 3: Restaurant/Bar by property")
    print("-" * 60)
    for row in cur.execute(STEP3):
        name, muni, pol, subj, strength, ang, sad, dis, fear, pos, neg, reviews, n = row
        print(f"  {name:28s} ({muni:9s}) polarity={pol:+.3f} subjectivity={subj:.3f} strength={strength:.3f}")
        print(f"  {'':40s} anger={ang:.3f} sadness={sad:.3f} disgust={dis:.3f} fear={fear:.3f}")
        print(f"  {'':40s} positive={pos} negative={neg} of n={n} ({reviews} reviews)")
    pol, n = cur.execute(STEP3_WITHOUT_TWO).fetchone()
    print(f"  Without Albufeira Sunset Bar and Tavira Riverside Restaurant: polarity={pol:.3f}  n={n}")
    print()


def step4(cur):
    print("Step 4: The two weakest properties by aspect category")
    print("-" * 60)
    for name, cat, neg, pos, pol, n in cur.execute(STEP4):
        print(f"  {name:28s} {cat:26s} negative={neg} positive={pos}  polarity={pol:+.3f}  n={n}")
    print("\n  Negative observations and the review text behind them:")
    for name, aspect, pol, text in cur.execute(STEP4_TEXT):
        print(f"  {name:28s} {aspect:22s} {pol:+.3f}")
        print(f"      {text}")
    print()


def main():
    conn = sqlite3.connect("warehouse.db")
    cur = conn.cursor()

    print("=" * 60)
    print("ANA'S WALKTHROUGH - Algarve restaurants and bars")
    print("=" * 60 + "\n")

    step1(cur)
    step2(cur)
    step3(cur)
    step4(cur)

    conn.close()


if __name__ == "__main__":
    main()
