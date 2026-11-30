"""Report totals come from the rows for one store, not from demo constants."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import (
    Address,
    Coupon,
    CouponRedemption,
    DeliveryAssignment,
    DeliveryPartner,
    Inventory,
    Order,
    OrderItem,
    Payment,
    PickSession,
    Product,
    Store,
    User,
)
from app.models.enums import OrderStatus, PaymentStatus


def test_store_report_matches_seeded_rows(client: TestClient, admin_token: str) -> None:
    code = f"R{uuid.uuid4().hex[:6]}".upper()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "customer@demo.quickcart.local").one()
        address = db.query(Address).filter(Address.user_id == user.id).first()
        product = db.query(Product).filter(Product.is_active.is_(True)).first()
        partner = db.query(DeliveryPartner).first()
        coupon = db.query(Coupon).first()
        assert address and product and partner and coupon
        store = Store(
            name="Report store",
            code=code,
            address_text="Report lane",
            lat=Decimal("12.9000000"),
            lng=Decimal("77.6000000"),
            is_active=True,
            is_open=False,
            capacity_orders=10,
            timezone="Asia/Kolkata",
            delivery_eta_minutes=15,
        )
        db.add(store)
        db.flush()
        db.add(Inventory(store_id=store.id, product_id=product.id, quantity_on_hand=1, reorder_level=5, reserved_quantity=0))
        first = Order(
            user_id=user.id,
            store_id=store.id,
            address_id=address.id,
            status=OrderStatus.DELIVERED.value,
            subtotal=Decimal("100.00"),
            discount_amount=Decimal("0"),
            delivery_fee=Decimal("0"),
            tax_amount=Decimal("0"),
            total=Decimal("100.00"),
            placed_at=now - timedelta(days=8),
            order_number=f"RPT{uuid.uuid4().hex[:8]}",
        )
        second = Order(
            user_id=user.id,
            store_id=store.id,
            address_id=address.id,
            status=OrderStatus.DELIVERED.value,
            subtotal=Decimal("50.00"),
            discount_amount=Decimal("0"),
            delivery_fee=Decimal("0"),
            tax_amount=Decimal("0"),
            total=Decimal("50.00"),
            placed_at=now,
            order_number=f"RPT{uuid.uuid4().hex[:8]}",
        )
        cancelled = Order(
            user_id=user.id,
            store_id=store.id,
            address_id=address.id,
            status=OrderStatus.CANCELLED.value,
            subtotal=Decimal("40.00"),
            discount_amount=Decimal("0"),
            delivery_fee=Decimal("0"),
            tax_amount=Decimal("0"),
            total=Decimal("40.00"),
            placed_at=now,
            order_number=f"RPT{uuid.uuid4().hex[:8]}",
        )
        db.add_all([first, second, cancelled])
        db.flush()
        db.add(OrderItem(order_id=first.id, product_id=product.id, product_name=product.name, unit_label="1", unit_price=Decimal("100"), quantity=2, line_total=Decimal("100"), status="picked", fulfilled_quantity=2))
        db.add(Payment(order_id=first.id, method="simulated_online", status=PaymentStatus.CAPTURED.value, amount=Decimal("100.00"), provider="demo_pay", refunded_amount=Decimal("10.00")))
        db.add(Payment(order_id=second.id, method="simulated_online", status=PaymentStatus.CAPTURED.value, amount=Decimal("50.00"), provider="demo_pay", refunded_amount=Decimal("0")))
        db.add(CouponRedemption(coupon_id=coupon.id, user_id=user.id, order_id=first.id))
        db.add(PickSession(order_id=first.id, picker_user_id=user.id, started_at=now - timedelta(seconds=60), packed_at=now, lines_short=0))
        db.add(
            DeliveryAssignment(
                order_id=first.id,
                partner_id=partner.id,
                status="delivered",
                offered_at=now - timedelta(minutes=10),
                completed_at=now - timedelta(minutes=5),
                eta_minutes=15,
            )
        )
        db.commit()
        store_id = str(store.id)

    global_report = client.get("/api/v1/admin/reports", headers={"Authorization": f"Bearer {admin_token}"})
    assert global_report.status_code == 200, global_report.text
    res = client.get(f"/api/v1/admin/reports?store_id={store_id}", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["gmv"] == "150.00"
    assert body["net_revenue"] == "140.00"
    assert body["aov"] == "75.00"
    assert body["order_count"] == 3
    assert body["cancellation_rate"] == 1 / 3
    assert body["refund_rate"] == 0.5
    assert body["repeat_rate"] == 1
    assert body["low_stock_skus"] == 1
    assert body["coupon_redemptions"] == 1
    assert body["deliveries_on_time"] == 1
    assert body["picker_average_seconds"] == 60
    assert body["product_demand"][0]["quantity"] == 2
    assert "not captured" in body["expiry_note"]
    assert len(body["cohorts"]) == 1
    assert body["cohorts"][0]["repeats"] == 1
