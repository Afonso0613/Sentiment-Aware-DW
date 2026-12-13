"""
Walkthrough: Miguel's investigation of seasonal sentiment, centred on
tourist sites and the D_DATE season attribute.

Four queries run in order, each prompted by the previous result:
  Step 1  seasonal polarity across all three service categories
  Step 2  Crowding at tourist sites by season (inconclusive, sample
          too thin)
  Step 3  every tourist site aspect, summer vs rest of year
  Step 4  subjectivity and anger behind the Booking Process summer dip

Run from the folder containing warehouse.db, after run_pipeline.py.
"""

import sqlite3


def step1_seasonal_by_category(cur):
    print("Step 1: Seasonal polarity across all three service categories")
    print("-" * 60)
    cur.execute("""
        SELECT s.service_category, d.season, ROUND(AVG(f.polarity_score),3) AS avg_polarity, COUNT(*) AS n
        FROM F_ASPECT_SENTIMENT_OBSERVATION f
        JOIN D_DATE d ON f.date_key = d.date_key
        JOIN D_SERVICE s ON f.service_key = s.service_key
        GROUP BY s.service_category, d.season
        ORDER BY s.service_category,
            CASE d.season WHEN 'Winter' THEN 1 WHEN 'Spring' THEN 2
                           WHEN 'Summer' THEN 3 WHEN 'Autumn' THEN 4 END
    """)
    for row in cur.fetchall():
        print(f"  {row[0]:15s} {row[1]:8s} polarity={row[2]:.3f}  n={row[3]}")
    print()


def step2_crowding_hypothesis(cur):
    print("Step 2: Crowding hypothesis for Tourist Site (inconclusive)")
    print("-" * 60)
    cur.execute("""
        SELECT d.season, ROUND(AVG(f.polarity_score),3) AS avg_polarity, COUNT(*) AS n
        FROM F_ASPECT_SENTIMENT_OBSERVATION f
        JOIN D_DATE d ON f.date_key = d.date_key
        JOIN D_SERVICE s ON f.service_key = s.service_key
        JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
        WHERE s.service_category = 'Tourist Site' AND a.aspect_name = 'Crowding'
        GROUP BY d.season
        ORDER BY CASE d.season WHEN 'Winter' THEN 1 WHEN 'Spring' THEN 2
                                 WHEN 'Summer' THEN 3 WHEN 'Autumn' THEN 4 END
    """)
    for row in cur.fetchall():
        flag = "  <- sample too thin to act on" if row[2] < 5 else ""
        print(f"  {row[0]:8s} polarity={row[1]:.3f}  n={row[2]}{flag}")
    print()


def step3_all_aspects_summer_gap(cur):
    print("Step 3: Every Tourist Site aspect, summer vs rest of year")
    print("-" * 60)
    cur.execute("""
        SELECT a.aspect_name,
               ROUND(AVG(CASE WHEN d.season='Summer' THEN f.polarity_score END),3) AS summer_polarity,
               COUNT(CASE WHEN d.season='Summer' THEN 1 END) AS summer_n,
               ROUND(AVG(CASE WHEN d.season!='Summer' THEN f.polarity_score END),3) AS other_polarity,
               COUNT(CASE WHEN d.season!='Summer' THEN 1 END) AS other_n
        FROM F_ASPECT_SENTIMENT_OBSERVATION f
        JOIN D_DATE d ON f.date_key = d.date_key
        JOIN D_SERVICE s ON f.service_key = s.service_key
        JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
        WHERE s.service_category = 'Tourist Site'
        GROUP BY a.aspect_name
        HAVING summer_n >= 5 AND other_n >= 10
        ORDER BY (summer_polarity - other_polarity) ASC
    """)
    for row in cur.fetchall():
        gap = round(row[1] - row[3], 3)
        print(f"  {row[0]:22s} summer={row[1]:.3f} (n={row[2]})  "
              f"rest_of_year={row[3]:.3f} (n={row[4]})  gap={gap:+.3f}")
    print()


def step4_subjectivity_and_anger(cur):
    print("Step 4: Subjectivity and anger behind the Booking Process summer dip")
    print("-" * 60)
    cur.execute("""
        SELECT
            CASE WHEN d.season='Summer' THEN 'Summer' ELSE 'Rest of year' END AS period,
            ROUND(AVG(f.polarity_score),3) AS avg_polarity,
            ROUND(AVG(f.subjectivity_score),3) AS avg_subjectivity,
            ROUND(AVG(f.anger_score),3) AS avg_anger, COUNT(*) AS n
        FROM F_ASPECT_SENTIMENT_OBSERVATION f
        JOIN D_DATE d ON f.date_key = d.date_key
        JOIN D_SERVICE s ON f.service_key = s.service_key
        JOIN D_ASPECT a ON f.aspect_key = a.aspect_key
        WHERE s.service_category = 'Tourist Site' AND a.aspect_name = 'Booking Process'
        GROUP BY period
    """)
    for row in cur.fetchall():
        print(f"  {row[0]:14s} polarity={row[1]:.3f}  subjectivity={row[2]:.3f}  "
              f"anger={row[3]:.3f}  n={row[4]}")
    print()


def main():
    conn = sqlite3.connect("warehouse.db")
    cur = conn.cursor()

    print("=" * 60)
    print("MIGUEL'S WALKTHROUGH - Seasonal sentiment at tourist sites")
    print("=" * 60 + "\n")

    step1_seasonal_by_category(cur)
    step2_crowding_hypothesis(cur)
    step3_all_aspects_summer_gap(cur)
    step4_subjectivity_and_anger(cur)

    conn.close()


if __name__ == "__main__":
    main()
