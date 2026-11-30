"""Aggregate /api/v1 routers."""

from fastapi import APIRouter

from app.api.v1 import (
    addresses,
    admin_catalog,
    admin_ops,
    ai,
    auth,
    cart,
    catalog,
    coupons,
    delivery,
    me,
    orders,
    search,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(me.router)
api_router.include_router(catalog.router)
api_router.include_router(search.router)
api_router.include_router(addresses.router)
api_router.include_router(cart.router)
api_router.include_router(coupons.router)
api_router.include_router(orders.router)
api_router.include_router(admin_catalog.router)
api_router.include_router(admin_ops.router)
api_router.include_router(delivery.router)
api_router.include_router(ai.router)