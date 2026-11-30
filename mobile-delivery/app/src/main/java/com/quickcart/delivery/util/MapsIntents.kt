package com.quickcart.delivery.util

import android.content.Context
import android.content.Intent
import android.net.Uri
import com.quickcart.delivery.data.AssignmentAddress

fun openDeliveryLocation(context: Context, address: AssignmentAddress, geoIntentUrl: String?) {
    val intent = when {
        !geoIntentUrl.isNullOrBlank() -> Intent(Intent.ACTION_VIEW, Uri.parse(geoIntentUrl))
        address.lat != null && address.lng != null -> {
            val lat = address.lat
            val lng = address.lng
            Intent(Intent.ACTION_VIEW, Uri.parse("geo:$lat,$lng?q=$lat,$lng"))
        }
        else -> {
            val query = Uri.encode(address.formatted())
            Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com/maps/search/?api=1&query=$query"))
        }
    }
    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    runCatching { context.startActivity(intent) }
}