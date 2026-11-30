"""String enums for QuickCart domain values."""

from __future__ import annotations

import enum


class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    DELIVERY_PARTNER = "delivery_partner"
    ADMIN = "admin"
    PICKER = "picker"
    STORE_MANAGER = "store_manager"
    INVENTORY_MANAGER = "inventory_manager"
    SUPPORT_AGENT = "support_agent"
    OPS_MANAGER = "ops_manager"


class CouponDiscountType(str, enum.Enum):
    PERCENT = "percent"
    FIXED = "fixed"


class OrderStatus(str, enum.Enum):
    PLACED = "placed"
    CONFIRMED = "confirmed"
    PICKING = "picking"
    PACKED = "packed"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class PaymentMethod(str, enum.Enum):
    COD = "cod"
    SIMULATED_ONLINE = "simulated_online"
    WALLET = "wallet"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    FAILED = "failed"
    REFUNDED = "refunded"


class DeliveryAssignmentStatus(str, enum.Enum):
    OFFERED = "offered"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class NotificationChannel(str, enum.Enum):
    IN_APP = "in_app"