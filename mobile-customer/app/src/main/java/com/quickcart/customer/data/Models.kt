package com.quickcart.customer.data

data class DemoUser(
    val accessToken: String,
    val displayName: String,
    val email: String,
    val role: String,
    val userId: String,
)

data class StoreInfo(
    val id: String,
    val name: String,
    val code: String,
    val addressText: String,
    val deliveryEtaMinutes: Int,
)

data class CategoryItem(
    val id: String,
    val name: String,
    val slug: String,
    val imageUrl: String?,
)

data class ProductItem(
    val id: String,
    val name: String,
    val unitLabel: String,
    val mrp: String,
    val price: String,
    val discountPercent: String,
    val isTrending: Boolean,
    val imageUrl: String?,
    val categoryId: String,
)

data class ProductDetail(
    val item: ProductItem,
    val description: String?,
    val availableQuantity: Int,
    val related: List<ProductItem>,
)

data class HomeFeed(
    val store: StoreInfo?,
    val categories: List<CategoryItem>,
    val trending: List<ProductItem>,
    val specialOffers: List<ProductItem>,
    val frequentlyPurchased: List<ProductItem>,
)

data class PaginatedProducts(
    val items: List<ProductItem>,
    val page: Int,
    val pageSize: Int,
    val total: Int,
)

data class CartLine(
    val productId: String,
    val productName: String,
    val unitLabel: String,
    val unitPrice: String,
    val quantity: Int,
    val lineTotal: String,
    val available: Boolean,
    val outOfStock: Boolean,
    val imageUrl: String?,
)

data class CartTotals(
    val subtotal: String,
    val discountAmount: String,
    val deliveryFee: String,
    val taxAmount: String,
    val total: String,
    val minOrderMet: Boolean,
    val couponCode: String?,
)

data class CartSnapshot(
    val cartId: String,
    val storeId: String?,
    val items: List<CartLine>,
    val warnings: List<String>,
    val totals: CartTotals,
)

data class BrandItem(
    val id: String,
    val name: String,
)

data class AddressDraft(
    val label: String,
    val line1: String,
    val city: String,
    val state: String,
    val postalCode: String,
)

data class ReorderResult(
    val added: Int,
    val skipped: List<String>,
)

data class AddressItem(
    val id: String,
    val label: String,
    val line1: String,
    val line2: String?,
    val city: String,
    val state: String,
    val postalCode: String,
    val isDefault: Boolean,
    val isServiceable: Boolean,
)

data class OrderItemLine(
    val productId: String,
    val productName: String,
    val unitLabel: String,
    val unitPrice: String,
    val quantity: Int,
    val lineTotal: String,
)

data class PaymentInfo(
    val method: String,
    val status: String,
    val amount: String,
    val provider: String,
)

data class OrderSummary(
    val id: String,
    val status: String,
    val total: String,
    val placedAt: String,
    val items: List<OrderItemLine>,
    val payment: PaymentInfo?,
    val storeId: String,
    val addressId: String,
)

data class OrderListPage(
    val items: List<OrderSummary>,
    val page: Int,
    val total: Int,
)

data class TrackingEvent(
    val id: String,
    val status: String,
    val note: String?,
    val isSimulated: Boolean,
    val createdAt: String,
)

data class OrderTracking(
    val orderId: String,
    val orderStatus: String,
    val isSimulated: Boolean,
    val events: List<TrackingEvent>,
)