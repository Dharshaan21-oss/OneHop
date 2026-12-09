"""Idempotent seed of sample destinations.  Run:  python -m scripts.seed_destinations

* Existing slugs are skipped, never overwritten, so it is safe to run repeatedly.
* average_rating is left NULL on purpose: we have no verified review data, so we do not invent ratings.
* estimated_budget (per person, INR) and popularity_score are EDITORIAL estimates for demo ranking, not measured data.
* Coordinates are real city/area centres. Only the image URLs we already used in the frontend are included.
"""
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database.compat import destination_metadata_available
from app.database.connection import SessionLocal
from app.database.models import Destination

U = "https://images.unsplash.com/{}?auto=format&fit=crop&w=900&q=70"
# slug, name, city, state/region, country, category, description, budget_inr, popularity, lat, lng, image
D = [
    ("goa", "Goa", None, "Goa", "India", "Beaches", "Sunny beaches, Portuguese forts, seafood shacks and a lively nightlife scene.", 18000, 98, 15.2993, 74.1240, "photo-1512343879784-a960bf40e7f2"),
    ("manali", "Manali", "Manali", "Himachal Pradesh", "India", "Mountains", "Snowy passes, Beas river camps and Himalayan adventure sports such as paragliding and trekking.", 22000, 91, 32.2396, 77.1887, "photo-1626621341517-bbf3d9990a23"),
    ("kerala", "Kerala", None, "Kerala", "India", "Nature", "Backwater houseboats, tea hills and peaceful Ayurvedic retreats.", 26000, 93, 9.9312, 76.2673, "photo-1602216056096-3b40cc0c9944"),
    ("munnar", "Munnar", "Munnar", "Kerala", "India", "Nature", "Rolling tea plantations, misty hills and quiet valley viewpoints.", 15000, 85, 10.0889, 77.0595, None),
    ("ooty", "Ooty", "Ooty", "Tamil Nadu", "India", "Nature", "Hill station with lakes, forests, tea gardens and a heritage toy train.", 12000, 80, 11.4102, 76.6950, None),
    ("kodaikanal", "Kodaikanal", "Kodaikanal", "Tamil Nadu", "India", "Nature", "Misty lake town with waterfalls, pine forests and easy hiking trails.", 11000, 76, 10.2381, 77.4892, None),
    ("jaipur", "Jaipur", "Jaipur", "Rajasthan", "India", "Historical", "The Pink City: palaces, forts, heritage bazaars and Rajasthani cuisine.", 14000, 88, 26.9124, 75.7873, None),
    ("pondicherry", "Pondicherry", "Puducherry", "Puducherry", "India", "Beaches", "French-colonial streets, seaside promenade, cafes and calm beaches.", 13000, 79, 11.9416, 79.8083, None),
    ("rishikesh", "Rishikesh", "Rishikesh", "Uttarakhand", "India", "Adventure", "White-water rafting, bungee, Ganga yoga retreats and riverside cafes.", 12000, 84, 30.0869, 78.2676, None),
    ("hampi", "Hampi", "Hampi", "Karnataka", "India", "Historical", "Ruined temples and boulder landscapes of the Vijayanagara empire.", 10000, 70, 15.3350, 76.4600, None),
    ("bali", "Bali", None, "Bali", "Indonesia", "Beaches", "Rice terraces, surf beaches and temples set in tropical jungle.", 65000, 96, -8.4095, 115.1889, "photo-1537996194471-e657df975ab4"),
    ("tokyo", "Tokyo", "Tokyo", "Kanto", "Japan", "Cities", "Neon districts, sushi counters, quiet shrines and superb public transit.", 120000, 95, 35.6762, 139.6503, "photo-1540959733332-eab4deabeeaf"),
    ("switzerland", "Switzerland", "Interlaken", "Bern", "Switzerland", "Mountains", "Alpine trains, lakeside towns and some of the best hiking in Europe.", 180000, 90, 46.6863, 7.8632, "photo-1530122037265-a5f1f91d3b99"),
    ("paris", "Paris", "Paris", "Ile-de-France", "France", "Cities", "Museums, cafes, riverside walks and iconic landmarks.", 130000, 94, 48.8566, 2.3522, None),
    ("bangkok", "Bangkok", "Bangkok", "Bangkok", "Thailand", "Food", "Legendary street food, night markets, temples and rooftop bars.", 70000, 89, 13.7563, 100.5018, None),
]


