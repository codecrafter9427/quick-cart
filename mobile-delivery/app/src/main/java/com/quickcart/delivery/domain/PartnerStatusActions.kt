package com.quickcart.delivery.domain

/**
 * Maps order + assignment state to the next partner-reported delivery status API value.
 * Pure Kotlin — unit testable without Android.
 */
object PartnerStatusActions {

    private val ACTIVE_ASSIGNMENT = setOf("offered", "accepted", "in_progress")

    fun isActiveAssignment(assignmentStatus: String): Boolean =
        assignmentStatus.lowercase() in ACTIVE_ASSIGNMENT

    fun isOffered(assignmentStatus: String): Boolean =
        assignmentStatus.equals("offered", ignoreCase = true)

    fun nextDeliveryStatus(orderStatus: String): String? = when (orderStatus.lowercase()) {
        "assigned" -> "picked_up"
        "picked_up" -> "out_for_delivery"
        "out_for_delivery" -> "delivered"
        else -> null
    }

    fun actionLabel(apiStatus: String): String = when (apiStatus) {
        "picked_up" -> "Mark picked up"
        "out_for_delivery" -> "Out for delivery"
        "delivered" -> "Mark delivered"
        else -> apiStatus.replace('_', ' ').replaceFirstChar { it.uppercase() }
    }

    fun formatStatusLabel(status: String): String =
        status.replace('_', ' ').replaceFirstChar { it.uppercase() }
}