package com.example.travelbudgetprediction.ui.profile

import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import android.widget.Toast
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.AppContainer
import com.example.travelbudgetprediction.data.Profile
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CtaButton
import com.example.travelbudgetprediction.ui.components.FloatingNavBar
import com.example.travelbudgetprediction.ui.components.GhostButton
import com.example.travelbudgetprediction.ui.components.InfoRow
import com.example.travelbudgetprediction.ui.components.NavTab
import com.example.travelbudgetprediction.ui.components.SectionLabel
import com.example.travelbudgetprediction.ui.theme.Line
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Teal
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

@Composable
fun ProfileScreen(c: AppContainer, onPlan: () -> Unit, onTab: (NavTab) -> Unit) {
    val profile by c.prefs.profile.collectAsStateWithLifecycle()
    val cfg by c.repo.config.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var name by rememberSaveable { mutableStateOf(profile.name) }
    var email by rememberSaveable { mutableStateOf(profile.email) }
    var phone by rememberSaveable { mutableStateOf(profile.phone) }
    var country by rememberSaveable { mutableStateOf(profile.country) }
    var server by rememberSaveable { mutableStateOf(c.prefs.serverUrl) }
    var testing by rememberSaveable { mutableStateOf(false) }

    Box(Modifier.fillMaxSize()) {
        Column(
            Modifier.fillMaxSize().statusBarsPadding().imePadding().verticalScroll(rememberScrollState())
                .padding(start = 18.dp, end = 18.dp, top = 16.dp, bottom = 130.dp),
        ) {
            Text("Profile", style = MaterialTheme.typography.headlineMedium)
            Text("Your details fill in bookings and let us find your trips.", style = MaterialTheme.typography.bodySmall, color = Muted)

            Field("Full name", name, { name = it })
            Field("Email", email, { email = it }, KeyboardType.Email)
            Field("Phone / WhatsApp", phone, { phone = it }, KeyboardType.Phone)
            Field("Country", country, { country = it })
            Spacer(Modifier.height(16.dp))
            CtaButton("Save details", {
                c.prefs.saveProfile(Profile(name, email, phone, country))
                scope.launch { runCatching { com.example.travelbudgetprediction.notify.BookingUpdates.registerPush(c) } }
                Toast.makeText(ctx, "Details saved", Toast.LENGTH_SHORT).show()
            })

            val access = com.example.travelbudgetprediction.notify.rememberNotificationAccess()
            Text("Notifications", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 28.dp))
            Text(
                if (access.allowed) "On: we tell you when CeylonGo confirms or declines a booking and when your driver is assigned."
                else "Off: turn them on to hear when CeylonGo confirms your booking.",
                style = MaterialTheme.typography.bodySmall, color = Muted,
            )
            if (!access.allowed) {
                Spacer(Modifier.height(12.dp))
                GhostButton("Turn on notifications", access.ask)
            }

            Text("Server", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 28.dp))
            Text(
                "Address of the CeylonGo backend. With `adb reverse tcp:8000 tcp:8000`: http://127.0.0.1:8000/  ·  Emulator: http://10.0.2.2:8000/  ·  Phone on the same Wi-Fi: http://<laptop-IP>:8000/",
                style = MaterialTheme.typography.bodySmall, color = Muted,
            )
            Field("Server address", server, { server = it }, KeyboardType.Uri)
            Spacer(Modifier.height(12.dp))
            GhostButton(if (testing) "Connecting…" else "Save & test connection", {
                testing = true
                c.repo.changeServer(server)
                scope.launch {
                    val ok = c.repo.warmUp()
                    testing = false
                    Toast.makeText(ctx, if (ok) "Connected to the server" else "Can't reach $server", Toast.LENGTH_LONG).show()
                }
            }, enabled = !testing)

            if (cfg.model.isNotBlank()) {
                Spacer(Modifier.height(16.dp))
                CgCard(padding = PaddingValues(horizontal = 16.dp, vertical = 4.dp)) {
                    InfoRow("Prediction model", cfg.model)
                    InfoRow("Likely range", "±${cfg.rangePct.roundToInt()}%")
                    InfoRow("Company margin", "${(cfg.defaultMargin * 1000).roundToInt() / 10.0}%")
                    InfoRow("Company rate", "1 USD = Rs ${cfg.lkrPerUsd.roundToInt()}", last = true)
                }
            }
        }
        FloatingNavBar(NavTab.Profile, onTab, onPlan, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(horizontal = 18.dp, vertical = 16.dp))
    }
}

@Composable
private fun Field(label: String, value: String, onChange: (String) -> Unit, type: KeyboardType = KeyboardType.Text) {
    SectionLabel(label)
    OutlinedTextField(
        value, onChange, singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp),
        keyboardOptions = KeyboardOptions(keyboardType = type), textStyle = MaterialTheme.typography.titleSmall,
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = Color.White, unfocusedContainerColor = Color.White,
            unfocusedBorderColor = Line, focusedBorderColor = Teal,
        ),
    )
}
