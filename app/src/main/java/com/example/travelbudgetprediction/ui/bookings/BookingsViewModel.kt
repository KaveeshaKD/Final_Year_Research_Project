package com.example.travelbudgetprediction.ui.bookings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.travelbudgetprediction.AppContainer
import com.example.travelbudgetprediction.data.Booking
import com.example.travelbudgetprediction.data.Place
import com.example.travelbudgetprediction.data.RouteResult
import com.example.travelbudgetprediction.data.SavedQuote
import com.example.travelbudgetprediction.data.friendlyMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.time.LocalDate

data class ListUi(val loading: Boolean = false, val bookings: List<Booking> = emptyList(), val error: String? = null, val loaded: Boolean = false)
data class DetailUi(
    val loading: Boolean = false,
    val booking: Booking? = null,
    val error: String? = null,
    val cancelling: Boolean = false,
)

fun Booking.endDate(): LocalDate = LocalDate.parse(startDate).plusDays((days - 1).toLong())
/** Pending = sent from the app, waiting for CeylonGo staff to confirm or decline it. */
fun Booking.isUpcoming(today: LocalDate = LocalDate.now()) = (status == "Confirmed" || status == "Pending") && !endDate().isBefore(today)

fun Booking.statusLabel() = when (status) {
    "Pending" -> "Awaiting confirmation"
    else -> status
}

class BookingsViewModel(private val c: AppContainer) : ViewModel() {
    val profile = c.prefs.profile
    val currency = c.currency.state
    val savedQuotes: StateFlow<List<SavedQuote>> = c.prefs.savedQuotes

    private val _list = MutableStateFlow(ListUi())
    val list: StateFlow<ListUi> = _list.asStateFlow()

    private val _detail = MutableStateFlow(DetailUi())
    val detail: StateFlow<DetailUi> = _detail.asStateFlow()

    init {
        // A booking was confirmed / declined while the app is open: show the new status.
        viewModelScope.launch {
            c.bookingChanged.collect { id ->
                if (_list.value.loaded) refresh()
                if (_detail.value.booking?.id == id) open(id)
            }
        }
    }

    fun refresh() {
        val email = profile.value.email
        if (email.isBlank()) { _list.value = ListUi(loaded = true); return }
        _list.value = _list.value.copy(loading = true, error = null)
        viewModelScope.launch {
            _list.value = runCatching { c.repo.bookings(email) }.fold(
                { ListUi(bookings = it, loaded = true) },
                { _list.value.copy(loading = false, error = it.friendlyMessage(), loaded = true) },
            )
        }
    }

    fun open(id: String) {
        if (_detail.value.booking?.id != id) _detail.value = DetailUi(loading = true)
        viewModelScope.launch {
            _detail.value = runCatching { c.repo.booking(id) }.fold(
                { _detail.value.copy(loading = false, booking = it, error = null) },
                { _detail.value.copy(loading = false, error = it.friendlyMessage()) },
            )
        }
    }

    fun cancel() {
        val b = _detail.value.booking ?: return
        _detail.value = _detail.value.copy(cancelling = true)
        viewModelScope.launch {
            _detail.value = runCatching { c.repo.cancel(b.id) }.fold(
                { _detail.value.copy(cancelling = false, booking = it) },
                { _detail.value.copy(cancelling = false, error = it.friendlyMessage()) },
            )
            refresh()
        }
    }

    suspend fun route(stops: List<String>): RouteResult? = c.repo.route(stops)
    fun place(name: String): Place? = c.repo.place(name)
    fun removeSaved(q: SavedQuote) = c.prefs.removeSavedQuote(q)
    fun selectCurrency(code: String) = c.currency.select(code)
    fun refreshRates() = viewModelScope.launch { c.currency.refresh() }
}
