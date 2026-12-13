"""
Loads RAW_ASPECT_KEYWORD, the keyword dictionary used by
transform_reviews.py to assign an aspect to each sentence.

The dictionary was built in two stages:

  DEVELOPMENT_KEYWORDS  built from the vocabulary of fragment set 1
                        (extract_source_fragments.py) and refined using
                        set 1 only. Set 2 was kept aside as a held-out
                        test of how well it generalises.
  MAINTENANCE_*         changes made afterwards from an error analysis
                        on set 2, the way a dictionary is maintained in
                        a running ETL process.

KEYWORDS, the production dictionary loaded into RAW_ASPECT_KEYWORD, is
the development dictionary with the maintenance changes applied.
evaluation_aspect_extraction.py measures both versions.

Generic sentiment words (great, poor, disappointing) are left out
because they say nothing about the aspect. Multi-word phrases
("check-in", "car park") are used where a single word would be too
broad. A keyword may map to two aspects ("queue"); transform_reviews.py
scores it for both and lets the rest of the sentence decide.

ASPECTS_BY_CATEGORY lists which aspects can apply to each service
category; transform_reviews.py uses it as a category-aware filter.

These are ETL lookups only and are not loaded into the warehouse.
"""

import sqlite3

# (keyword, aspect_code)
DEVELOPMENT_KEYWORDS = [
    # LOCATION
    ("location", "LOCATION"),
    ("located", "LOCATION"),
    ("city centre", "LOCATION"),
    ("attractions", "LOCATION"),
    ("central", "LOCATION"),
    ("transport", "LOCATION"),
    ("public transport", "LOCATION"),

    # VIEW
    ("view", "VIEW"),
    ("overlooking", "VIEW"),
    ("terrace", "VIEW"),
    ("courtyard", "VIEW"),
    ("outlook", "VIEW"),

    # ACCESSIBILITY
    ("accessibility", "ACCESSIBILITY"),
    ("accessible", "ACCESSIBILITY"),
    ("wheelchair", "ACCESSIBILITY"),
    ("ramps", "ACCESSIBILITY"),
    ("stairs", "ACCESSIBILITY"),
    ("stroller", "ACCESSIBILITY"),
    ("mobility", "ACCESSIBILITY"),

    # PARKING
    ("parking", "PARKING"),
    ("park", "PARKING"),
    ("car park", "PARKING"),

    # SAFETY
    ("safety", "SAFETY"),
    ("safe", "SAFETY"),
    ("unsafe", "SAFETY"),
    ("police", "SAFETY"),
    ("security", "SAFETY"),
    ("after dark", "SAFETY"),
    ("uneasy", "SAFETY"),

    # CLEANLINESS
    ("cleanliness", "CLEANLINESS"),
    ("clean", "CLEANLINESS"),
    ("dirty", "CLEANLINESS"),
    ("spotless", "CLEANLINESS"),
    ("hygiene", "CLEANLINESS"),
    ("dust", "CLEANLINESS"),
    ("grime", "CLEANLINESS"),
    ("bathroom", "CLEANLINESS"),
    ("housekeeping", "CLEANLINESS"),

    # ROOM_QUALITY
    ("room", "ROOM_QUALITY"),
    ("bed", "ROOM_QUALITY"),
    ("mattress", "ROOM_QUALITY"),
    ("furnished", "ROOM_QUALITY"),
    ("furniture", "ROOM_QUALITY"),
    ("wardrobe", "ROOM_QUALITY"),
    ("comfortable", "ROOM_QUALITY"),
    ("cramped", "ROOM_QUALITY"),

    # NOISE_LEVEL
    ("noise", "NOISE_LEVEL"),
    ("noisy", "NOISE_LEVEL"),
    ("quiet", "NOISE_LEVEL"),
    ("loud", "NOISE_LEVEL"),
    ("traffic", "NOISE_LEVEL"),
    ("nightlife", "NOISE_LEVEL"),

    # PRESERVATION_STATE
    ("preservation", "PRESERVATION_STATE"),
    ("preserved", "PRESERVATION_STATE"),
    ("restoration", "PRESERVATION_STATE"),
    ("disrepair", "PRESERVATION_STATE"),
    ("neglected", "PRESERVATION_STATE"),
    ("medieval", "PRESERVATION_STATE"),
    ("heritage", "PRESERVATION_STATE"),
    ("historic", "PRESERVATION_STATE"),
    ("conservation", "PRESERVATION_STATE"),
    ("structure", "PRESERVATION_STATE"),
    ("visible wear", "PRESERVATION_STATE"),

    # FACILITIES_CONDITION
    ("facilities", "FACILITIES_CONDITION"),
    ("pool", "FACILITIES_CONDITION"),
    ("gym", "FACILITIES_CONDITION"),
    ("lift", "FACILITIES_CONDITION"),
    ("maintenance", "FACILITIES_CONDITION"),
    ("maintained", "FACILITIES_CONDITION"),
    ("broken", "FACILITIES_CONDITION"),
    ("out of order", "FACILITIES_CONDITION"),

    # TEMPERATURE_CONTROL
    ("temperature", "TEMPERATURE_CONTROL"),
    ("air conditioning", "TEMPERATURE_CONTROL"),
    ("heating", "TEMPERATURE_CONTROL"),
    ("ventilation", "TEMPERATURE_CONTROL"),
    ("cool", "TEMPERATURE_CONTROL"),
    ("warm", "TEMPERATURE_CONTROL"),
    ("hot", "TEMPERATURE_CONTROL"),
    ("cold", "TEMPERATURE_CONTROL"),

    # STAFF_QUALITY
    ("staff", "STAFF_QUALITY"),
    ("receptionist", "STAFF_QUALITY"),
    ("rude", "STAFF_QUALITY"),
    ("friendly", "STAFF_QUALITY"),
    ("helpful", "STAFF_QUALITY"),
    ("professional", "STAFF_QUALITY"),
    ("attentive", "STAFF_QUALITY"),
    ("dismissive", "STAFF_QUALITY"),

    # SERVICE_EFFICIENCY
    ("service", "SERVICE_EFFICIENCY"),
    ("slow", "SERVICE_EFFICIENCY"),
    ("prompt", "SERVICE_EFFICIENCY"),
    ("wait", "SERVICE_EFFICIENCY"),
    ("waiting", "SERVICE_EFFICIENCY"),
    ("order", "SERVICE_EFFICIENCY"),
    ("orders", "SERVICE_EFFICIENCY"),
    ("efficient", "SERVICE_EFFICIENCY"),
    ("speed", "SERVICE_EFFICIENCY"),

    # CHECK_IN_EXPERIENCE
    ("check-in", "CHECK_IN_EXPERIENCE"),
    ("check in", "CHECK_IN_EXPERIENCE"),
    ("arrival", "CHECK_IN_EXPERIENCE"),
    ("queue", "CHECK_IN_EXPERIENCE"),
    ("reception", "CHECK_IN_EXPERIENCE"),

    # COMMUNICATION
    ("communication", "COMMUNICATION"),
    ("email", "COMMUNICATION"),
    ("responded", "COMMUNICATION"),
    ("response", "COMMUNICATION"),
    ("messages", "COMMUNICATION"),
    ("confirmed", "COMMUNICATION"),
    ("confirmation", "COMMUNICATION"),

    # FOOD_QUALITY
    ("food", "FOOD_QUALITY"),
    ("meal", "FOOD_QUALITY"),
    ("dish", "FOOD_QUALITY"),
    ("dishes", "FOOD_QUALITY"),
    ("taste", "FOOD_QUALITY"),
    ("overcooked", "FOOD_QUALITY"),
    ("fresh", "FOOD_QUALITY"),
    ("bland", "FOOD_QUALITY"),
    ("flavour", "FOOD_QUALITY"),

    # BREAKFAST_QUALITY
    ("breakfast", "BREAKFAST_QUALITY"),
    ("morning meal", "BREAKFAST_QUALITY"),
    ("buffet", "BREAKFAST_QUALITY"),

    # MENU_VARIETY
    ("menu", "MENU_VARIETY"),
    ("variety", "MENU_VARIETY"),
    ("options", "MENU_VARIETY"),
    ("dietary", "MENU_VARIETY"),
    ("vegetarian", "MENU_VARIETY"),
    ("choice", "MENU_VARIETY"),

    # INFORMATIONAL_VALUE
    ("information", "INFORMATIONAL_VALUE"),
    ("signage", "INFORMATIONAL_VALUE"),
    ("guided", "INFORMATIONAL_VALUE"),
    ("educational", "INFORMATIONAL_VALUE"),
    ("panels", "INFORMATIONAL_VALUE"),
    ("commentary", "INFORMATIONAL_VALUE"),
    ("historical", "INFORMATIONAL_VALUE"),

    # WIFI_CONNECTIVITY
    ("wifi", "WIFI_CONNECTIVITY"),
    ("wi-fi", "WIFI_CONNECTIVITY"),
    ("internet", "WIFI_CONNECTIVITY"),
    ("connection", "WIFI_CONNECTIVITY"),
    ("connectivity", "WIFI_CONNECTIVITY"),
    ("broadband", "WIFI_CONNECTIVITY"),

    # AMENITIES_VARIETY
    ("amenities", "AMENITIES_VARIETY"),
    ("amenity", "AMENITIES_VARIETY"),
    ("spa", "AMENITIES_VARIETY"),
    ("sauna", "AMENITIES_VARIETY"),

    # VALUE_FOR_MONEY
    ("value", "VALUE_FOR_MONEY"),
    ("price", "VALUE_FOR_MONEY"),
    ("worth", "VALUE_FOR_MONEY"),
    ("overpriced", "VALUE_FOR_MONEY"),
    ("affordable", "VALUE_FOR_MONEY"),
    ("expensive", "VALUE_FOR_MONEY"),
    ("cost", "VALUE_FOR_MONEY"),

    # HIDDEN_COSTS
    ("hidden", "HIDDEN_COSTS"),
    ("fees", "HIDDEN_COSTS"),
    ("charges", "HIDDEN_COSTS"),
    ("unexpected", "HIDDEN_COSTS"),
    ("checkout", "HIDDEN_COSTS"),
    ("surcharge", "HIDDEN_COSTS"),
    ("tax", "HIDDEN_COSTS"),

    # BOOKING_PROCESS
    ("booking", "BOOKING_PROCESS"),
    ("reservation", "BOOKING_PROCESS"),
    ("booked", "BOOKING_PROCESS"),
    ("online booking", "BOOKING_PROCESS"),
    ("website", "BOOKING_PROCESS"),

    # OVERALL_EXPERIENCE
    ("overall", "OVERALL_EXPERIENCE"),
    ("experience", "OVERALL_EXPERIENCE"),
    ("trip", "OVERALL_EXPERIENCE"),
    ("recommend", "OVERALL_EXPERIENCE"),
    ("return", "OVERALL_EXPERIENCE"),

    # ATMOSPHERE
    ("atmosphere", "ATMOSPHERE"),
    ("ambience", "ATMOSPHERE"),
    ("vibe", "ATMOSPHERE"),
    ("mood", "ATMOSPHERE"),
    ("welcoming", "ATMOSPHERE"),
    ("character", "ATMOSPHERE"),

    # CROWDING
    ("crowded", "CROWDING"),
    ("crowding", "CROWDING"),
    ("busy", "CROWDING"),
    ("congested", "CROWDING"),
    ("queue", "CROWDING"),
    ("packed", "CROWDING"),
    ("overcrowded", "CROWDING"),
    ("visitor numbers", "CROWDING"),

    # ENTERTAINMENT_OPTIONS
    ("entertainment", "ENTERTAINMENT_OPTIONS"),
    ("live music", "ENTERTAINMENT_OPTIONS"),
    ("activities", "ENTERTAINMENT_OPTIONS"),
    ("events", "ENTERTAINMENT_OPTIONS"),
    ("performance", "ENTERTAINMENT_OPTIONS"),

    # FAMILY_FRIENDLINESS
    ("family", "FAMILY_FRIENDLINESS"),
    ("children", "FAMILY_FRIENDLINESS"),
    ("kids", "FAMILY_FRIENDLINESS"),
    ("child", "FAMILY_FRIENDLINESS"),
    ("family-friendly", "FAMILY_FRIENDLINESS"),

    # DECOR_AND_DESIGN
    ("decor", "DECOR_AND_DESIGN"),
    ("design", "DECOR_AND_DESIGN"),
    ("interior", "DECOR_AND_DESIGN"),
    ("decoration", "DECOR_AND_DESIGN"),
    ("styling", "DECOR_AND_DESIGN"),
    ("aesthetic", "DECOR_AND_DESIGN"),
]

