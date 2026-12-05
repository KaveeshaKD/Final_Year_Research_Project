package com.example.travelbudgetprediction.ui.home

import androidx.compose.runtime.getValue
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.DirectionsCar
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.example.travelbudgetprediction.AppContainer
import com.example.travelbudgetprediction.R
import com.example.travelbudgetprediction.data.Booking
import com.example.travelbudgetprediction.ui.bookings.BookingCard
import com.example.travelbudgetprediction.ui.bookings.isUpcoming
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CurrencyButton
import com.example.travelbudgetprediction.ui.components.FloatingNavBar
import com.example.travelbudgetprediction.ui.components.NavTab
import com.example.travelbudgetprediction.ui.components.Pill
import com.example.travelbudgetprediction.ui.theme.Brown
import com.example.travelbudgetprediction.ui.theme.Cream
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Sky
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class HomeViewModel(private val c: AppContainer) : ViewModel() {
    val profile = c.prefs.profile
    val currency = c.currency.state
    private val _online = MutableStateFlow<Boolean?>(null)
    val online: StateFlow<Boolean?> = _online.asStateFlow()
    private val _upcoming = MutableStateFlow<Booking?>(null)
    val upcoming: StateFlow<Booking?> = _upcoming.asStateFlow()

    init {
        viewModelScope.launch { c.currency.refresh() }
        refresh()
        viewModelScope.launch { c.bookingChanged.collect { refresh() } }
    }

    fun refresh() = viewModelScope.launch {
        val ok = c.repo.warmUp()
        _online.value = ok
        if (!ok) return@launch
        c.currency.setCompanyLkrRate(c.repo.config.value.lkrPerUsd)
        val email = profile.value.email
        if (email.isNotBlank()) {
            _upcoming.value = runCatching { c.repo.bookings(email) }.getOrNull()
                ?.filter { it.isUpcoming() }?.minByOrNull { it.startDate }
        }
    }

    fun selectCurrency(code: String) = c.currency.select(code)
    fun refreshRates() = viewModelScope.launch { c.currency.refresh() }
}

@Composable
fun HomeScreen(vm: HomeViewModel, onPlan: () -> Unit, onBooking: (String) -> Unit, onTab: (NavTab) -> Unit) {
    val profile by vm.profile.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    val online by vm.online.collectAsStateWithLifecycle()
    val upcoming by vm.upcoming.collectAsStateWithLifecycle()

    LaunchedEffect(profile.email) { vm.refresh() }

    Box(Modifier.fillMaxSize()) {
        Column(
            Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState())
                .padding(start = 18.dp, end = 18.dp, top = 16.dp, bottom = 130.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Image(painterResource(R.drawable.ceylongo_logo), null, Modifier.size(44.dp).clip(CircleShape))
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text("Ayubowan,", style = MaterialTheme.typography.bodySmall, color = Muted)
                    Text(profile.name.ifBlank { "Traveller" }, style = MaterialTheme.typography.titleSmall)
                }
                CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() }
            }
            Text("Plan Smart,\nTravel Easy in Sri Lanka", style = MaterialTheme.typography.headlineLarge, modifier = Modifier.padding(top = 20.dp, bottom = 16.dp))

            if (online == false) {
                CgCard(color = Cream, onClick = { vm.refresh() }) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.CloudOff, null, tint = Brown)
                        Spacer(Modifier.width(10.dp))
                        Text("Can't reach the CeylonGo server. Start it on your computer (double-click start-backend.bat), then tap here to try again.", style = MaterialTheme.typography.bodySmall, color = Brown)
                    }
                }
                Spacer(Modifier.height(12.dp))
            }

            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                FeatureCard("Estimate", Icons.Filled.DirectionsCar, "Trip Transport Cost", "Get a price in seconds", Sun, Brown, onPlan, Modifier.weight(1f))
                FeatureCard("Bookings", Icons.Filled.Bookmark, "My Trips", "Bookings & routes", Sky, Color(0xFF0B3B52), { onTab(NavTab.Bookings) }, Modifier.weight(1f))
            }

            Row(Modifier.fillMaxWidth().padding(top = 16.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Upcoming trip", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                Text("See all", color = Teal, style = MaterialTheme.typography.labelMedium,
                    modifier = Modifier.clip(CircleShape).clickable { onTab(NavTab.Bookings) }.padding(4.dp))
            }
            val b = upcoming
            if (b != null) {
                BookingCard(b, cur, highlight = false) { onBooking(b.id) }
            } else {
                CgCard { Text("No trips yet – tap + to plan one.", style = MaterialTheme.typography.bodySmall, color = Muted) }
            }
        }
        FloatingNavBar(NavTab.Home, onTab, onPlan, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(horizontal = 18.dp, vertical = 16.dp))
    }
}

@Composable
private fun FeatureCard(pill: String, icon: ImageVector, title: String, sub: String, bg: Color, subColor: Color, onClick: () -> Unit, modifier: Modifier) {
    CgCard(modifier.height(150.dp), color = bg, onClick = onClick) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Pill(pill)
            Spacer(Modifier.weight(1f))
            Box(Modifier.size(36.dp).clip(CircleShape).background(Color.White.copy(alpha = .55f)), contentAlignment = Alignment.Center) {
                Icon(icon, null, Modifier.size(18.dp), tint = Navy)
            }
        }
        Spacer(Modifier.weight(1f))
        Text(title, style = MaterialTheme.typography.titleMedium)
        Text(sub, style = MaterialTheme.typography.bodySmall, color = subColor)
    }
}
