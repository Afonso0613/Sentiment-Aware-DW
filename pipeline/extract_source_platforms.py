"""
Source data: the five review platforms a review can come from.

Kept in raw source form. Each platform is given a controlled
platform_type when D_PLATFORM is loaded (see load_dim_platform.py).
"""

# (platform_id, platform_name, platform_url, country_scope)
# The comment under each entry is the platform_type it maps to.
PLATFORMS = [
    ("TA", "TripAdvisor", "tripadvisor.com", "Global"),
    # -> Review Website

    ("GR", "Google Reviews", "google.com/reviews", "Global"),
    # -> Review Website

    ("BK", "Booking.com", "booking.com", "Global"),
    # -> Booking Platform

    ("FB", "Facebook Recommendations", "facebook.com", "Global"),
    # -> Social Media

    ("PTG", "Portugal Travel Guide", "portugaltravelguide.pt", "Portugal"),
    # -> Other
]
