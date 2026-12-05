package com.example.travelbudgetprediction.notify

import com.example.travelbudgetprediction.CeylonGoApp
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/** Instant push from the CeylonGo server through Firebase Cloud Messaging. */
class PushService : FirebaseMessagingService() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        val c = (application as CeylonGoApp).container
        c.prefs.pushToken = token
        scope.launch { BookingUpdates.registerPush(c) }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val d = message.data
        val id = d["notification_id"]?.toLongOrNull() ?: return
        val c = (application as CeylonGoApp).container
        if (c.prefs.markShown(id)) {
            Notifier.show(this, id, d["booking_id"].orEmpty(), d["kind"].orEmpty(), d["title"].orEmpty(), d["body"].orEmpty())
        }
        c.bookingChanged.tryEmit(d["booking_id"].orEmpty())
    }
}
