package com.example.travelbudgetprediction.ui.bookings

import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CurrencyButton
import com.example.travelbudgetprediction.ui.components.ErrorCard
import com.example.travelbudgetprediction.ui.components.GhostButton
import com.example.travelbudgetprediction.ui.components.InfoRow
import com.example.travelbudgetprediction.data.RouteResult
import com.example.travelbudgetprediction.ui.components.mapRoute
import androidx.compose.runtime.produceState
import com.example.travelbudgetprediction.ui.components.RouteMap
import com.example.travelbudgetprediction.ui.components.Tag
import com.example.travelbudgetprediction.ui.components.TopBar
import com.example.travelbudgetprediction.ui.theme.Cream
import com.example.travelbudgetprediction.ui.theme.Danger
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.DeepTeal
import com.example.travelbudgetprediction.ui.theme.IceBlue
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Sky
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import com.example.travelbudgetprediction.data.stopDay
import com.example.travelbudgetprediction.ui.trip.DAY_MONTH_YEAR
import com.example.travelbudgetprediction.ui.trip.Itinerary
import com.example.travelbudgetprediction.ui.trip.ItineraryStop
import java.time.LocalDate
import kotlin.math.roundToInt

@Composable
fun BookingDetailScreen(vm: BookingsViewModel, id: String, onBack: () -> Unit) {
    val ui by vm.detail.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    var askCancel by rememberSaveable { mutableStateOf(false) }
    val ctx = LocalContext.current

    LaunchedEffect(id) { vm.open(id) }

    Column(
        Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState())
            .padding(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 40.dp),
    ) {
        TopBar(id, onBack) { CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() } }
        Spacer(Modifier.height(16.dp))
        val b = ui.booking?.takeIf { it.id == id }
        if (b == null) {
            if (ui.error != null) ErrorCard(ui.error!!) { vm.open(id) }
            else Box(Modifier.fillMaxWidth().height(200.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = Teal) }
            return@Column
        }
        val route by produceState<RouteResult?>(null, b.id) { value = vm.route(b.stops) }
        val legs = route?.legs.orEmpty()

        RouteMap(
            mapRoute(b.stops, route, vm::place),
            Modifier.fillMaxWidth().height(230.dp).clip(RoundedCornerShape(24.dp)),
            interactive = false,
        )
        Spacer(Modifier.height(12.dp))
        CgCard(padding = PaddingValues(horizontal = 18.dp, vertical = 4.dp)) {
            InfoRow("Status", "", labelContent = {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Status", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                    StatusTag(b, IceBlue)
                }
            })
            InfoRow("Start date", LocalDate.parse(b.startDate).format(DAY_MONTH_YEAR))
            InfoRow("Duration", "${b.days} days")
            InfoRow("Vehicle", "${b.vehicle} · ${b.groupSize} pax")
            InfoRow("Season", b.season)
            InfoRow("Distance", "${b.distanceKm.roundToInt()} km")
            InfoRow("Payment", b.paymentOption.replace(" - ", " – "))
            InfoRow("Total", cur.format(b.sellingPriceLkr), last = true)
        }

        // What CeylonGo staff said when they handled the request.
        if (b.status == "Pending" || b.clientMessage != null) {
            Spacer(Modifier.height(12.dp))
            val declined = b.status == "Declined"
            CgCard(color = if (b.status == "Pending") Cream else if (declined) Color(0xFFFFE3C7) else IceBlue) {
                Text(
                    when (b.status) {
                        "Pending" -> "Waiting for CeylonGo to confirm"
                        "Declined" -> "CeylonGo could not accept this booking"
                        else -> "Message from CeylonGo"
                    },
                    style = MaterialTheme.typography.titleSmall, color = if (declined) Danger else Navy,
                )
                Text(
                    b.clientMessage ?: "Our team checks a vehicle and driver are free and confirms your booking, usually within a few hours. You'll see their answer here.",
                    style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = 6.dp),
                )
                b.handledBy?.takeIf { b.status != "Pending" }?.let {
                    Text("— $it, CeylonGo", style = MaterialTheme.typography.bodySmall, color = Muted, modifier = Modifier.padding(top = 6.dp))
                }
            }
        }

        if (b.status != "Declined" && b.status != "Cancelled") {
            Spacer(Modifier.height(12.dp))
            CgCard(color = Navy, contentColor = Color.White) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    val initials = b.driverName?.split(" ")?.mapNotNull { it.firstOrNull()?.toString() }?.take(2)?.joinToString("") ?: "—"
                    Box(Modifier.size(46.dp).clip(CircleShape).background(Sun), contentAlignment = Alignment.Center) {
                        Text(initials, color = Navy, style = MaterialTheme.typography.titleSmall)
                    }
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(b.driverName ?: "Driver not assigned yet", style = MaterialTheme.typography.titleSmall)
                        Text(
                            if (b.driverName != null) "Your driver" + (b.vehicleDetail?.let { " · $it" } ?: "")
                            else "Driver details arrive 24 hours before pickup",
                            style = MaterialTheme.typography.bodySmall, color = Sky,
                        )
                    }
                    if (b.driverPhone != null) {
                        TextButton(onClick = { ctx.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:${b.driverPhone}"))) }) {
                            Text("Call", color = Sun)
                        }
                    } else Text(if (b.driverName != null) "Assigned" else "Pending", style = MaterialTheme.typography.bodySmall, color = Sky)
                }
            }
        }

        Spacer(Modifier.height(12.dp))
        CgCard {
            Text("Itinerary", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(12.dp))
            Itinerary(b.stops.mapIndexed { i, s ->
                val leg = legs.getOrNull(i)
                ItineraryStop(s, stopDay(i, b.stops.size, b.days), leg?.km, leg?.hours, leg?.end)
            })
        }

        Spacer(Modifier.height(16.dp))
        GhostButton(
            when {
                b.status == "Cancelled" || b.status == "Declined" -> b.status
                ui.cancelling -> "Cancelling…"
                b.status == "Pending" -> "Cancel request"
                else -> "Cancel booking"
            },
            { askCancel = true }, enabled = b.isUpcoming() && !ui.cancelling,
        )
        ui.error?.let { Spacer(Modifier.height(10.dp)); ErrorCard(it) }
    }

    if (askCancel) {
        AlertDialog(
            onDismissRequest = { askCancel = false },
            title = { Text("Cancel this booking?") },
            text = { Text("Free cancellation is available up to 72 hours before pickup.") },
            confirmButton = { TextButton(onClick = { askCancel = false; vm.cancel() }) { Text("Cancel booking", color = Danger) } },
            dismissButton = { TextButton(onClick = { askCancel = false }) { Text("Keep it") } },
        )
    }
}
