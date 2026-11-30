package com.quickcart.delivery.data

data class DemoUser(
    val accessToken: String,
    val displayName: String,
    val email: String,
    val role: String,
    val userId: String,
)

data class EarningsSummary(
    val completedDeliveries: Int,
    val feePerDeliveryInr: String,
    val totalEarningsInr: String,
    val note: String,
)

data class PartnerProfile(
    val userId: String,
    val email: String,
    val displayName: String,
    val vehicleType: String,
    val isAvailable: Boolean,
    val rating: String,
    val totalDeliveries: Int,
    val earningsSummary: EarningsSummary,
)

data class AssignmentAddress(
    val line1: String,
    val line2: String?,
    val city: String,
    val lat: String?,
    val lng: String?,
) {
    fun formatted(): String = buildString {
        append(line1)
        if (!line2.isNullOrBlank()) append(", ").append(line2)
        append(", ").append(city)
    }
}

data class AssignmentItem(
    val productName: String,
    val quantity: Int,
    val unitLabel: String,
)

data class AssignmentOrder(
    val id: String,
    val status: String,
    val total: String,
    val deliveryInstructions: String?,
    val items: List<AssignmentItem>,
    val address: AssignmentAddress,
    val mapsGeoIntentUrl: String?,
)

data class AssignmentDetail(
    val id: String,
    val status: String,
    val offeredAt: String?,
    val acceptedAt: String?,
    val completedAt: String?,
    val order: AssignmentOrder,
)