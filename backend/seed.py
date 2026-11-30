"""Idempotent demo seed for QuickCart M1."""

from __future__ import annotations

import logging
import re
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import SessionLocal
from app.models import (
    Address,
    AuditLog,
    Brand,
    Cart,
    CartItem,
    Category,
    Coupon,
    CustomerProfile,
    DeliveryAssignment,
    DeliveryPartner,
    DeliveryTrackingEvent,
    Inventory,
    Notification,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductImage,
    Store,
    User,
)
from app.models.enums import (
    CouponDiscountType,
    DeliveryAssignmentStatus,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    UserRole,
)
from app.security import hash_password
from app.services.audit import record_audit

logger = logging.getLogger(__name__)
DEMO_PASSWORD = "demo-password"
ADMIN_EMAIL = "admin@demo.quickcart.local"

CATEGORY_SPECS = [
    ("Grocery", "grocery"),
    ("Fruits & Vegetables", "fruits-vegetables"),
    ("Dairy & Bakery", "dairy-bakery"),
    ("Snacks", "snacks"),
    ("Beverages", "beverages"),
    ("Personal Care", "personal-care"),
    ("Household", "household"),
    ("Packaged Food", "packaged-food"),
]

BRAND_NAMES = [
    "FreshFarm",
    "DailyDairy",
    "GoldenGrain",
    "PureDrop",
    "HomeBright",
    "NutriBite",
    "SpiceRoute",
    "GreenLeaf",
    "SwiftMart",
    "UrbanBasket",
]

# (name, unit, mrp, price, trending, category_slug)
PRODUCT_TEMPLATES: list[tuple[str, str, float, float, bool, str]] = [
    ("Basmati Rice", "1 kg", 220, 199, False, "grocery"),
    ("Toor Dal", "1 kg", 180, 165, False, "grocery"),
    ("Sunflower Oil", "1 L", 190, 175, True, "grocery"),
    ("Wheat Flour", "1 kg", 55, 52, False, "grocery"),
    ("Sugar", "1 kg", 48, 45, False, "grocery"),
    ("Salt Iodized", "1 kg", 28, 25, False, "grocery"),
    ("Turmeric Powder", "200 g", 65, 58, False, "grocery"),
    ("Red Chilli Powder", "200 g", 72, 65, False, "grocery"),
    ("Tomato", "500 g", 35, 32, True, "fruits-vegetables"),
    ("Onion", "1 kg", 40, 38, False, "fruits-vegetables"),
    ("Potato", "1 kg", 38, 35, False, "fruits-vegetables"),
    ("Banana", "1 dozen", 60, 55, True, "fruits-vegetables"),
    ("Apple Shimla", "1 kg", 180, 165, True, "fruits-vegetables"),
    ("Mango Alphonso", "1 kg", 350, 320, True, "fruits-vegetables"),
    ("Capsicum", "500 g", 70, 65, False, "fruits-vegetables"),
    ("Carrot", "500 g", 45, 42, False, "fruits-vegetables"),
    ("Spinach", "250 g", 30, 28, True, "fruits-vegetables"),
    ("Broccoli", "250 g", 85, 78, False, "fruits-vegetables"),
    ("Milk Toned", "1 L", 58, 55, True, "dairy-bakery"),
    ("Curd", "400 g", 42, 40, False, "dairy-bakery"),
    ("Paneer", "200 g", 95, 89, True, "dairy-bakery"),
    ("Butter", "100 g", 58, 55, False, "dairy-bakery"),
    ("Brown Bread", "400 g", 45, 42, True, "dairy-bakery"),
    ("Eggs", "6 pcs", 48, 45, False, "dairy-bakery"),
    ("Cheese Slice", "200 g", 120, 110, False, "dairy-bakery"),
    ("Banana Chips", "150 g", 55, 49, True, "snacks"),
    ("Potato Chips", "52 g", 20, 18, True, "snacks"),
    ("Mixed Namkeen", "200 g", 65, 59, False, "snacks"),
    ("Chocolate Bar", "40 g", 45, 40, True, "snacks"),
    ("Biscuits Cream", "200 g", 38, 35, False, "snacks"),
    ("Instant Noodles", "70 g", 14, 12, False, "snacks"),
    ("Popcorn", "100 g", 35, 32, False, "snacks"),
    ("Energy Bar", "50 g", 55, 50, True, "snacks"),
    ("Cola", "750 ml", 40, 38, True, "beverages"),
    ("Orange Juice", "1 L", 110, 99, False, "beverages"),
    ("Green Tea", "25 bags", 145, 135, False, "beverages"),
    ("Coffee Instant", "50 g", 185, 175, True, "beverages"),
    ("Coconut Water", "200 ml", 35, 32, False, "beverages"),
    ("Mineral Water", "1 L", 20, 18, False, "beverages"),
    ("Herbal Drink", "250 ml", 45, 42, False, "beverages"),
    ("Shampoo", "340 ml", 299, 249, True, "personal-care"),
    ("Toothpaste", "150 g", 95, 85, False, "personal-care"),
    ("Soap Bar", "125 g", 45, 40, False, "personal-care"),
    ("Face Wash", "100 ml", 199, 179, True, "personal-care"),
    ("Hand Sanitizer", "100 ml", 85, 75, False, "personal-care"),
    ("Detergent Powder", "1 kg", 220, 199, False, "household"),
    ("Dish Wash Gel", "500 ml", 99, 89, False, "household"),
    ("Floor Cleaner", "1 L", 185, 165, True, "household"),
    ("Toilet Cleaner", "500 ml", 95, 85, False, "household"),
    ("Tissue Roll", "4 pcs", 120, 109, False, "household"),
    ("Garbage Bags", "30 pcs", 149, 135, False, "household"),
    ("Pasta Penne", "500 g", 95, 89, False, "packaged-food"),
    ("Tomato Ketchup", "500 g", 120, 110, True, "packaged-food"),
    ("Peanut Butter", "340 g", 245, 225, False, "packaged-food"),
    ("Cornflakes", "475 g", 210, 195, True, "packaged-food"),
    ("Oats Rolled", "1 kg", 199, 185, False, "packaged-food"),
    ("Honey", "500 g", 285, 265, True, "packaged-food"),
    ("Pickle Mixed", "400 g", 145, 135, False, "packaged-food"),
]


