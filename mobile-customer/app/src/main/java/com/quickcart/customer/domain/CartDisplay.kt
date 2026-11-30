package com.quickcart.customer.domain

import com.quickcart.customer.data.CartLine

object CartDisplay {
    fun itemCount(items: List<CartLine>): Int = items.sumOf { it.quantity }

    /** ₹-prefixed total for sticky bar / badges; pass backend decimal string. */
    fun formatInr(amount: String): String {
        val trimmed = amount.trim()
        val numeric = trimmed.removePrefix("₹").trim()
        return if (numeric.startsWith("₹")) numeric else "₹$numeric"
    }

    /** Label for sticky cart strip; null when cart empty. */
    fun stickySummaryLabel(itemCount: Int, totalInr: String): String? {
        if (itemCount <= 0) return null
        return "$itemCount item${if (itemCount == 1) "" else "s"} · ${formatInr(totalInr)}"
    }
}