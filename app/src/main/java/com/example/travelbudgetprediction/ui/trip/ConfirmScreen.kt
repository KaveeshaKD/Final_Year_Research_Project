package com.example.travelbudgetprediction.ui.trip

import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CtaButton
import com.example.travelbudgetprediction.ui.components.CurrencyButton
import com.example.travelbudgetprediction.ui.components.ErrorCard
import com.example.travelbudgetprediction.ui.components.GhostButton
import com.example.travelbudgetprediction.ui.components.InfoRow
import com.example.travelbudgetprediction.ui.components.SectionLabel
import com.example.travelbudgetprediction.ui.components.TopBar
import com.example.travelbudgetprediction.ui.theme.Line
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Orange
import com.example.travelbudgetprediction.ui.theme.Sky
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import java.time.LocalDate

private val PAYMENTS = listOf("Pay on arrival" to "Pay on arrival", "Card - 20% deposit now" to "Card – 20% deposit now")

@Composable
fun ConfirmScreen(vm: TripViewModel, onBack: () -> Unit, onEditTrip: () -> Unit, onBooked: (String) -> Unit) {
    val f by vm.form.collectAsStateWithLifecycle()
    val est by vm.estimate.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    val profile by vm.profile.collectAsStateWithLifecycle()
    val ui by vm.booking.collectAsStateWithLifecycle()
    val p = (est as? EstimateState.Ready)?.prediction

    var name by rememberSaveable { mutableStateOf(profile.name) }
    var email by rememberSaveable { mutableStateOf(profile.email) }
    var phone by rememberSaveable { mutableStateOf(profile.phone) }
    var flight by rememberSaveable { mutableStateOf("") }
    var country by rememberSaveable { mutableStateOf(profile.country) }
    var pay by rememberSaveable { mutableStateOf(PAYMENTS[0].first) }
    var tried by rememberSaveable { mutableStateOf(false) }

    val nameErr = tried && name.isBlank()
    val emailErr = tried && !email.trim().matches(Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"))

    LaunchedEffect(ui.done) { ui.done?.let { onBooked(it.id) } }

    Column(
        Modifier.fillMaxSize().statusBarsPadding().imePadding().verticalScroll(rememberScrollState())
            .padding(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 40.dp),
    ) {
        TopBar("Confirm Booking", onBack) { CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() } }
        Spacer(Modifier.height(16.dp))
        CgCard(color = Navy, contentColor = Color.White) {
            Text("Your trip", style = MaterialTheme.typography.labelMedium, color = Sky)
            Text(f.stops.joinToString(" → "), style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(vertical = 4.dp))
            Text(
                "${f.startDate.format(DAY_MONTH_YEAR)} · ${f.days} days · ${f.vehicle} · ${f.groupSize} travellers",
                style = MaterialTheme.typography.bodySmall, color = Sky,
            )
            Row(Modifier.fillMaxWidth().padding(top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Transport total", style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                Text(p?.let { cur.format(it.sellingPriceLkr) } ?: "…", color = Sun, fontSize = 24.sp, fontWeight = FontWeight.ExtraBold)
            }
        }

        Field("Lead traveller", name, { name = it }, error = if (nameErr) "Enter the lead traveller's name" else null)
        Field("Email (to find your bookings)", email, { email = it }, KeyboardType.Email, if (emailErr) "Enter a valid email" else null)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Column(Modifier.weight(1f)) { Field("Phone / WhatsApp", phone, { phone = it }, KeyboardType.Phone) }
            Column(Modifier.weight(1f)) { Field("Flight no.", flight, { flight = it }) }
        }
        Field("Country", country, { country = it })

        Row(Modifier.fillMaxWidth().padding(top = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Pickup & drop-off", style = MaterialTheme.typography.labelMedium, color = Muted, modifier = Modifier.weight(1f))
            Text("Edit", color = Teal, style = MaterialTheme.typography.labelMedium, modifier = Modifier.clickable(onClick = onEditTrip).padding(4.dp))
        }
        CgCard(Modifier.padding(top = 6.dp), padding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
            InfoRow("Pickup", f.pickup, labelContent = { Dot("Pickup", Teal) })
            InfoRow("Drop-off", f.dropoff, last = true, labelContent = { Dot("Drop-off", Orange) })
        }

        SectionLabel("Payment")
        PAYMENTS.forEach { (value, label) ->
            CgCard(Modifier.padding(bottom = 8.dp), padding = PaddingValues(horizontal = 8.dp, vertical = 4.dp), onClick = { pay = value }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    RadioButton(selected = pay == value, onClick = { pay = value }, colors = RadioButtonDefaults.colors(selectedColor = Teal))
                    Text(label, style = MaterialTheme.typography.titleSmall)
                }
            }
        }
        Text(
            "Our team confirms the final price within 2 hours. Free cancellation up to 72 hours before pickup.",
            style = MaterialTheme.typography.bodySmall, color = Muted, modifier = Modifier.padding(vertical = 8.dp),
        )
        ui.error?.let { ErrorCard(it); Spacer(Modifier.height(10.dp)) }
        CtaButton(
            "Confirm booking · " + (p?.let { cur.format(it.sellingPriceLkr) } ?: ""),
            onClick = {
                tried = true
                val okEmail = email.trim().matches(Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"))
                if (name.isNotBlank() && okEmail) vm.book(name, email, phone, flight, country, pay)
            },
            color = Orange, enabled = p != null, loading = ui.submitting,
        )
    }
}

@Composable
private fun Dot(label: String, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(9.dp).clip(CircleShape).background(color))
        Spacer(Modifier.width(8.dp))
        Text(label, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun Field(label: String, value: String, onChange: (String) -> Unit, type: KeyboardType = KeyboardType.Text, error: String? = null) {
    SectionLabel(label)
    OutlinedTextField(
        value, onChange, singleLine = true, isError = error != null,
        supportingText = error?.let { { Text(it) } },
        keyboardOptions = KeyboardOptions(keyboardType = type),
        shape = RoundedCornerShape(16.dp), modifier = Modifier.fillMaxWidth(),
        textStyle = MaterialTheme.typography.titleSmall,
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = Color.White, unfocusedContainerColor = Color.White,
            unfocusedBorderColor = Line, focusedBorderColor = Teal,
        ),
    )
}

@Composable
fun SuccessScreen(vm: TripViewModel, onView: (String) -> Unit, onHome: () -> Unit) {
    val ui by vm.booking.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val access = com.example.travelbudgetprediction.notify.rememberNotificationAccess()
    // Ask once to send a notification when staff answer, and start checking for their answer.
    androidx.compose.runtime.LaunchedEffect(Unit) {
        com.example.travelbudgetprediction.notify.BookingUpdates.schedule(ctx, soon = true)
        if (!access.allowed && android.os.Build.VERSION.SDK_INT >= 33) access.ask()
    }
    val b = ui.done ?: return
    Column(
        Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp, vertical = 40.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(Modifier.height(40.dp))
        Box(
            Modifier.size(142.dp).clip(CircleShape).background(Sun.copy(alpha = .2f)).padding(16.dp).clip(CircleShape).background(Sun),
            contentAlignment = Alignment.Center,
        ) { Icon(Icons.Filled.Check, null, Modifier.size(54.dp), tint = Navy) }
        Text("Booking request sent!", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(top = 30.dp, bottom = 6.dp))
        Text("Reference ${b.id}", color = Muted, style = MaterialTheme.typography.bodyLarge)
        Row(Modifier.fillMaxWidth().padding(top = 24.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Booking summary", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
            CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() }
        }
        CgCard(padding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
            InfoRow("Pickup", b.pickup)
            InfoRow("Drop-off", b.dropoff)
            InfoRow("Start", LocalDate.parse(b.startDate).format(DAY_MONTH_YEAR))
            InfoRow("Vehicle", "${b.vehicle} · ${b.groupSize} pax")
            InfoRow("Total", cur.format(b.sellingPriceLkr), last = true)
        }
        Text(
            "CeylonGo staff will check a vehicle and driver are free and confirm your booking, usually within a few hours. " +
                if (access.allowed) "We'll send you a notification as soon as they answer." else "Turn on notifications to hear as soon as they answer, or check My Trips.",
            style = MaterialTheme.typography.bodySmall, color = Muted, textAlign = TextAlign.Center, modifier = Modifier.padding(vertical = 14.dp),
        )
        if (!access.allowed) {
            GhostButton("Turn on notifications", access.ask)
            Spacer(Modifier.height(10.dp))
        }
        CtaButton("View booking", { onView(b.id) })
        Spacer(Modifier.height(10.dp))
        GhostButton("Back to home", onHome)
    }
}
