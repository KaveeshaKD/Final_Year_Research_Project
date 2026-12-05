package com.example.travelbudgetprediction.notify

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.example.travelbudgetprediction.AppContainer
import com.example.travelbudgetprediction.CeylonGoApp
import com.example.travelbudgetprediction.data.DeviceRequest
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import java.util.concurrent.TimeUnit

/**
 * Booking updates for the tourist (confirmed, declined, driver assigned).
 *
 * With Firebase set up, the server pushes them instantly (PushService). Without it, and as a
 * safety net, the app asks the server for new ones:
 *  - when the app is opened,
 *  - about every minute while a booking is waiting for staff to confirm it,
 *  - every 15 minutes in the background.
 */
object BookingUpdates {
    private const val FAST = "booking-updates-fast"
    private const val PERIODIC = "booking-updates"
    private val online = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

    /** Asks the server for new notifications and shows them. Returns true if a booking is still pending. */
    suspend fun check(ctx: Context, c: AppContainer): Boolean {
        val email = c.prefs.profile.value.email.trim()
        if (email.isEmpty()) return false
        registerPush(c)
        val news = c.repo.api.notifications(email, c.prefs.lastNotificationId)
        for (n in news) {
            if (c.prefs.markShown(n.id)) Notifier.show(ctx, n.id, n.bookingId, n.kind, n.title, n.body)
            c.bookingChanged.tryEmit(n.bookingId)
        }
        return c.repo.api.bookings(email).any { it.status == "Pending" }
    }

    /** Schedules the background checks (safe to call often). */
    fun schedule(ctx: Context, soon: Boolean = false) {
        val wm = WorkManager.getInstance(ctx)
        wm.enqueueUniquePeriodicWork(
            PERIODIC, ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<UpdatesWorker>(15, TimeUnit.MINUTES).setConstraints(online).build(),
        )
        if (soon) checkAgainIn(ctx, 60)
    }

    internal fun checkAgainIn(ctx: Context, seconds: Long) {
        WorkManager.getInstance(ctx).enqueueUniqueWork(
            FAST, ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<UpdatesWorker>().setInitialDelay(seconds, TimeUnit.SECONDS)
                .setInputData(androidx.work.workDataOf("fast" to true)).setConstraints(online).build(),
        )
    }

    /** Firebase push: send this phone's token to the server for the tourist's email. */
    suspend fun registerPush(c: AppContainer) {
        val token = c.prefs.pushToken ?: return
        val email = c.prefs.profile.value.email.trim().lowercase()
        if (email.isEmpty() || c.prefs.pushRegisteredFor == "$email|$token") return
        runCatching { c.repo.api.registerDevice(DeviceRequest(token, email)) }
            .onSuccess { if (it.isSuccessful) c.prefs.pushRegisteredFor = "$email|$token" }
    }

    /** Gets the Firebase token when the app has a google-services.json; otherwise does nothing. */
    fun startPush(ctx: Context, c: AppContainer) {
        if (FirebaseApp.getApps(ctx).isEmpty()) return
        runCatching {
            FirebaseMessaging.getInstance().token.addOnSuccessListener { t -> if (t != null) c.prefs.pushToken = t }
        }
    }
}

class UpdatesWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result {
        val c = (applicationContext as CeylonGoApp).container
        val pending = runCatching { BookingUpdates.check(applicationContext, c) }.getOrElse {
            // Server not reachable: try again later, the fast check keeps going.
            if (inputData.getBoolean("fast", false)) BookingUpdates.checkAgainIn(applicationContext, 120)
            return Result.success()
        }
        // Keep checking every minute while staff have not answered a booking yet.
        if (pending) BookingUpdates.checkAgainIn(applicationContext, 60)
        return Result.success()
    }
}
