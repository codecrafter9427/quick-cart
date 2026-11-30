"""Customer delivery addresses."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.dependencies import AuthContext, get_auth_context, require_role
from app.errors import http_error
from app.db.session import get_db
from app.models import Address
from app.models.enums import UserRole
from app.schemas.address import AddressCreate, AddressOut, AddressPatch
from app.services.audit import record_audit
from app.services.serviceability import address_is_serviceable

router = APIRouter(prefix="/addresses", tags=["addresses"])


def _out(a: Address) -> AddressOut:
    return AddressOut.model_validate(a, from_attributes=True)


@router.get("", response_model=list[AddressOut])
def list_addresses(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> list[AddressOut]:
    rows = db.query(Address).filter(Address.user_id == auth.user_id).order_by(Address.is_default.desc()).all()
    return [_out(a) for a in rows]


@router.post("", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def create_address(
    body: AddressCreate,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> AddressOut:
    is_first = db.query(Address).filter(Address.user_id == auth.user_id).count() == 0
    addr = Address(
        user_id=auth.user_id,
        label=body.label.strip(),
        line1=body.line1.strip(),
        line2=body.line2.strip() if body.line2 else None,
        city=body.city.strip(),
        state=body.state.strip(),
        postal_code=body.postal_code.strip(),
        lat=body.lat,
        lng=body.lng,
        is_default=is_first,
        is_serviceable=address_is_serviceable(
            db, postal_code=body.postal_code, lat=body.lat, lng=body.lng
        ),
    )
    db.add(addr)
    db.flush()
    record_audit(
        db,
        actor_user_id=auth.user_id,
        action="address.created",
        entity_type="address",
        entity_id=addr.id,
        details={"is_serviceable": addr.is_serviceable, "is_default": addr.is_default},
    )
    db.commit()
    db.refresh(addr)
    return _out(addr)


@router.patch("/{address_id}", response_model=AddressOut)
def patch_address(
    address_id: uuid.UUID,
    body: AddressPatch,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> AddressOut:
    addr = (
        db.query(Address)
        .filter(Address.id == address_id, Address.user_id == auth.user_id)
        .one_or_none()
    )
    if addr is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "address_not_found", "Address not found")

    data = body.model_dump(exclude_unset=True)
    data.pop("is_serviceable", None)
    for field, value in data.items():
        if value is not None and isinstance(value, str):
            value = value.strip()
        setattr(addr, field, value)
    addr.is_serviceable = address_is_serviceable(
        db, postal_code=addr.postal_code, lat=addr.lat, lng=addr.lng
    )
    record_audit(
        db,
        actor_user_id=auth.user_id,
        action="address.updated",
        entity_type="address",
        entity_id=addr.id,
        details={"is_serviceable": addr.is_serviceable},
    )
    db.commit()
    db.refresh(addr)
    return _out(addr)


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> None:
    addr = (
        db.query(Address)
        .filter(Address.id == address_id, Address.user_id == auth.user_id)
        .one_or_none()
    )
    if addr is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "address_not_found", "Address not found")
    was_default = addr.is_default
    db.delete(addr)
    db.flush()
    if was_default:
        other = db.query(Address).filter(Address.user_id == auth.user_id).first()
        if other is not None:
            other.is_default = True
    db.commit()


@router.post("/{address_id}/default", response_model=AddressOut)
def set_default_address(
    address_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> AddressOut:
    addr = (
        db.query(Address)
        .filter(Address.id == address_id, Address.user_id == auth.user_id)
        .one_or_none()
    )
    if addr is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "address_not_found", "Address not found")

    db.query(Address).filter(Address.user_id == auth.user_id).update({Address.is_default: False})
    addr.is_default = True
    record_audit(
        db,
        actor_user_id=auth.user_id,
        action="address.default_set",
        entity_type="address",
        entity_id=addr.id,
    )
    db.commit()
    db.refresh(addr)
    return _out(addr)