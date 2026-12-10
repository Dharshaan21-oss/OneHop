"""Transparent, rule-based, content-based scoring (v2). This is NOT machine learning.

How a score is made: every signal has a weight. A signal only counts if BOTH sides have information (the user gave a
preference AND the destination has the data), so missing data never punishes or rewards a destination.
    score = 100 * (points earned) / (points that could be earned for this user)
then small adjustments for the user's history. Hard constraints remove a destination entirely and say why.

To replace this with a trained model later, keep `rank(...)` (inputs: Prefs, Facts list, History; output: list of Scored)
and swap the implementation in `get_recommender()` (service.py). Nothing else in the app has to change.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

ALGORITHM_VERSION = "content-based-v2"
WEIGHTS = {"category": 25, "style": 10, "activities": 10, "budget": 20, "season": 10, "duration": 10, "popularity": 5, "rating": 5}
PERSONAL = ("category", "style", "activities", "budget", "season", "duration")
BUDGET_HARD_CAP = 1.5          # strict mode: typical cost above 1.5x your per-person budget removes the destination
MIN_PERSONAL_SCORE = 20.0      # below this (with real preferences) a destination is dropped as "not a match"
HISTORY_SAVED_BONUS, HISTORY_PAST_BONUS, HISTORY_VISITED_FACTOR = 5.0, 3.0, 0.6

STYLE_CATEGORIES = {
    "adventure": {"adventure", "mountains"}, "relaxation": {"beaches", "nature"}, "food": {"food", "cities"},
    "historical": {"historical"}, "nightlife": {"nightlife", "cities"}, "nature": {"nature", "mountains"},
    "beaches": {"beaches"}, "mountains": {"mountains"},
}
STYLE_KEYWORDS = {
    "adventure": ("trek", "rafting", "safari", "diving", "surf", "hike", "paraglid", "skiing"),
    "relaxation": ("relax", "spa", "backwater", "serene", "peaceful", "calm"),
    "food": ("cuisine", "seafood", "street food", "cafe", "dining"),
    "historical": ("fort", "heritage", "palace", "temple", "history", "colonial"),
    "nightlife": ("nightlife", "club", "party", "bars"),
    "nature": ("forest", "wildlife", "hills", "tea", "lake", "waterfall", "valley"),
}
MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


@dataclass
class Prefs:
    categories: list[str] = field(default_factory=list)
    styles: list[str] = field(default_factory=list)
    activities: list[str] = field(default_factory=list)
    budget_total: float | None = None
    travellers: int = 1
    start: date | None = None
    end: date | None = None
    country: str | None = None
    min_rating: float | None = None
    strict_budget: bool = True

    @property
    def per_person(self) -> float | None:
        return self.budget_total / max(1, self.travellers) if self.budget_total is not None else None

    @property
    def days(self) -> int | None:
        return (self.end - self.start).days + 1 if self.start and self.end else None

    @property
    def months(self) -> set[int]:
        if not self.start:
            return set()
        end = self.end or self.start
        return {(self.start + timedelta(days=i)).month for i in range(min(366, (end - self.start).days + 1))}


@dataclass
class Facts:
    id: str
    name: str
    category: str
    country: str
    text: str                       # lower-cased name + description
    budget: Decimal | None          # typical cost per person (editorial estimate)
    popularity: float
    rating: float | None
    min_days: int | None = None
    max_days: int | None = None
    best_months: list[int] | None = None
    tags: list[str] | None = None


@dataclass
class History:
    saved_categories: set[str] = field(default_factory=set)
    past_categories: set[str] = field(default_factory=set)
    visited_ids: set[str] = field(default_factory=set)   # destinations of finished trips
    planned_ids: set[str] = field(default_factory=set)   # destinations of upcoming/ongoing trips


@dataclass
class Scored:
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    breakdown: dict[str, float] = field(default_factory=dict)   # points earned per signal (out of WEIGHTS)
    excluded: str | None = None
    personalised: bool = False


def _rupees(x: float | Decimal) -> str:
    return f"₹{int(x):,}"


def score_destination(f: Facts, p: Prefs, h: History) -> Scored:
    out = Scored()
    # ---------- hard constraints
    if p.country and f.country.lower() != p.country.lower():
        out.excluded = f"it is not in {p.country}"
        return out
    if p.min_rating is not None and f.rating is not None and f.rating < p.min_rating:
        out.excluded = f"its rating ({f.rating}) is below your minimum ({p.min_rating})"
        return out
    pp = p.per_person
    if p.strict_budget and pp is not None and f.budget is not None and float(f.budget) > pp * BUDGET_HARD_CAP:
        out.excluded = f"it typically costs {_rupees(f.budget)} per person, well above your {_rupees(pp)} per person"
        return out

    earned = avail = 0.0

    def add(name: str, got: float) -> None:
        nonlocal earned, avail
        avail += WEIGHTS[name]
        earned += got
        out.breakdown[name] = round(got, 2)

    cats = {c.lower() for c in p.categories}
    if cats:
        hit = f.category.lower() in cats
        add("category", WEIGHTS["category"] if hit else 0)
        if hit:
            out.reasons.append(f"it matches your interest in {f.category.lower()}")

    if p.styles:
        hits = [s for s in p.styles if f.category.lower() in STYLE_CATEGORIES.get(s.lower(), set())
                or any(k in f.text for k in STYLE_KEYWORDS.get(s.lower(), ())) or any(s.lower() in t.lower() for t in (f.tags or []))]
        add("style", WEIGHTS["style"] * len(hits) / len(p.styles))
        if hits:
            out.reasons.append(f"it suits your {', '.join(h_.lower() for h_ in hits)} travel style")

    if p.activities and f.tags:
        hits = [a for a in p.activities if any(a.lower() in t.lower() or t.lower() in a.lower() for t in f.tags)]
        add("activities", WEIGHTS["activities"] * len(hits) / len(p.activities))
        if hits:
            out.reasons.append(f"you can enjoy {', '.join(hits)} there")

    if pp is not None and f.budget is not None:
        if float(f.budget) <= pp:
            add("budget", WEIGHTS["budget"])
            out.reasons.append(f"it fits your {_rupees(pp)} per-person budget (typically {_rupees(f.budget)})")
        else:
            over = (float(f.budget) - pp) / pp if pp > 0 else 1.0
            add("budget", WEIGHTS["budget"] * max(0.0, 1 - over))
            out.warnings.append(f"it typically costs {_rupees(f.budget)} per person, above your {_rupees(pp)}")

    if p.months and f.best_months:
        good = p.months & set(f.best_months)
        add("season", WEIGHTS["season"] if good else 0)
        if good:
            out.reasons.append(f"{', '.join(MONTHS[m] for m in sorted(good)[:2])} is a good time to visit")
        else:
            out.warnings.append("your travel dates are outside its best months")

    days = p.days
    if days and f.min_days and f.max_days:
        if f.min_days <= days <= f.max_days:
            add("duration", WEIGHTS["duration"])
            out.reasons.append(f"it suits a {days}-day trip")
        elif days < f.min_days:
            add("duration", WEIGHTS["duration"] * max(0.0, days / f.min_days))
            out.warnings.append(f"it usually needs {f.min_days}+ days and you have {days}")
        else:
            add("duration", WEIGHTS["duration"] * max(0.0, 1 - (days - f.max_days) / f.max_days))
            out.warnings.append(f"{days} days is longer than the usual {f.max_days}")

    add("popularity", WEIGHTS["popularity"] * f.popularity / 100)
    if f.popularity >= 85:
        out.reasons.append("it is very popular with travellers")
    if f.rating is not None:
        add("rating", WEIGHTS["rating"] * f.rating / 5)

    out.personalised = any(k in out.breakdown for k in PERSONAL)
    score = 100.0 * earned / avail if avail else 0.0

    # ---------- history
    if f.category.lower() in h.saved_categories:
        score += HISTORY_SAVED_BONUS
        out.reasons.append("it is similar to places you saved")
    if f.category.lower() in h.past_categories:
        score += HISTORY_PAST_BONUS
        out.reasons.append("it matches the kind of trips you have taken")
    if f.id in h.visited_ids or f.id in h.planned_ids:
        score *= HISTORY_VISITED_FACTOR
        out.warnings.append("you already travelled there" if f.id in h.visited_ids else "you already have a trip planned there")
    out.score = round(min(score, 100.0), 2)
    if not out.personalised:
        out.reasons.insert(0, "no preferences were given, so this is ranked by popularity")
    elif out.score < MIN_PERSONAL_SCORE:
        out.excluded = "it is not a strong match for your preferences"
    return out


def rank(facts: list[Facts], p: Prefs, h: History) -> list[tuple[Facts, Scored]]:
    scored = [(f, score_destination(f, p, h)) for f in facts]
    scored.sort(key=lambda x: (x[1].excluded is not None, -x[1].score, x[0].name))
    return scored


def explain(reasons: list[str], warnings: list[str] | None = None) -> str:
    note = f" Note: {warnings[0]}." if warnings else ""
    if not reasons:
        return "Not a strong match for your current preferences." + note
    if len(reasons) == 1:
        body = reasons[0]
    else:
        body = ", ".join(reasons[:-1]) + " and " + reasons[-1]
    return "Recommended because " + body + "." + note
