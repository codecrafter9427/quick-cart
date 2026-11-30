"""Idempotent QuickCart 2.0 demo data: second store, permissions, store manager."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Inventory, RolePermission, Store, StoreServiceArea, User, UserStoreAccess
from app.models.enums import UserRole
from app.security import hash_password
from app.services.access import ROLE_PERMISSIONS

HSR_CODE = "QC-HSR"
MANAGER_EMAIL = "manager@demo.quickcart.local"
PICKER_EMAIL = "picker@demo.quickcart.local"
DEMO_PASSWORD = "demo-password"


def ensure_platform(db: Session) -> None:
    kor = db.query(Store).filter(Store.code == "QC-KOR").one_or_none()
    if kor is None:
        return
    kor.is_open = True
    if not kor.timezone:
        kor.timezone = "Asia/Kolkata"
    if not kor.capacity_orders:
        kor.capacity_orders = 500

    hsr = db.query(Store).filter(Store.code == HSR_CODE).one_or_none()
    if hsr is None:
        hsr = Store(
            name="QuickCart HSR",
            code=HSR_CODE,
            address_text="27th Main, HSR Layout, Bengaluru 560068",
            lat=Decimal("12.9121000"),
            lng=Decimal("77.6446000"),
            is_active=True,
            is_open=True,
            capacity_orders=500,
            timezone="Asia/Kolkata",
            delivery_eta_minutes=18,
            service_postal_codes="560068",
        )
        db.add(hsr)
        db.flush()

    for store, codes in ((kor, ("560034", "560102")), (hsr, ("560068",))):
        for code in codes:
            exists = (
                db.query(StoreServiceArea.id)
                .filter(StoreServiceArea.store_id == store.id, StoreServiceArea.postal_code == code)
                .first()
            )
            if exists is None:
                db.add(StoreServiceArea(store_id=store.id, postal_code=code))

    source_rows = db.query(Inventory).filter(Inventory.store_id == kor.id).all()
    for row in source_rows:
        dest = (
            db.query(Inventory)
            .filter(Inventory.store_id == hsr.id, Inventory.product_id == row.product_id)
            .one_or_none()
        )
        if dest is None:
            db.add(
                Inventory(
                    store_id=hsr.id,
                    product_id=row.product_id,
                    quantity_on_hand=40,
                    reorder_level=row.reorder_level,
                    reserved_quantity=0,
                )
            )

    now = datetime.now(timezone.utc)
    for role, permissions in ROLE_PERMISSIONS.items():
        for permission in permissions:
            exists = (
                db.query(RolePermission.id)
                .filter(RolePermission.role == role, RolePermission.permission == permission)
                .first()
            )
            if exists is None:
                db.add(RolePermission(role=role, permission=permission, created_at=now, updated_at=now))

    manager = db.query(User).filter(User.email == MANAGER_EMAIL).one_or_none()
    if manager is None:
        manager = User(
            email=MANAGER_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="Meera Iyer",
            role=UserRole.STORE_MANAGER.value,
            is_active=True,
        )
        db.add(manager)
        db.flush()
    access = (
        db.query(UserStoreAccess.id)
        .filter(UserStoreAccess.user_id == manager.id, UserStoreAccess.store_id == kor.id)
        .first()
    )
    if access is None:
        db.add(UserStoreAccess(user_id=manager.id, store_id=kor.id))

    picker = db.query(User).filter(User.email == PICKER_EMAIL).one_or_none()
    if picker is None:
        picker = User(
            email=PICKER_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="Ravi Menon",
            role=UserRole.PICKER.value,
            is_active=True,
        )
        db.add(picker)
        db.flush()
    picker_access = (
        db.query(UserStoreAccess.id)
        .filter(UserStoreAccess.user_id == picker.id, UserStoreAccess.store_id == kor.id)
        .first()
    )
    if picker_access is None:
        db.add(UserStoreAccess(user_id=picker.id, store_id=kor.id))
    db.commit()


def store_by_code(db: Session, code: str) -> Store | None:
    return db.query(Store).filter(Store.code == code).one_or_none()
