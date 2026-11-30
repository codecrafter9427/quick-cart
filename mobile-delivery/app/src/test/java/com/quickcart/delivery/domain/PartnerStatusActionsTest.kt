package com.quickcart.delivery.domain

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PartnerStatusActionsTest {

    @Test
    fun nextDeliveryStatus_followsOrderFsm() {
        assertEquals("picked_up", PartnerStatusActions.nextDeliveryStatus("assigned"))
        assertEquals("out_for_delivery", PartnerStatusActions.nextDeliveryStatus("picked_up"))
        assertEquals("delivered", PartnerStatusActions.nextDeliveryStatus("out_for_delivery"))
        assertNull(PartnerStatusActions.nextDeliveryStatus("delivered"))
    }

    @Test
    fun activeAssignment_includesOfferedAndInProgress() {
        assertTrue(PartnerStatusActions.isActiveAssignment("offered"))
        assertTrue(PartnerStatusActions.isActiveAssignment("in_progress"))
        assertFalse(PartnerStatusActions.isActiveAssignment("completed"))
    }

    @Test
    fun actionLabel_isHumanReadable() {
        assertEquals("Mark picked up", PartnerStatusActions.actionLabel("picked_up"))
    }
}