package com.quickcart.customer.domain

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CustomerRoutesTest {

    @Test
    fun isMainTab_includesBottomNavDestinations() {
        assertTrue(CustomerRoutes.isMainTab(CustomerRoutes.HOME))
        assertTrue(CustomerRoutes.isMainTab(CustomerRoutes.CART))
        assertFalse(CustomerRoutes.isMainTab(CustomerRoutes.PRODUCT))
        assertFalse(CustomerRoutes.isMainTab(null))
    }
}