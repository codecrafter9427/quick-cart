"""ORM models — import all for Alembic metadata registration."""

from app.models.access import RolePermission, UserStoreAccess
from app.models.address import Address
from app.models.audit_log import AuditLog
from app.models.cart import Cart, CartItem
from app.models.catalog import Brand, Category, Product, ProductImage
from app.models.coupon import Coupon, CouponRedemption
from app.models.delivery import DeliveryAssignment, DeliveryTrackingEvent
from app.models.experience import (
    LoyaltyAccount,
    LoyaltyEntry,
    MembershipPlan,
    NotificationPreference,
    ProductReview,
    ProductView,
    ShoppingList,
    ShoppingListItem,
    SlotTemplate,
    UserMembership,
    WalletAccount,
    WalletEntry,
    WishlistItem,
)
from app.models.enums import (
    CouponDiscountType,
    DeliveryAssignmentStatus,
    NotificationChannel,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    UserRole,
)
from app.models.idempotency import IdempotencyRecord
from app.models.job import BackgroundJob
from app.models.notification import Notification
from app.models.order import Order, OrderItem, Payment
from app.models.partner import DeliveryPartner
from app.models.picking import PickSession
from app.models.promotion import Campaign, CampaignRedemption, LoyaltyConfig, ReferralCode, ReferralRedemption
from app.models.store import Inventory, InventoryMovement, Store, StoreServiceArea
from app.models.support import RefundLedgerEntry, SupportTicket, TicketMessage
from app.models.user import CustomerProfile, User

__all__ = [
    "Address",
    "BackgroundJob",
    "AuditLog",
    "Campaign",
    "CampaignRedemption",
    "LoyaltyConfig",
    "ReferralCode",
    "ReferralRedemption",
    "Brand",
    "Cart",
    "CartItem",
    "Category",
    "Coupon",
    "CouponDiscountType",
    "CouponRedemption",
    "CustomerProfile",
    "DeliveryAssignment",
    "DeliveryAssignmentStatus",
    "DeliveryPartner",
    "DeliveryTrackingEvent",
    "IdempotencyRecord",
    "Inventory",
    "InventoryMovement",
    "LoyaltyAccount",
    "LoyaltyEntry",
    "MembershipPlan",
    "NotificationPreference",
    "ProductReview",
    "ProductView",
    "ShoppingList",
    "ShoppingListItem",
    "SlotTemplate",
    "UserMembership",
    "WalletAccount",
    "WalletEntry",
    "WishlistItem",
    "Notification",
    "NotificationChannel",
    "Order",
    "OrderItem",
    "OrderStatus",
    "Payment",
    "PaymentMethod",
    "PaymentStatus",
    "PickSession",
    "Product",
    "ProductImage",
    "RefundLedgerEntry",
    "SupportTicket",
    "TicketMessage",
    "RolePermission",
    "Store",
    "StoreServiceArea",
    "User",
    "UserStoreAccess",
    "UserRole",
]