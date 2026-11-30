package com.quickcart.customer.domain

import com.quickcart.customer.data.CartLine
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CartDisplayTest {

    @Test
    fun itemCount_sumsQuantities() {
        val items = listOf(
            line(qty = 2),
            line(qty = 3),
        )
        assertEquals(5, CartDisplay.itemCount(items))
    }

    @Test
    fun stickySummary_nullWhenEmpty() {
        assertNull(CartDisplay.stickySummaryLabel(0, "199.00"))
    }

    @Test
    fun stickySummary_formatsTotal() {
        assertEquals("2 items · ₹420.50", CartDisplay.stickySummaryLabel(2, "420.50"))
    }

    @Test
    fun formatInr_addsRupeePrefix() {
        assertEquals("₹99", CartDisplay.formatInr("99"))
    }

    private fun line(qty: Int) = CartLine(
        productId = "p1",
        productName = "Milk",
        unitLabel = "1L",
        unitPrice = "50",
        quantity = qty,
        lineTotal = "100",
        available = true,
        outOfStock = false,
        imageUrl = null,
    )
}