"""Single-store serviceability. The client cannot mark itself in range."""

from __future__ import annotations

import math
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Store

SERVICE_RADIUS_KM = 8.0


def _haversine_km(lat1: Decimal, lng1: Decimal, lat2: Decimal, lng2: Decimal) -> float:
    radius = 6371.0
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    d_phi = math.radians(float(lat2) - float(lat1))
    d_lng = math.radians(float(lng2) - float(lng1))
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lng / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def _postal_codes(store: Store) -> set[str]:
    raw = store.service_postal_codes or ""
    return {part.strip() for part in raw.split(",") if part.strip()}


def address_is_serviceable(
    db: Session,
    *,
    postal_code: str,
    lat: Decimal | None,
    lng: Decimal | None,
) -> bool:
    store = db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.code).first()
    if store is None:
        return False
    if postal_code.strip() in _postal_codes(store):
        return True
    if lat is not None and lng is not None:
        return _haversine_km(lat, lng, store.lat, store.lng) <= SERVICE_RADIUS_KM
    return False
