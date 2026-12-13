"""
Loads D_SERVICE from TRANSFORMED_OBSERVATIONS. SCD Type 2.

  Rule 1: service_type is mapped to service_category and
          service_subcategory; star_rating is kept only for
          accommodation; raw price labels become Low, Medium, High or
          Luxury.
  Rule 2: municipality_name is resolved to location_key in D_LOCATION.
  Rule 3: each distinct (star_rating, price_tier) combination of a
          service becomes one version, ordered by the first date it was
          observed. Earlier versions close the day before the next one
          starts (is_current = 0); the latest stays open with
          valid_to = '9999-12-31'. The fact loader uses these windows
          to pick the version valid on each review date.
  Rule 4: service_key surrogate key is generated.

Only the services in SCD2_CHANGES end up with more than one version.
"""

import sqlite3
from datetime import date, timedelta

SCD2_OPEN = "9999-12-31"

# Rule 1: raw service_type -> (service_category, service_subcategory)
SERVICE_CATEGORY_MAP = {
    # Accommodation
    "Hotel":          ("Accommodation", "Hotel"),
    "Boutique Hotel": ("Accommodation", "Boutique Hotel"),
    "Guesthouse":     ("Accommodation", "Guesthouse"),
    "Hostel":         ("Accommodation", "Hostel"),
    "Inn":            ("Accommodation", "Inn"),
    "Resort":         ("Accommodation", "Resort"),
    # Restaurant/Bar
    "Restaurant":     ("Restaurant/Bar", "Restaurant"),
    "Bar":            ("Restaurant/Bar", "Bar"),
    # Tourist Site
    "Historical Monument": ("Tourist Site", "Historical Monument"),
    "Cultural Attraction": ("Tourist Site", "Cultural Attraction"),
    "Religious Site":      ("Tourist Site", "Religious Site"),
    "Nature Reserve":      ("Tourist Site", "Nature Reserve"),
}

# Rule 1: validate star_rating (only meaningful for Accommodation)
def validate_star_rating(star_rating, service_category):
    if service_category != "Accommodation":
        return None
    if star_rating is None:
        return None
    try:
        val = int(star_rating)
        return val if 1 <= val <= 5 else None
    except (TypeError, ValueError):
        return None

# Rule 1: standardise price_tier from raw label to controlled values
PRICE_TIER_MAP = {
    "budget":    "Low",
    "mid-range": "Medium",
    "premium":   "High",
    "luxury":    "Luxury",
}

def standardise_price_tier(raw):
    if raw is None:
        return None
    return PRICE_TIER_MAP.get(raw.lower().strip())


def load_d_service(conn):
    cur = conn.cursor()

    # Rule 2: build municipality -> location_key lookup from D_LOCATION
    cur.execute("SELECT municipality, location_key FROM D_LOCATION")
    location_lookup = {row[0]: row[1] for row in cur.fetchall()}

    # one row per distinct (service, star_rating, price_tier) combination
    cur.execute("""
        SELECT
            service_source_id,
            service_name,
            service_type,
            municipality_name,
            star_rating_official,
            price_tier_raw,
            MIN(captured_at) AS first_seen
        FROM TRANSFORMED_OBSERVATIONS
        GROUP BY service_source_id, service_name, service_type,
                 municipality_name, star_rating_official, price_tier_raw
        ORDER BY service_source_id, first_seen
    """)
    raw_rows = cur.fetchall()

    # group versions per service, already in chronological order
    from collections import OrderedDict
    versions_by_service = OrderedDict()
    for row in raw_rows:
        service_source_id = row[0]
        versions_by_service.setdefault(service_source_id, []).append(row)

    rows = []
    service_key = 1

    for service_source_id, versions in versions_by_service.items():
        n_versions = len(versions)

        for i, (svc_id, service_name, service_type, municipality_name,
                star_rating_official, price_tier_raw, first_seen) in enumerate(versions):

            # Rule 1: classify
            category_pair = SERVICE_CATEGORY_MAP.get(service_type)
            if category_pair is None:
                raise ValueError(f"Unmapped service_type: '{service_type}'")
            service_category, service_subcategory = category_pair

            star_rating = validate_star_rating(star_rating_official, service_category)
            price_tier = standardise_price_tier(price_tier_raw)

            # Rule 2: resolve location
            location_key = location_lookup.get(municipality_name)
            if location_key is None:
                raise ValueError(f"Municipality not found in D_LOCATION: '{municipality_name}'")

            # Rule 3: close earlier versions the day before the next one
            valid_from = first_seen[:10]

            if i < n_versions - 1:
                next_first_seen = versions[i + 1][6][:10]
                next_valid_from = date.fromisoformat(next_first_seen)
                valid_to = (next_valid_from - timedelta(days=1)).isoformat()
                is_current = 0
            else:
                valid_to = SCD2_OPEN
                is_current = 1

            # Rule 4: load
            rows.append((
                service_key,
                svc_id,
                location_key,
                service_name,
                service_category,
                service_subcategory,
                star_rating,
                price_tier,
                is_current,
                valid_from,
                valid_to,
            ))
            service_key += 1

    conn.executemany(
        """INSERT INTO D_SERVICE (
               service_key, platform_service_id, location_key, service_name,
               service_category, service_subcategory, star_rating, price_tier,
               is_current, valid_from, valid_to
           ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        rows,
    )
    conn.commit()
    return len(rows)


def main():
    conn = sqlite3.connect("warehouse.db")
    conn.execute("PRAGMA foreign_keys = ON;")

    n = load_d_service(conn)
    print(f"D_SERVICE loaded: {n} rows.")

    cur = conn.cursor()

    cur.execute("SELECT service_category, COUNT(*) FROM D_SERVICE GROUP BY service_category")
    print("\nRows per service_category:", cur.fetchall())

    cur.execute("SELECT COUNT(*) FROM D_SERVICE WHERE is_current = 1")
    print("Current rows (is_current=1):", cur.fetchone()[0])

    cur.execute("SELECT COUNT(*) FROM D_SERVICE WHERE valid_to = '9999-12-31'")
    print("Open-ended rows (valid_to=9999-12-31):", cur.fetchone()[0])

    cur.execute("""
        SELECT platform_service_id, COUNT(*) AS n_versions
        FROM D_SERVICE GROUP BY platform_service_id HAVING n_versions > 1
    """)
    multi = cur.fetchall()
    print("Services with more than one version:", multi or "none")

    # verify FK integrity: every service references a real location_key
    cur.execute("""
        SELECT COUNT(*) FROM D_SERVICE s
        LEFT JOIN D_LOCATION l ON s.location_key = l.location_key
        WHERE l.location_key IS NULL
    """)
    orphan_fks = cur.fetchone()[0]
    print("Services with invalid location_key:", orphan_fks or "none")

    # detailed view of the three SCD2-flagged services
    print("\nSCD2 version detail for SVC_002, SVC_015, SVC_033:")
    cur.execute("""
        SELECT platform_service_id, star_rating, price_tier, valid_from, valid_to, is_current
        FROM D_SERVICE WHERE platform_service_id IN ('SVC_002','SVC_015','SVC_033')
        ORDER BY platform_service_id, valid_from
    """)
    for row in cur.fetchall():
        print(f"  {row}")

    conn.close()


if __name__ == "__main__":
    main()