def _slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "item"


def ensure_m3_demo_order(session: Session) -> None:
    """Idempotent: one packed order without assignment for M3 assign demos."""
    packed = (
        session.query(Order)
        .filter(Order.status == OrderStatus.PACKED.value)
        .one_or_none()
    )
    if packed is not None:
        return

    customer = session.query(User).filter(User.email == "customer@demo.quickcart.local").one_or_none()
    store = session.query(Store).filter(Store.is_active.is_(True)).first()
    if customer is None or store is None:
        return

    addr = (
        session.query(Address)
        .filter(Address.user_id == customer.id, Address.is_default.is_(True))
        .first()
    )
    if addr is None:
        return

    products = session.query(Product).filter(Product.is_active.is_(True)).limit(3).all()
    if len(products) < 2:
        return

    now = datetime.now(timezone.utc)
    subtotal = products[0].price * 2 + products[1].price
    delivery_fee = Decimal("29")
    tax = (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))
    total = (subtotal + delivery_fee + tax).quantize(Decimal("0.01"))
    order = Order(
        user_id=customer.id,
        store_id=store.id,
        address_id=addr.id,
        status=OrderStatus.PACKED.value,
        subtotal=subtotal,
        discount_amount=Decimal("0"),
        delivery_fee=delivery_fee,
        tax_amount=tax,
        total=total,
        delivery_instructions="M3 demo packed order — assign via admin",
        placed_at=now - timedelta(hours=2),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            product_id=products[0].id,
            product_name=products[0].name,
            unit_label=products[0].unit_label,
            unit_price=products[0].price,
            quantity=2,
            line_total=products[0].price * 2,
        )
    )
    session.add(
        OrderItem(
            order_id=order.id,
            product_id=products[1].id,
            product_name=products[1].name,
            unit_label=products[1].unit_label,
            unit_price=products[1].price,
            quantity=1,
            line_total=products[1].price,
        )
    )
    session.add(
        Payment(
            order_id=order.id,
            method=PaymentMethod.COD.value,
            status=PaymentStatus.PENDING.value,
            amount=total,
            provider="demo_pay",
        )
    )
    session.commit()
    logger.info("M3 demo packed order ensured (id=%s)", order.id)


