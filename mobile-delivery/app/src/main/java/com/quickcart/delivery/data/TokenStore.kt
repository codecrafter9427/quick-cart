package com.quickcart.delivery.data

import android.content.Context
import android.content.SharedPreferences

/** Persists JWT and optional base URL override for demo builds. */
class TokenStore(context: Context) {
    private val prefs: SharedPreferences =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    var accessToken: String?
        get() = prefs.getString(KEY_TOKEN, null)?.takeIf { it.isNotBlank() }
        set(value) {
            prefs.edit().apply {
                if (value.isNullOrBlank()) remove(KEY_TOKEN) else putString(KEY_TOKEN, value)
            }.apply()
        }

    var baseUrl: String
        get() = prefs.getString(KEY_BASE_URL, DEFAULT_BASE_URL) ?: DEFAULT_BASE_URL
        set(value) {
            prefs.edit().putString(KEY_BASE_URL, value.trim()).apply()
        }

    fun clear() {
        prefs.edit().remove(KEY_TOKEN).apply()
    }

    companion object {
        const val DEFAULT_BASE_URL = "http://10.0.2.2:8006/api/v1"
        private const val PREFS = "quickcart_delivery_auth"
        private const val KEY_TOKEN = "access_token"
        private const val KEY_BASE_URL = "base_url"
    }
}