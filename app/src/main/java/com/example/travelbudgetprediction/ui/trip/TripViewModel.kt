package com.example.travelbudgetprediction.ui.trip

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.travelbudgetprediction.AppContainer
import com.example.travelbudgetprediction.data.Booking
import com.example.travelbudgetprediction.data.BookingRequest
import com.example.travelbudgetprediction.data.Place
import com.example.travelbudgetprediction.data.Prediction
import com.example.travelbudgetprediction.data.Profile
import com.example.travelbudgetprediction.data.RouteResult
import com.example.travelbudgetprediction.data.SavedQuote
import com.example.travelbudgetprediction.data.TripRequest
import com.example.travelbudgetprediction.data.friendlyMessage
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.LocalDateTime

val VEHICLE_CAPACITY = linkedMapOf("Car" to 3, "Van" to 8, "Mini Coach" to 20, "Coach" to 45)

data class TripForm(
    val pickup: String = "Colombo Airport",
    val destinations: List<String> = emptyList(),
    val dropoff: String = "Colombo Airport",
    val startDate: LocalDate = LocalDate.now().plusDays(14),
    val days: Int = 5,
    val groupSize: Int = 2,
    val vehicle: String = "Car",
) {
    val stops: List<String> get() = listOfNotNull(pickup.ifBlank { null }) + destinations + listOfNotNull(dropoff.ifBlank { null })

    /** Why the trip can't be priced yet, or null when it can. */
    val problem: String?
        get() = when {
            pickup.isBlank() || dropoff.isBlank() -> "Add a pickup and a drop-off location"
            destinations.isEmpty() && pickup == dropoff -> "Add a destination or a different drop-off location"
            else -> null
        }

    fun toRequest() = TripRequest(pickup, destinations, dropoff, startDate.toString(), days, groupSize, vehicle)

    companion object {
        fun from(t: TripRequest) = TripForm(t.pickup, t.destinations, t.dropoff, LocalDate.parse(t.startDate), t.days, t.groupSize, t.vehicle)
    }
}

sealed interface EstimateState {
    data object Idle : EstimateState
    data class Loading(val previous: Prediction?) : EstimateState
    data class Ready(val prediction: Prediction) : EstimateState
    data class Error(val message: String) : EstimateState
}

data class BookingUi(val submitting: Boolean = false, val error: String? = null, val done: Booking? = null)

@OptIn(FlowPreview::class)
class TripViewModel(private val c: AppContainer) : ViewModel() {
    private val _form = MutableStateFlow(TripForm())
    val form: StateFlow<TripForm> = _form.asStateFlow()

    private val _estimate = MutableStateFlow<EstimateState>(EstimateState.Idle)
    val estimate: StateFlow<EstimateState> = _estimate.asStateFlow()

    private val _booking = MutableStateFlow(BookingUi())
    val booking: StateFlow<BookingUi> = _booking.asStateFlow()

    val places = c.repo.places

    /** Road route for the current stops (refreshed when the stops change). */
    private val _route = MutableStateFlow<RouteResult?>(null)
    val route: StateFlow<RouteResult?> = _route.asStateFlow()
    val currency = c.currency.state
    val profile = c.prefs.profile
    private val retry = MutableStateFlow(0)


    init {
        viewModelScope.launch {
            // Re-predict shortly after the trip stops changing.
            _form.debounce(350).distinctUntilChanged().collectLatest { f -> predict(f) }
        }
        viewModelScope.launch { retry.collectLatest { if (it > 0) predict(_form.value) } }
        viewModelScope.launch {
            _form.map { it.stops }.distinctUntilChanged().debounce(250).collectLatest { s ->
                _route.value = c.repo.route(s)
            }
        }
    }

    private suspend fun predict(f: TripForm) {
        if (f.problem != null) { _estimate.value = EstimateState.Idle; return }
        val prev = (_estimate.value as? EstimateState.Ready)?.prediction
            ?: (_estimate.value as? EstimateState.Loading)?.previous
        _estimate.value = EstimateState.Loading(prev)
        _estimate.value = runCatching { c.repo.predict(f.toRequest()) }
            .fold({ EstimateState.Ready(it) }, { EstimateState.Error(it.friendlyMessage()) })
    }

