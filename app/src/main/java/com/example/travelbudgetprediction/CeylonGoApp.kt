package com.example.travelbudgetprediction

import android.app.Application
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import com.example.travelbudgetprediction.data.CurrencyRepo
import com.example.travelbudgetprediction.data.Prefs
import com.example.travelbudgetprediction.data.Repository
import com.example.travelbudgetprediction.notify.BookingUpdates
import com.example.travelbudgetprediction.notify.Notifier
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.launch
import org.osmdroid.config.Configuration
import java.io.File

/** Simple manual dependency container, created once per app process. */
class AppContainer(app: Application) {
    val prefs = Prefs(app)
    val repo = Repository(prefs)
    val currency = CurrencyRepo(prefs)
    /** Booking ids that changed on the server (a notification arrived); open screens reload them. */
    val bookingChanged = MutableSharedFlow<String>(extraBufferCapacity = 8)
}

class CeylonGoApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        // OpenStreetMap tiles: identify the app and keep the tile cache in app storage.
        Configuration.getInstance().apply {
            userAgentValue = BuildConfig.APPLICATION_ID
            osmdroidBasePath = File(filesDir, "osmdroid")
            osmdroidTileCache = File(cacheDir, "osmdroid-tiles")
        }

        // Booking updates: notification channel, Firebase push (if set up) and background checks.
        Notifier.createChannel(this)
        BookingUpdates.startPush(this, container)
        BookingUpdates.schedule(this)
        // Each time the app comes to the front, check at once (and keep checking while a booking is pending).
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
        ProcessLifecycleOwner.get().lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStart(owner: LifecycleOwner) {
                scope.launch {
                    val pending = runCatching { BookingUpdates.check(this@CeylonGoApp, container) }.getOrDefault(false)
                    if (pending) BookingUpdates.schedule(this@CeylonGoApp, soon = true)
                }
            }
        })
    }
}