def seed(session: Session) -> None:
    settings = get_settings()
    existing = session.query(User).filter(User.email == ADMIN_EMAIL).one_or_none()
    if existing is not None:
        logger.info("Seed skipped — admin user already exists (%s)", ADMIN_EMAIL)
        ensure_m3_demo_order(session)
        return

    pw_hash = hash_password(DEMO_PASSWORD)
    now = datetime.now(timezone.utc)

    admin = User(
        email=ADMIN_EMAIL,
        password_hash=pw_hash,
        display_name="QuickCart Admin",
        phone="+919800011111",
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    customers = [
        User(
            email="customer@demo.quickcart.local",
            password_hash=pw_hash,
            display_name="Asha Kumar",
            phone="+919876543210",
            role=UserRole.CUSTOMER.value,
            is_active=True,
        ),
        User(
            email="customer2@demo.quickcart.local",
            password_hash=pw_hash,
            display_name="Ravi Menon",
            phone="+919876543211",
            role=UserRole.CUSTOMER.value,
            is_active=True,
        ),
    ]
    partners_users = [
        User(
            email="rider@demo.quickcart.local",
            password_hash=pw_hash,
            display_name="Kiran Rider",
            phone="+919800022222",
            role=UserRole.DELIVERY_PARTNER.value,
            is_active=True,
        ),
        User(
            email="rider2@demo.quickcart.local",
            password_hash=pw_hash,
            display_name="Meera Rider",
            phone="+919800033333",
            role=UserRole.DELIVERY_PARTNER.value,
            is_active=True,
        ),
        User(
            email="rider3@demo.quickcart.local",
            password_hash=pw_hash,
            display_name="Suresh Rider",
            phone="+919800044444",
            role=UserRole.DELIVERY_PARTNER.value,
            is_active=True,
        ),
    ]
    session.add(admin)
    session.add_all(customers + partners_users)
    session.flush()

    for cust in customers:
        session.add(CustomerProfile(user_id=cust.id, preferred_language="en"))

    partner_rows = [
        DeliveryPartner(user_id=u.id, vehicle_type="bike", is_available=True, rating=Decimal("4.85"))
        for u in partners_users
    ]
    partner_rows[1].vehicle_type = "scooter"
    partner_rows[2].vehicle_type = "ev-bike"
    session.add_all(partner_rows)

    store = Store(
        name="QuickCart Koramangala",
        code="QC-KOR",
        address_text="80 Feet Rd, Koramangala 4th Block, Bengaluru 560034",
        lat=Decimal("12.9351920"),
        lng=Decimal("77.6244800"),
        is_active=True,
        delivery_eta_minutes=15,
        service_postal_codes="560034,560102",
    )
    session.add(store)
    session.flush()

    categories: list[Category] = []
    for i, (name, slug) in enumerate(CATEGORY_SPECS):
        categories.append(
            Category(name=name, slug=slug, sort_order=i, is_active=True),
        )
    session.add_all(categories)
    session.flush()

    brands: list[Brand] = []
    for name in BRAND_NAMES:
        brands.append(Brand(name=name, slug=_slugify(name)))
    session.add_all(brands)
    session.flush()

    categories_by_slug = {c.slug: c for c in categories}
    products: list[Product] = []
    for idx, (name, unit, mrp_f, price_f, trending, cat_slug) in enumerate(PRODUCT_TEMPLATES):
        cat = categories_by_slug[cat_slug]
        brand = brands[idx % len(brands)]
        mrp = Decimal(str(mrp_f))
        price = Decimal(str(price_f))
        discount = Decimal("0")
        if mrp > 0:
            discount = ((mrp - price) / mrp * Decimal("100")).quantize(Decimal("0.01"))
        slug = f"{_slugify(name)}-{idx + 1}"
        products.append(
            Product(
                category_id=cat.id,
                brand_id=brand.id,
                name=name,
                slug=slug,
                description=f"Demo listing for {name} ({unit}) at QuickCart Koramangala.",
                unit_label=unit,
                mrp=mrp,
                price=price,
                discount_percent=discount,
                is_active=True,
                is_trending=trending,
                image_url=f"https://picsum.photos/seed/qc-{slug}/400/400",
            )
        )
    session.add_all(products)
    session.flush()

    for p in products[:6]:
        session.add(
            ProductImage(
                product_id=p.id,
                url=f"https://picsum.photos/seed/qc-extra-{p.slug}/400/400",
                sort_order=1,
            )
        )

    inventories: list[Inventory] = []
    for i, p in enumerate(products):
        qty = 120 - (i % 15) * 3
        if i % 11 == 0:
            qty = 4
        inventories.append(
            Inventory(
                store_id=store.id,
                product_id=p.id,
                quantity_on_hand=qty,
                reorder_level=10,
                reserved_quantity=0 if qty > 8 else 2,
            )
        )
    session.add_all(inventories)

    coupons = [
        Coupon(
            code="WELCOME50",
            description="Flat ₹50 off first order (demo)",
            discount_type=CouponDiscountType.FIXED.value,
            discount_value=Decimal("50"),
            min_order_amount=Decimal("299"),
            max_discount=None,
            starts_at=now - timedelta(days=30),
            ends_at=now + timedelta(days=180),
            is_active=True,
            usage_limit=1000,
        ),
        Coupon(
            code="SAVE20",
            description="20% off up to ₹100 (demo)",
            discount_type=CouponDiscountType.PERCENT.value,
            discount_value=Decimal("20"),
            min_order_amount=Decimal("499"),
            max_discount=Decimal("100"),
            starts_at=now - timedelta(days=7),
            ends_at=now + timedelta(days=60),
            is_active=True,
            usage_limit=500,
        ),
        Coupon(
            code="FREEDEL",
            description="Waive delivery on ₹399+ (tracked separately in M2)",
            discount_type=CouponDiscountType.FIXED.value,
            discount_value=Decimal("29"),
            min_order_amount=Decimal("399"),
            max_discount=Decimal("29"),
            starts_at=now,
            ends_at=now + timedelta(days=90),
            is_active=True,
            usage_limit=None,
        ),
    ]
    session.add_all(coupons)
    session.flush()

    addr_c1 = Address(
        user_id=customers[0].id,
        label="Home",
        line1="12th Main, Koramangala",
        line2="Apt 4B",
        city="Bengaluru",
        state="Karnataka",
        postal_code="560034",
        lat=Decimal("12.9300000"),
        lng=Decimal("77.6200000"),
        is_default=True,
        is_serviceable=True,
    )
    addr_c2 = Address(
        user_id=customers[1].id,
        label="Home",
        line1="HSR Layout Sector 2",
        line2=None,
        city="Bengaluru",
        state="Karnataka",
        postal_code="560102",
        lat=Decimal("12.9080000"),
        lng=Decimal("77.6470000"),
        is_default=True,
        is_serviceable=True,
    )
    session.add_all([addr_c1, addr_c2])
    session.flush()

    cart = Cart(user_id=customers[0].id, store_id=store.id)
    session.add(cart)
    session.flush()
    session.add_all(
        [
            CartItem(cart_id=cart.id, product_id=products[0].id, quantity=2),
            CartItem(cart_id=cart.id, product_id=products[34].id, quantity=3),
            CartItem(cart_id=cart.id, product_id=products[26].id, quantity=1),
        ]
    )

    def _order_bundle(
        status: str,
        *,
        with_delivery: bool = False,
        with_coupon: Coupon | None = None,
        cancelled: bool = False,
    ) -> None:
        subtotal = products[8].price * 2 + products[1].price
        discount = Decimal("50") if with_coupon else Decimal("0")
        delivery_fee = Decimal("29")
        tax = (subtotal - discount) * Decimal("0.05")
        total = subtotal - discount + delivery_fee + tax
        placed = now - timedelta(hours=6)
        order = Order(
            user_id=customers[0].id,
            store_id=store.id,
            address_id=addr_c1.id,
            status=status,
            subtotal=subtotal,
            discount_amount=discount,
            delivery_fee=delivery_fee,
            tax_amount=tax.quantize(Decimal("0.01")),
            total=total.quantize(Decimal("0.01")),
            coupon_id=with_coupon.id if with_coupon else None,
            delivery_instructions="Ring the bell twice",
            placed_at=placed,
            cancelled_at=now if cancelled else None,
        )
        session.add(order)
        session.flush()
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=products[8].id,
                product_name=products[8].name,
                unit_label=products[8].unit_label,
                unit_price=products[8].price,
                quantity=2,
                line_total=products[8].price * 2,
            )
        )
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=products[1].id,
                product_name=products[1].name,
                unit_label=products[1].unit_label,
                unit_price=products[1].price,
                quantity=1,
                line_total=products[1].price,
            )
        )
        pay_status = PaymentStatus.PENDING.value
        if status in (OrderStatus.DELIVERED.value, OrderStatus.OUT_FOR_DELIVERY.value):
            pay_status = PaymentStatus.CAPTURED.value
        elif cancelled:
            pay_status = PaymentStatus.FAILED.value
        session.add(
            Payment(
                order_id=order.id,
                method=PaymentMethod.COD.value,
                status=pay_status,
                amount=order.total,
                provider="demo_pay",
            )
        )
        if with_delivery:
            assignment = DeliveryAssignment(
                order_id=order.id,
                partner_id=partner_rows[0].id,
                status=(
                    DeliveryAssignmentStatus.IN_PROGRESS.value
                    if status == OrderStatus.OUT_FOR_DELIVERY.value
                    else DeliveryAssignmentStatus.COMPLETED.value
                ),
                offered_at=placed + timedelta(minutes=10),
                accepted_at=placed + timedelta(minutes=12),
                completed_at=now if status == OrderStatus.DELIVERED.value else None,
            )
            session.add(assignment)
            session.flush()
            session.add(
                DeliveryTrackingEvent(
                    assignment_id=assignment.id,
                    status=status,
                    lat=Decimal("12.9320000"),
                    lng=Decimal("77.6210000"),
                    note="Simulated GPS ping",
                    is_simulated=True,
                )
            )

    _order_bundle(OrderStatus.PLACED.value)
    _order_bundle(OrderStatus.CONFIRMED.value)
    _order_bundle(OrderStatus.PACKED.value)
    _order_bundle(OrderStatus.OUT_FOR_DELIVERY.value, with_delivery=True)
    _order_bundle(OrderStatus.DELIVERED.value, with_delivery=True, with_coupon=coupons[0])
    _order_bundle(OrderStatus.CANCELLED.value, cancelled=True)

    session.add(
        Notification(
            user_id=customers[0].id,
            title="Welcome to QuickCart",
            body="Your Koramangala dark store is live. Orders arrive in ~15 minutes.",
            channel="in_app",
            is_read=False,
        )
    )

    record_audit(
        session,
        actor_user_id=admin.id,
        action="seed.completed",
        entity_type="system",
        details={"store_code": store.code, "products": len(products), "demo_mode": settings.demo_mode},
    )

    session.commit()
    logger.info(
        "Seed complete: store=%s products=%d users=%d",
        store.code,
        len(products),
        1 + len(customers) + len(partners_users),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with SessionLocal() as session:
        seed(session)
        ensure_m3_demo_order(session)
        from app.services.platform_seed import ensure_platform

        ensure_platform(session)


if __name__ == "__main__":
    main()