# Maintenance pass (from the error analysis on set 2)
MAINTENANCE_REMOVED = [
    ("cost", "VALUE_FOR_MONEY"),
    ("comfortable", "ROOM_QUALITY"),
    ("helpful", "STAFF_QUALITY"),
    ("security", "SAFETY"),
]

MAINTENANCE_ADDED = [
    # LOCATION
    ("walking distance", "LOCATION"),
    ("sights", "LOCATION"),
    ("journey", "LOCATION"),

    # ACCESSIBILITY
    ("doorways", "ACCESSIBILITY"),

    # PARKING
    ("car", "PARKING"),

    # SAFETY
    ("cctv", "SAFETY"),
    ("unease", "SAFETY"),

    # CLEANLINESS
    ("tidy", "CLEANLINESS"),
    ("tidiness", "CLEANLINESS"),
    ("upkeep", "CLEANLINESS"),

    # NOISE_LEVEL
    ("peaceful", "NOISE_LEVEL"),
    ("sound", "NOISE_LEVEL"),
    ("sound insulation", "NOISE_LEVEL"),

    # PRESERVATION_STATE
    ("weathering", "PRESERVATION_STATE"),
    ("crumbling", "PRESERVATION_STATE"),

    # FACILITIES_CONDITION
    ("equipment", "FACILITIES_CONDITION"),

    # TEMPERATURE_CONTROL
    ("thermostat", "TEMPERATURE_CONTROL"),
    ("climate control", "TEMPERATURE_CONTROL"),

    # STAFF_QUALITY
    ("team", "STAFF_QUALITY"),

    # SERVICE_EFFICIENCY
    ("requests", "SERVICE_EFFICIENCY"),
    ("delays", "SERVICE_EFFICIENCY"),
    ("turnaround", "SERVICE_EFFICIENCY"),
    ("pace", "SERVICE_EFFICIENCY"),

    # COMMUNICATION
    ("enquiries", "COMMUNICATION"),
    ("questions", "COMMUNICATION"),
    ("contact number", "COMMUNICATION"),

    # INFORMATIONAL_VALUE
    ("context", "INFORMATIONAL_VALUE"),
    ("exhibits", "INFORMATIONAL_VALUE"),

    # WIFI_CONNECTIVITY
    ("online", "WIFI_CONNECTIVITY"),
    ("network", "WIFI_CONNECTIVITY"),

    # AMENITIES_VARIETY
    ("extras", "AMENITIES_VARIETY"),
    ("fitness room", "AMENITIES_VARIETY"),

    # VALUE_FOR_MONEY
    ("bargain", "VALUE_FOR_MONEY"),
    ("what we paid", "VALUE_FOR_MONEY"),

    # HIDDEN_COSTS
    ("service charge", "HIDDEN_COSTS"),
    ("final bill", "HIDDEN_COSTS"),
    ("extra charges", "HIDDEN_COSTS"),

    # OVERALL_EXPERIENCE
    ("on the whole", "OVERALL_EXPERIENCE"),

    # ATMOSPHERE
    ("unwelcoming", "ATMOSPHERE"),
    ("lighting", "ATMOSPHERE"),

    # CROWDING
    ("number of people", "CROWDING"),

    # ENTERTAINMENT_OPTIONS
    ("occupied", "ENTERTAINMENT_OPTIONS"),

    # FAMILY_FRIENDLINESS
    ("play area", "FAMILY_FRIENDLINESS"),

    # DECOR_AND_DESIGN
    ("colour scheme", "DECOR_AND_DESIGN"),
    ("visual", "DECOR_AND_DESIGN"),
]

