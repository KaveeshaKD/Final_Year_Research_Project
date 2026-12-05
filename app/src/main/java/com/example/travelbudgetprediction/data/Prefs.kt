package com.example.travelbudgetprediction.data

import android.content.Context
import androidx.core.content.edit
import com.example.travelbudgetprediction.BuildConfig
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class Profile(
    val name: String = "",
    val email: String = "",
    val phone: String = "",
    val country: String = "",
)

/** Small settings kept on the phone: the traveller's details, currency, server address, saved quotes. */
class Prefs(context: Context) {
    private val sp = context.getSharedPreferences("ceylongo", Context.MODE_PRIVATE)

    private val _profile = MutableStateFlow(readProfile())
    val profile: StateFlow<Profile> = _profile.asStateFlow()

    private val _saved = MutableStateFlow(readSaved())
    val savedQuotes: StateFlow<List<SavedQuote>> = _saved.asStateFlow()

    var serverUrl: String
        get() = sp.getString("server", null) ?: BuildConfig.API_BASE_URL
        set(v) = sp.edit { putString("server", v.trim()) }

    var currency: String
        get() = sp.getString("currency", "USD") ?: "USD"
        set(v) = sp.edit { putString("currency", v) }

    /** Notifications already shown on this phone (by server id), so push and checking never show one twice. */
    @Synchronized
    fun markShown(id: Long): Boolean {
        val shown = sp.getStringSet("shown_notifications", emptySet()).orEmpty()
        if (id.toString() in shown) return false
        val keep = (shown.mapNotNull { it.toLongOrNull() } + id).sortedDescending().take(100)
        sp.edit { putStringSet("shown_notifications", keep.map { it.toString() }.toSet()); putLong("last_notification", maxOf(lastNotificationId, id)) }
        return true
    }

    /** Newest notification id seen; the app asks the server only for newer ones. */
    val lastNotificationId: Long get() = sp.getLong("last_notification", 0)

    /** Firebase push token of this phone and the email it was registered for. */
    var pushToken: String?
        get() = sp.getString("push_token", null)
        set(v) = sp.edit { putString("push_token", v) }
    var pushRegisteredFor: String?
        get() = sp.getString("push_email", null)
        set(v) = sp.edit { putString("push_email", v) }

    private fun readProfile() = Profile(
        name = sp.getString("name", "") ?: "",
        email = sp.getString("email", "") ?: "",
        phone = sp.getString("phone", "") ?: "",
        country = sp.getString("country", "") ?: "",
    )

    fun saveProfile(p: Profile) {
        sp.edit {
            putString("name", p.name.trim())
            putString("email", p.email.trim())
            putString("phone", p.phone.trim())
            putString("country", p.country.trim())
        }
        _profile.value = readProfile()
    }

    private fun readSaved(): List<SavedQuote> = runCatching {
        AppJson.decodeFromString<List<SavedQuote>>(sp.getString("saved_quotes", "[]") ?: "[]")
    }.getOrDefault(emptyList())

    fun addSavedQuote(q: SavedQuote) {
        val list = (listOf(q) + _saved.value.filter { it.trip != q.trip }).take(20)
        sp.edit { putString("saved_quotes", AppJson.encodeToString(list)) }
        _saved.value = list
    }

    fun removeSavedQuote(q: SavedQuote) {
        val list = _saved.value - q
        sp.edit { putString("saved_quotes", AppJson.encodeToString(list)) }
        _saved.value = list
    }
}
