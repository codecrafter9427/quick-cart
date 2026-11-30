package com.quickcart.customer.data

import android.content.Context
import android.content.SharedPreferences

/** Recent search queries (SharedPreferences; newest first, max 12). */
class SearchHistoryStore(context: Context) {
    private val prefs: SharedPreferences =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun list(): List<String> =
        prefs.getString(KEY_HISTORY, "")
            ?.split(DELIM)
            ?.filter { it.isNotBlank() }
            ?: emptyList()

    fun add(query: String) {
        val q = query.trim()
        if (q.length < 2) return
        val next = (listOf(q) + list().filter { !it.equals(q, ignoreCase = true) }).take(MAX)
        prefs.edit().putString(KEY_HISTORY, next.joinToString(DELIM)).apply()
    }

    fun clear() {
        prefs.edit().remove(KEY_HISTORY).apply()
    }

    companion object {
        private const val PREFS = "quickcart_customer_search"
        private const val KEY_HISTORY = "history"
        private const val DELIM = "\u001E"
        private const val MAX = 12
    }
}