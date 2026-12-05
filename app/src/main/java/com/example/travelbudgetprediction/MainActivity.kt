package com.example.travelbudgetprediction

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.example.travelbudgetprediction.notify.Notifier
import com.example.travelbudgetprediction.ui.CeylonGoNav
import kotlinx.coroutines.flow.MutableStateFlow
import com.example.travelbudgetprediction.ui.theme.TravelBudgetPredictionTheme

class MainActivity : ComponentActivity() {
    /** Booking to open because the tourist tapped its notification. */
    private val openBooking = MutableStateFlow<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) openBooking.value = intent.getStringExtra(Notifier.EXTRA_BOOKING)
        enableEdgeToEdge()
        val container = (application as CeylonGoApp).container
        setContent {
            TravelBudgetPredictionTheme {
                CeylonGoNav(container, openBooking)
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        intent.getStringExtra(Notifier.EXTRA_BOOKING)?.let { openBooking.value = it }
    }
}