    fun retry() { retry.update { it + 1 } }

    suspend fun search(q: String): List<Place> = c.repo.searchPlaces(q)
    fun place(name: String): Place? = c.repo.place(name)

    /** Visit the destinations in the shorter order the router found. */
    fun useOrder(destinations: List<String>) = _form.update {
        if (destinations.sorted() == it.destinations.sorted()) it.copy(destinations = destinations) else it
    }

    // ---------- editing the trip ----------
    fun setPickup(p: String) = _form.update { it.copy(pickup = p) }
    fun setDropoff(p: String) = _form.update { it.copy(dropoff = p) }
    fun addDestination(p: String) = _form.update { if (it.destinations.size >= 10) it else it.copy(destinations = it.destinations + p) }
    fun removeDestination(i: Int) = _form.update { it.copy(destinations = it.destinations.filterIndexed { j, _ -> j != i }) }
    fun swapEnds() = _form.update { it.copy(pickup = it.dropoff, dropoff = it.pickup) }
    fun dropoffSameAsPickup() = _form.update { it.copy(dropoff = it.pickup) }
    fun setDate(d: LocalDate) = _form.update { it.copy(startDate = d) }
    fun changeDays(delta: Int) = _form.update { it.copy(days = (it.days + delta).coerceIn(1, 30)) }

    fun changeGroup(delta: Int) = _form.update {
        val pax = (it.groupSize + delta).coerceIn(1, 45)
        // Move up to the smallest vehicle that fits, as the prototype does.
        val veh = if ((VEHICLE_CAPACITY[it.vehicle] ?: 0) >= pax) it.vehicle
        else VEHICLE_CAPACITY.entries.first { e -> e.value >= pax }.key
        it.copy(groupSize = pax, vehicle = veh)
    }

    fun setVehicle(v: String) = _form.update { if ((VEHICLE_CAPACITY[v] ?: 0) >= it.groupSize) it.copy(vehicle = v) else it }

    fun load(q: SavedQuote) { _form.value = TripForm.from(q.trip) }

    fun startNewTrip() {
        if (_booking.value.done != null) { _form.value = TripForm(); _booking.value = BookingUi() }
    }

    // ---------- saving and booking ----------
    fun saveQuote(): Boolean {
        val p = (_estimate.value as? EstimateState.Ready)?.prediction ?: return false
        c.prefs.addSavedQuote(SavedQuote(_form.value.toRequest(), p.sellingPriceLkr, p.season, LocalDateTime.now().toString()))
        return true
    }

    fun book(lead: String, email: String, phone: String, flight: String, country: String, payment: String) {
        if (_booking.value.submitting) return
        val f = _form.value
        _booking.value = BookingUi(submitting = true)
        viewModelScope.launch {
            val req = BookingRequest(
                f.pickup, f.destinations, f.dropoff, f.startDate.toString(), f.days, f.groupSize, f.vehicle,
                leadTraveller = lead.trim(), email = email.trim().ifBlank { null }, phone = phone.trim().ifBlank { null },
                flightNo = flight.trim().ifBlank { null }, country = country.trim().ifBlank { null }, paymentOption = payment,
            )
            _booking.value = runCatching { c.repo.book(req) }.fold(
                { b ->
                    // Remember the traveller so "My bookings" can find this trip.
                    val p = c.prefs.profile.value
                    c.prefs.saveProfile(Profile(lead, email.ifBlank { p.email }, phone.ifBlank { p.phone }, country.ifBlank { p.country }))
                    BookingUi(done = b)
                },
                { BookingUi(error = it.friendlyMessage()) },
            )
        }
    }

    fun clearBookingError() = _booking.update { it.copy(error = null) }

    fun selectCurrency(code: String) = c.currency.select(code)
    fun refreshRates() = viewModelScope.launch { c.currency.refresh() }
}
