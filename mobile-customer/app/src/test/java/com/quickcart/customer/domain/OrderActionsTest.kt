package com.quickcart.customer.domain

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class OrderActionsTest {
    @Test
    fun canCancel_matchesEligiblePrepStatuses() {
        assertTrue(OrderActions.canCancel("placed"))
        assertTrue(OrderActions.canCancel("packed"))
        assertFalse(OrderActions.canCancel("assigned"))
        assertFalse(OrderActions.canCancel("delivered"))
    }

    @Test
    fun buildSearchPath_includesBrandAndSort() {
        val path = OrderActions.buildSearchPath("milk", brandId = "abc", sort = "price_asc")
        assertEquals("/search?q=milk&brand_id=abc&sort=price_asc&page=1", path)
    }
}
