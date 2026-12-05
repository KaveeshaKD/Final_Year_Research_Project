package com.example.travelbudgetprediction.ui.bookings

import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.data.Booking
import com.example.travelbudgetprediction.data.CurrencyState
import com.example.travelbudgetprediction.data.SavedQuote
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CtaButton
import com.example.travelbudgetprediction.ui.components.CurrencyButton
import com.example.travelbudgetprediction.ui.components.ErrorCard
import com.example.travelbudgetprediction.ui.components.FloatingNavBar
import com.example.travelbudgetprediction.ui.components.NavTab
import com.example.travelbudgetprediction.ui.components.Pill
import com.example.travelbudgetprediction.ui.components.RoundIcon
import com.example.travelbudgetprediction.ui.components.Tag
import com.example.travelbudgetprediction.ui.theme.Brown
import com.example.travelbudgetprediction.ui.theme.Cream
import com.example.travelbudgetprediction.ui.theme.Danger
import com.example.travelbudgetprediction.ui.theme.DeepTeal
import com.example.travelbudgetprediction.ui.theme.IceBlue
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import com.example.travelbudgetprediction.ui.trip.DAY_MONTH_YEAR
import java.time.LocalDate
import java.time.LocalDateTime

private val TABS = listOf("Upcoming", "Saved quotes", "Past")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MyBookingsScreen(
    vm: BookingsViewModel,
    onOpen: (String) -> Unit,
    onPlan: () -> Unit,
    onReopenQuote: (SavedQuote) -> Unit,
    onProfile: () -> Unit,
    onTab: (NavTab) -> Unit,
) {
    val ui by vm.list.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    val profile by vm.profile.collectAsStateWithLifecycle()
    val saved by vm.savedQuotes.collectAsStateWithLifecycle()
    var tab by rememberSaveable { mutableStateOf(TABS[0]) }

    LaunchedEffect(profile.email) { vm.refresh() }

    Box(Modifier.fillMaxSize()) {
        PullToRefreshBox(isRefreshing = ui.loading, onRefresh = vm::refresh, modifier = Modifier.fillMaxSize()) {
            Column(
                Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState())
                    .padding(start = 18.dp, end = 18.dp, top = 16.dp, bottom = 130.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("My Bookings", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.weight(1f))
                    CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() }
                    Spacer(Modifier.width(8.dp))
                    RoundIcon(Icons.Filled.Add, "Plan a trip", onPlan)
                }
                Segments(tab) { tab = it }

                when (tab) {
                    "Saved quotes" -> SavedList(saved, cur, onReopenQuote, vm::removeSaved)
                    else -> {
                        if (profile.email.isBlank()) {
                            CgCard {
                                Text("Add your email in Profile, or make a booking, to see your trips here.", style = MaterialTheme.typography.bodyMedium, color = Muted)
                                Spacer(Modifier.height(12.dp))
                                CtaButton("Open profile", onProfile)
                            }
                        } else {
                            ui.error?.let { ErrorCard(it, vm::refresh); Spacer(Modifier.height(12.dp)) }
                            val today = LocalDate.now()
                            val shown = ui.bookings.filter { if (tab == "Upcoming") it.isUpcoming(today) else !it.isUpcoming(today) }
                            if (shown.isEmpty() && ui.loaded && ui.error == null) {
                                CgCard { Text(if (tab == "Upcoming") "No upcoming trips. Tap + to plan one." else "No past or cancelled trips.", color = Muted) }
                            }
                            shown.forEach { b -> BookingCard(b, cur, highlight = tab == "Upcoming") { onOpen(b.id) }; Spacer(Modifier.height(12.dp)) }
                        }
                    }
                }
            }
        }
        FloatingNavBar(NavTab.Bookings, onTab, onPlan, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(horizontal = 18.dp, vertical = 16.dp))
    }
}

@Composable
private fun Segments(selected: String, onSelect: (String) -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 16.dp).clip(RoundedCornerShape(14.dp)).background(Color(0xFFE8F0F4)).padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        TABS.forEach { t ->
            val on = t == selected
            Box(
                Modifier.weight(1f).height(40.dp).clip(RoundedCornerShape(11.dp)).background(if (on) Navy else Color.Transparent).clickable { onSelect(t) },
                contentAlignment = Alignment.Center,
            ) { Text(t, style = MaterialTheme.typography.labelMedium, color = if (on) Color.White else Muted) }
        }
    }
}

/** Booking status as a coloured tag; "Awaiting confirmation" until staff confirm it. */
@Composable
fun StatusTag(b: Booking, bg: Color) = when (b.status) {
    "Pending" -> Tag(b.statusLabel(), Cream, Brown)
    "Declined", "Cancelled" -> Tag(b.statusLabel(), bg, Danger)
    else -> Tag(b.statusLabel(), bg, DeepTeal)
}

@Composable
fun BookingCard(b: Booking, cur: CurrencyState, highlight: Boolean, onClick: () -> Unit) {
    CgCard(color = if (highlight) Sun else Color.White, onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Pill(b.id)
            Spacer(Modifier.weight(1f))
            StatusTag(b, Color.White)
        }
        Text(b.stops.joinToString(" → "), style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 10.dp))
        Text(
            "${LocalDate.parse(b.startDate).format(DAY_MONTH_YEAR)} · ${b.vehicle} · ${b.groupSize} travellers",
            style = MaterialTheme.typography.bodySmall, color = Navy.copy(alpha = .75f), modifier = Modifier.padding(top = 4.dp),
        )
        Row(Modifier.fillMaxWidth().padding(top = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(cur.format(b.sellingPriceLkr), fontSize = 20.sp, style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
            Text("Details →", style = MaterialTheme.typography.labelMedium)
        }
    }
}

@Composable
private fun SavedList(saved: List<SavedQuote>, cur: CurrencyState, onReopen: (SavedQuote) -> Unit, onRemove: (SavedQuote) -> Unit) {
    if (saved.isEmpty()) {
        CgCard { Text("No saved quotes. Tap the bookmark on an estimate to keep it here.", color = Muted) }
        return
    }
    saved.forEach { q ->
        val savedAt = runCatching { LocalDateTime.parse(q.savedAt) }.getOrNull()
        val valid = savedAt == null || savedAt.plusDays(7).isAfter(LocalDateTime.now())
        CgCard(onClick = { onReopen(q) }) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Pill("Saved")
                Spacer(Modifier.width(8.dp))
                Tag(if (valid) "Valid 7 days" else "Price may have changed", IceBlue, DeepTeal)
                Spacer(Modifier.weight(1f))
                Box(Modifier.size(32.dp).clip(RoundedCornerShape(10.dp)).clickable(onClickLabel = "Delete saved quote") { onRemove(q) }, contentAlignment = Alignment.Center) {
                    Icon(Icons.Filled.DeleteOutline, "Delete", tint = Muted, modifier = Modifier.size(20.dp))
                }
            }
            val t = q.trip
            Text((listOf(t.pickup) + t.destinations + t.dropoff).joinToString(" → "), style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 10.dp))
            Text(
                "${LocalDate.parse(t.startDate).format(DAY_MONTH_YEAR)} · ${t.days} days · ${t.vehicle} · ${t.groupSize} travellers · ${q.season}",
                style = MaterialTheme.typography.bodySmall, color = Muted, modifier = Modifier.padding(top = 4.dp),
            )
            Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(cur.format(q.priceLkr), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                Text("Re-open estimate →", color = Teal, style = MaterialTheme.typography.labelMedium)
            }
        }
        Spacer(Modifier.height(12.dp))
    }
}