# slug -> (min_days, max_days, best_months, tags). EDITORIAL ESTIMATES for demo ranking, not verified travel data.
# Only written when the optional columns exist (migration 0002); existing rows are backfilled, never overwritten.
META = {
    "goa": (3, 7, [11, 12, 1, 2, 3], ["beaches", "nightlife", "seafood", "water sports", "forts"]),
    "manali": (4, 8, [3, 4, 5, 6, 10, 12], ["trekking", "snow", "paragliding", "adventure", "mountains"]),
    "kerala": (5, 9, [9, 10, 11, 12, 1, 2, 3], ["backwaters", "houseboat", "ayurveda", "nature", "tea"]),
    "munnar": (2, 5, [9, 10, 11, 12, 1, 2, 3, 4], ["tea plantations", "hiking", "nature", "viewpoints"]),
    "ooty": (2, 5, [3, 4, 5, 6, 9, 10, 11], ["tea gardens", "toy train", "lakes", "nature"]),
    "kodaikanal": (2, 4, [3, 4, 5, 6, 9, 10], ["lake", "hiking", "waterfalls", "nature"]),
    "jaipur": (2, 4, [10, 11, 12, 1, 2, 3], ["forts", "palaces", "heritage", "shopping", "food"]),
    "pondicherry": (2, 4, [10, 11, 12, 1, 2, 3], ["cafes", "french quarter", "beaches", "yoga", "food"]),
    "rishikesh": (3, 6, [9, 10, 11, 2, 3, 4], ["rafting", "yoga", "bungee", "adventure", "spiritual"]),
    "hampi": (2, 4, [10, 11, 12, 1, 2], ["ruins", "temples", "bouldering", "heritage", "history"]),
    "bali": (5, 10, [4, 5, 6, 7, 8, 9], ["surfing", "temples", "rice terraces", "beaches", "diving"]),
    "tokyo": (5, 10, [3, 4, 5, 10, 11], ["food", "museums", "shopping", "nightlife", "temples"]),
    "switzerland": (5, 10, [6, 7, 8, 9, 12, 1, 2], ["hiking", "skiing", "trains", "lakes", "mountains"]),
    "paris": (4, 7, [4, 5, 6, 9, 10], ["museums", "food", "art", "cafes", "landmarks"]),
    "bangkok": (3, 6, [11, 12, 1, 2], ["street food", "night markets", "temples", "nightlife", "food"]),
}


def backfill_metadata(db: Session) -> int:
    if not destination_metadata_available():
        return 0
    n = 0
    for slug, (lo, hi, months, tags) in META.items():
        n += db.execute(text("UPDATE destinations SET recommended_min_days=:lo, recommended_max_days=:hi, best_months=:m, tags=:t "
                             "WHERE slug=:s AND recommended_min_days IS NULL AND recommended_max_days IS NULL AND best_months IS NULL AND tags IS NULL"),
                        {"lo": lo, "hi": hi, "m": months, "t": tags, "s": slug}).rowcount
    db.commit()
    return n


def seed(db: Session) -> int:
    existing = set(db.scalars(select(Destination.slug)))
    added = 0
    for slug, name, city, region, country, cat, desc, budget, pop, lat, lng, img in D:
        if slug in existing:
            continue
        db.add(Destination(slug=slug, name=name, city=city, state_region=region, country=country, category=cat, description=desc,
                           image_url=U.format(img) if img else None, average_rating=None, estimated_budget=budget,
                           popularity_score=pop, latitude=lat, longitude=lng))
        added += 1
    db.commit()
    backfill_metadata(db)
    return added


if __name__ == "__main__":
    with SessionLocal() as session:
        print(f"Inserted {seed(session)} new destinations ({len(D)} in seed list).")
