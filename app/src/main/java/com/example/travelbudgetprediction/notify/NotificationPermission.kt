package com.example.travelbudgetprediction.notify

import android.Manifest
import android.content.Intent
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.LifecycleResumeEffect

/** Whether booking notifications may be shown, and a function that asks the tourist to allow them. */
class NotificationAccess(val allowed: Boolean, val ask: () -> Unit)

@Composable
fun rememberNotificationAccess(): NotificationAccess {
    val ctx = LocalContext.current
    var allowed by remember { mutableStateOf(Notifier.allowed(ctx)) }
    var askedOnce by remember { mutableStateOf(false) }
    // Re-check when coming back from the system settings.
    LifecycleResumeEffect(Unit) { allowed = Notifier.allowed(ctx); onPauseOrDispose { } }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed = Notifier.allowed(ctx) }
    return NotificationAccess(allowed) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU && !askedOnce) {
            askedOnce = true
            launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            // Already refused once (Android won't ask again) or turned off: open the app's notification settings.
            ctx.startActivity(
                Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, ctx.packageName)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
        }
    }
}
