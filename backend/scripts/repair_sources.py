from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal
from app.models import PostSource

REPAIRS = {
    "https://www.cloudflare.com/learning/network-layer/what-is-the-internet/": (
        "https://developer.mozilla.org/en-US/docs/Learn_web_development/Howto/Web_mechanics/How_does_the_Internet_work",
        "How does the Internet work?",
        "MDN",
    ),
    "https://science.nasa.gov/earth/earth-atmosphere/why-is-the-sky-blue/": (
        "https://en.wikipedia.org/wiki/Rayleigh_scattering",
        "Rayleigh scattering",
        "Wikipedia",
    ),
    "https://www.britannica.com/science/entropy-physics": (
        "https://en.wikipedia.org/wiki/Entropy",
        "Entropy",
        "Wikipedia",
    ),
    "https://www.feynmanlectures.caltech.edu/I_44.html": (
        "https://en.wikipedia.org/wiki/Second_law_of_thermodynamics",
        "Second law of thermodynamics",
        "Wikipedia",
    ),
    "https://science.nasa.gov/relativity/": (
        "https://en.wikipedia.org/wiki/Theory_of_relativity",
        "Theory of relativity",
        "Wikipedia",
    ),
    "https://www.nasa.gov/gps-and-relativity/": (
        "https://www.gps.gov/",
        "GPS.gov",
        "U.S. Government",
    ),
    "https://www.scientificamerican.com/article/why-do-we-yawn/": (
        "https://www.healthline.com/health/why-do-we-yawn",
        "Why Do We Yawn?",
        "Healthline",
    ),
    "https://www.nature.com/scitable/immunology/": (
        "https://www.nature.com/scitable/topicpage/immunology/",
        "Immunology",
        "Nature Scitable",
    ),
    "https://evolution.berkeley.edu/": (
        "https://en.wikipedia.org/wiki/Evolution",
        "Evolution",
        "Wikipedia",
    ),
    "https://www.learningscientists.org/spacing": (
        "https://www.learningscientists.org/blog/2016/8/25-1",
        "Spacing and Interleaving",
        "The Learning Scientists",
    ),
}

with SessionLocal() as db:
    rows = list(db.scalars(select(PostSource)).all())
    changed = 0
    for source in rows:
        repair = REPAIRS.get(source.url)
        if not repair:
            continue
        source.url, source.title, source.publisher = repair
        source.verification_status = "unverified"
        source.http_status = None
        source.verified_at = None
        source.verification_error = ""
        changed += 1
    db.commit()
    print(f"repaired {changed} sources")
