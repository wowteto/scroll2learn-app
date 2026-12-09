"""Versioned legal acceptance metadata. Not legal advice."""

from __future__ import annotations

from datetime import datetime, timezone

PRIVACY_VERSION = "2026-12-09"
TERMS_VERSION = "2026-12-09"
REFUND_VERSION = "2026-12-09"


def acceptance_payload() -> dict:
    return {
        "privacy": PRIVACY_VERSION,
        "terms": TERMS_VERSION,
        "refund": REFUND_VERSION,
        "accepted_at": datetime.now(timezone.utc).isoformat(),
    }
