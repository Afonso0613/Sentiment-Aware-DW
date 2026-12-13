"""
Walkthrough: Miguel's national review of which complaints carry anger.

A complaint is an observation with polarity below -0.05, VADER's usual
cut-off for a negative compound score. Five queries run in order, each
prompted by the previous result:
  Step 1  every complaint in the warehouse by aspect category, with
          subjectivity and the four negative emotions
  Step 2  the aspects inside the two angriest categories
  Step 3  the review text behind the Hidden Costs complaints
  Step 4  angry Hidden Costs complaints by year (inconclusive, too thin)
  Step 5  how widely the angry complaints are spread across services

From step 4 on, only complaints with anger_score > 0 are counted, since
step 3 shows that the misread sentences carry no anger.

Run from the folder containing warehouse.db, after run_pipeline.py.
"""

import sqlite3

STEP1 = """
SELECT a.aspect_category, COUNT(*) AS complaints,
       ROUND(AVG(f.polarity_score),3) AS avg_polarity,
       ROUND(AVG(f.subjectivity_score),3) AS avg_subjectivity,
       ROUND(AVG(f.anger_score),3) AS avg_anger,
       ROUND(AVG(f.sadness_score),3) AS avg_sadness,
       ROUND(AVG(f.fear_score),3) AS avg_fear,
       ROUND(AVG(f.disgust_score),3) AS avg_disgust
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
WHERE f.polarity_score < -0.05
GROUP BY a.aspect_category
ORDER BY avg_polarity ASC
"""

STEP2 = """
SELECT a.aspect_category, a.aspect_name, COUNT(*) AS complaints,
       ROUND(AVG(f.polarity_score),3) AS avg_polarity,
       ROUND(AVG(f.subjectivity_score),3) AS avg_subjectivity,
       ROUND(AVG(f.anger_score),3) AS avg_anger
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
WHERE f.polarity_score < -0.05
  AND a.aspect_category IN ('Value and Pricing', 'Staff and Service')
GROUP BY a.aspect_category, a.aspect_name
ORDER BY avg_anger DESC
"""

STEP3 = """
SELECT s.service_name, ROUND(f.polarity_score,3) AS polarity,
       ROUND(f.anger_score,3) AS anger, r.review_text
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
JOIN D_SERVICE s ON f.service_key = s.service_key
JOIN D_REVIEW r ON f.review_key = r.review_key
WHERE f.polarity_score < -0.05 AND a.aspect_name = 'Hidden Costs'
ORDER BY f.anger_score DESC, f.polarity_score ASC
"""

STEP4 = """
SELECT d.year, COUNT(*) AS angry_complaints,
       ROUND(AVG(f.anger_score),3) AS avg_anger
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
JOIN D_DATE d ON f.date_key = d.date_key
WHERE f.polarity_score < -0.05 AND f.anger_score > 0
  AND a.aspect_name = 'Hidden Costs'
GROUP BY d.year
ORDER BY d.year
"""

STEP5 = """
SELECT a.aspect_name, s.service_category,
       COUNT(*) AS angry_complaints,
       COUNT(DISTINCT s.platform_service_id) AS services,
       ROUND(AVG(f.anger_score),3) AS avg_anger
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
JOIN D_SERVICE s ON f.service_key = s.service_key
WHERE f.polarity_score < -0.05 AND f.anger_score > 0
  AND a.aspect_name IN ('Hidden Costs', 'Check-in Experience')
GROUP BY a.aspect_name, s.service_category
ORDER BY a.aspect_name, angry_complaints DESC
"""

STEP5_TOTAL = """
SELECT a.aspect_name, COUNT(*), COUNT(DISTINCT s.platform_service_id),
       COUNT(DISTINCT s.service_subcategory)
FROM F_ASPECT_SENTIMENT_OBSERVATION f
JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
JOIN D_SERVICE s ON f.service_key = s.service_key
WHERE f.polarity_score < -0.05 AND f.anger_score > 0
  AND a.aspect_name IN ('Hidden Costs', 'Check-in Experience')
GROUP BY a.aspect_name
"""


def step1(cur):
    print("Step 1: Every complaint by aspect category")
    print("-" * 60)
    for cat, n, pol, subj, ang, sad, fear, dis in cur.execute(STEP1):
        print(f"  {cat:26s} n={n:3d} polarity={pol:+.3f} subjectivity={subj:.3f} "
              f"anger={ang:.3f} sadness={sad:.3f} fear={fear:.3f} disgust={dis:.3f}")
    print()


def step2(cur):
    print("Step 2: Aspects inside the two angriest categories")
    print("-" * 60)
    for cat, aspect, n, pol, subj, ang in cur.execute(STEP2):
        print(f"  {cat:18s} {aspect:20s} n={n:3d} polarity={pol:+.3f} "
              f"subjectivity={subj:.3f} anger={ang:.3f}")
    print()


def step3(cur):
    print("Step 3: Review text behind the Hidden Costs complaints")
    print("-" * 60)
    rows = cur.execute(STEP3).fetchall()
    for name, pol, ang, text in rows:
        print(f"  {name:30s} polarity={pol:+.3f} anger={ang:.3f}")
        print(f"      {text}")
    angry = [r for r in rows if r[2] > 0]
    print(f"\n  Complaints: {len(rows)}, carrying anger: {len(angry)}, "
          f"no anger: {len(rows) - len(angry)}")
    print(f"  Average anger across all: {sum(r[2] for r in rows) / len(rows):.3f}, "
          f"across those carrying anger: {sum(r[2] for r in angry) / len(angry):.3f}")
    print()


def step4(cur):
    print("Step 4: Angry Hidden Costs complaints by year (inconclusive)")
    print("-" * 60)
    for year, n, ang in cur.execute(STEP4):
        print(f"  {year}  n={n}  anger={ang:.3f}  <- too few per year to read a trend")
    print()


def step5(cur):
    print("Step 5: Spread of the angry complaints across services")
    print("-" * 60)
    for aspect, cat, n, services, ang in cur.execute(STEP5):
        print(f"  {aspect:20s} {cat:15s} complaints={n:2d}  services={services:2d}  anger={ang:.3f}")
    for aspect, n, services, types in cur.execute(STEP5_TOTAL):
        print(f"  {aspect:20s} total: {n} complaints from {services} services "
              f"of {types} service types")
    print()


def main():
    conn = sqlite3.connect("warehouse.db")
    cur = conn.cursor()

    print("=" * 60)
    print("MIGUEL'S WALKTHROUGH - Which complaints carry anger")
    print("=" * 60 + "\n")

    step1(cur)
    step2(cur)
    step3(cur)
    step4(cur)
    step5(cur)

    conn.close()


if __name__ == "__main__":
    main()