# production dictionary
KEYWORDS = [k for k in DEVELOPMENT_KEYWORDS if k not in MAINTENANCE_REMOVED] + MAINTENANCE_ADDED


# Category-aware filter: the aspects that can apply to each service
# category. transform_reviews.py only considers these when matching a
# sentence, so a review can never receive an aspect its service category
# cannot have (e.g. Breakfast Quality on a tourist site).
ASPECTS_BY_CATEGORY = {
    "Accommodation": [
        "LOCATION", "VIEW", "ACCESSIBILITY", "PARKING", "SAFETY",
        "CLEANLINESS", "ROOM_QUALITY", "NOISE_LEVEL", "FACILITIES_CONDITION", "TEMPERATURE_CONTROL",
        "STAFF_QUALITY", "CHECK_IN_EXPERIENCE", "COMMUNICATION",
        "BREAKFAST_QUALITY", "WIFI_CONNECTIVITY", "AMENITIES_VARIETY",
        "VALUE_FOR_MONEY", "HIDDEN_COSTS", "BOOKING_PROCESS",
        "OVERALL_EXPERIENCE", "ATMOSPHERE", "FAMILY_FRIENDLINESS", "DECOR_AND_DESIGN",
    ],
    "Restaurant/Bar": [
        "LOCATION", "ACCESSIBILITY", "PARKING", "SAFETY",
        "CLEANLINESS", "NOISE_LEVEL",
        "STAFF_QUALITY", "SERVICE_EFFICIENCY", "COMMUNICATION",
        "FOOD_QUALITY", "MENU_VARIETY", "WIFI_CONNECTIVITY",
        "VALUE_FOR_MONEY", "HIDDEN_COSTS", "BOOKING_PROCESS",
        "OVERALL_EXPERIENCE", "ATMOSPHERE", "CROWDING", "ENTERTAINMENT_OPTIONS",
        "FAMILY_FRIENDLINESS", "DECOR_AND_DESIGN",
    ],
    "Tourist Site": [
        "LOCATION", "VIEW", "ACCESSIBILITY", "PARKING", "SAFETY",
        "CLEANLINESS", "PRESERVATION_STATE", "FACILITIES_CONDITION",
        "STAFF_QUALITY", "COMMUNICATION",
        "INFORMATIONAL_VALUE",
        "VALUE_FOR_MONEY", "BOOKING_PROCESS",
        "OVERALL_EXPERIENCE", "ATMOSPHERE", "CROWDING", "ENTERTAINMENT_OPTIONS",
        "FAMILY_FRIENDLINESS", "DECOR_AND_DESIGN",
    ],
}


def main():
    conn = sqlite3.connect("warehouse.db")
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.executemany(
        "INSERT OR IGNORE INTO RAW_ASPECT_KEYWORD (keyword, aspect_code) VALUES (?,?)",
        KEYWORDS,
    )
    conn.commit()

    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM RAW_ASPECT_KEYWORD;")
    print("RAW_ASPECT_KEYWORD rows:", cur.fetchone()[0])

    cur.execute("SELECT aspect_code, COUNT(*) FROM RAW_ASPECT_KEYWORD GROUP BY aspect_code ORDER BY aspect_code;")
    print("\nKeywords per aspect:")
    for code, count in cur.fetchall():
        print(f"  {code:25s} {count}")

    # quick spot check: do core fragment keywords appear as expected?
    test_words = ["cleanliness", "breakfast", "staff", "parking", "wifi", "decor"]
    print("\nSpot checks:")
    for w in test_words:
        cur.execute("SELECT aspect_code FROM RAW_ASPECT_KEYWORD WHERE keyword=?", (w,))
        result = cur.fetchall()
        print(f"  '{w}' -> {[r[0] for r in result]}")

    conn.close()


if __name__ == "__main__":
    main()
