"""
Loads D_TRAVEL_SEGMENT from TRANSFORMED_OBSERVATIONS.

  Rule 1: raw trip labels ("Travelled with family") become controlled
          values (Family). Missing values stay NULL; nothing is imputed.
  Rule 2: a travel_segment_code is built from the five attributes,
          e.g. FR_25_34_FEMALE_FAMILY_LEISURE. Missing attributes
          appear as UNKNOWN, so the code is never NULL.
  Rule 3: each distinct code becomes one row with a surrogate key.

make_segment_code and the mapping tables are also imported by
load_dim_review.py to resolve each review's segment.
"""

import sqlite3

# Rule 1: normalise raw trip type labels -> controlled travel_party_type
TRIP_TYPE_MAP = {
    "Travelled solo":         "Solo",
    "Travelled as a couple":  "Couple",
    "Travelled with family":  "Family",
    "Travelled with friends": "Friends",
}

# Rule 1: normalise raw trip purpose -> controlled trip_purpose
TRIP_PURPOSE_MAP = {
    "Leisure":  "Leisure",
    "Business": "Business",
}

# Rule 2: nationality -> short code used in travel_segment_code.
# Nationalities not listed here become UNKNOWN.
NATIONALITY_CODE = {
    "Portugal":        "PT",
    "Spain":           "ES",
    "France":          "FR",
    "Germany":         "DE",
    "United Kingdom":  "UK",
    "Brazil":          "BR",
    "United States":   "US",
    "Italy":           "IT",
    "Netherlands":     "NL",
    "Ireland":         "IE",
}


def make_segment_code(nationality, age_group, gender, travel_party_type, trip_purpose):
    """Generates a stable natural key from the standardised attributes.
    NULL attributes contribute 'UNKNOWN' so the code is always non-null
    and always unique to its combination."""
    parts = [
        NATIONALITY_CODE.get(nationality, "UNKNOWN") if nationality else "UNKNOWN",
        age_group.replace("-", "_") if age_group else "UNKNOWN",
        gender.upper().replace("/", "_").replace(" ", "_") if gender else "UNKNOWN",
        travel_party_type.upper() if travel_party_type else "UNKNOWN",
        trip_purpose.upper() if trip_purpose else "UNKNOWN",
    ]
    return "_".join(parts)


def load_d_travel_segment(conn):
    cur = conn.cursor()

    # Rule 1: collect distinct raw reviewer/trip attribute combinations
    cur.execute("""
        SELECT DISTINCT
            reviewer_nationality,
            reviewer_age_group,
            reviewer_gender,
            trip_type_raw,
            trip_purpose_raw
        FROM TRANSFORMED_OBSERVATIONS
        ORDER BY reviewer_nationality, reviewer_age_group,
                 reviewer_gender, trip_type_raw, trip_purpose_raw
    """)
    raw_segments = cur.fetchall()

    segment_key = 1
    code_to_key = {}
    rows = []

    for (nationality, age_group, gender, trip_type_raw, trip_purpose_raw) in raw_segments:

        # Rule 1: standardise
        travel_party_type = TRIP_TYPE_MAP.get(trip_type_raw) if trip_type_raw else None
        trip_purpose = TRIP_PURPOSE_MAP.get(trip_purpose_raw) if trip_purpose_raw else None

        # Rule 2: generate code
        code = make_segment_code(nationality, age_group, gender,
                                  travel_party_type, trip_purpose)

        # Rule 3: reuse existing key if code already seen
        if code in code_to_key:
            continue

        code_to_key[code] = segment_key
        rows.append((
            segment_key,
            code,
            nationality,
            age_group,
            gender,
            travel_party_type,
            trip_purpose,
        ))
        segment_key += 1

    conn.executemany(
        """INSERT INTO D_TRAVEL_SEGMENT
           (travel_segment_key, travel_segment_code, nationality,
            age_group, gender, travel_party_type, trip_purpose)
           VALUES (?,?,?,?,?,?,?)""",
        rows,
    )
    conn.commit()
    return len(rows), code_to_key


def main():
    conn = sqlite3.connect("warehouse.db")
    conn.execute("PRAGMA foreign_keys = ON;")

    n, code_to_key = load_d_travel_segment(conn)
    print(f"D_TRAVEL_SEGMENT loaded: {n} rows.")

    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM D_TRAVEL_SEGMENT WHERE travel_party_type IS NULL")
    print("Rows with null travel_party_type:", cur.fetchone()[0])

    cur.execute("SELECT COUNT(*) FROM D_TRAVEL_SEGMENT")
    total = cur.fetchone()[0]
    print("Total segment combinations:", total)

    # check the code format on one known combination
    cur.execute("""SELECT travel_segment_code, nationality, age_group, gender,
                          travel_party_type, trip_purpose
                   FROM D_TRAVEL_SEGMENT
                   WHERE nationality IS NOT NULL AND age_group IS NOT NULL
                     AND gender IS NOT NULL AND travel_party_type IS NOT NULL
                     AND trip_purpose IS NOT NULL
                   ORDER BY travel_segment_code LIMIT 1""")
    row = cur.fetchone()
    print(f"\nExample fully known segment: {row[1:]} -> {row[0]}")
    print("Code pattern: NATIONALITY_AGE_GENDER_PARTY_PURPOSE (e.g. FR_25_34_FEMALE_FAMILY_LEISURE)")

    # spot check a few codes
    cur.execute("SELECT travel_segment_key, travel_segment_code, nationality, travel_party_type FROM D_TRAVEL_SEGMENT LIMIT 5")
    print("\nSample rows:")
    for row in cur.fetchall():
        print(f"  {row}")

    conn.close()


if __name__ == "__main__":
    main()
