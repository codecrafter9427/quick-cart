"""Single-store serviceability. The client cannot mark itself in range."""

from __future__ import annotations

import math
import uuid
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


def address_is_serviceable(
    db: Session,
    *,
    postal_code: str,
    lat: Decimal | None,
    lng: Decimal | None,
) -> bool:
    from app.models import Address
    from app.services.fulfillment import store_covers

    probe = Address(
        user_id=uuid.UUID(int=0),
        label="probe",
        line1="probe",
        city="probe",
        state="probe",
        postal_code=postal_code,
        lat=lat,
        lng=lng,
        is_default=False,
        is_serviceable=False,
    )
    stores = db.query(Store).filter(Store.is_active.is_(True)).all()
    return any(store_covers(db, store, probe) for store in stores)
