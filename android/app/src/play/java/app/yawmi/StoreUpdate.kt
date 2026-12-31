package app.yawmi

import android.content.Context
import android.util.Log
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.google.android.gms.tasks.Tasks
import com.google.android.play.core.appupdate.AppUpdateInfo
import com.google.android.play.core.appupdate.AppUpdateManager
import com.google.android.play.core.appupdate.AppUpdateManagerFactory
import com.google.android.play.core.appupdate.AppUpdateOptions
import com.google.android.play.core.appupdate.testing.FakeAppUpdateManager
import com.google.android.play.core.install.model.ActivityResult
import com.google.android.play.core.install.model.AppUpdateType
import com.google.android.play.core.install.model.UpdateAvailability
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * Asks Google Play itself whether this phone can get a newer version, and lets Play install it from inside the app.
 * Play is the only one asked, so nobody is told about a version that isn't on the store for them yet.
 */
class StoreUpdate(private val activity: AppCompatActivity) {
    private var otherwise: (() -> Unit)? = null
    private var continued = false

    private val launcher = activity.registerForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) { r ->
        if (r.resultCode == ActivityResult.RESULT_IN_APP_UPDATE_FAILED) otherwise?.invoke()
        otherwise = null
    }

    /** Calls [found] with the newer version's code, or 0. Says nothing when Play can't be asked (no network, no Play). */
    fun check(found: (Int) -> Unit) {
        manager(activity).appUpdateInfo.addOnSuccessListener(activity) { info ->
            // Play was installing it and was interrupted: carry on, once, so that nobody is kept out of the app
            if (info.updateAvailability() == UpdateAvailability.DEVELOPER_TRIGGERED_UPDATE_IN_PROGRESS) {
                if (!continued) {
                    continued = true
                    launch(manager(activity), info)
                }
            } else {
                found(newer(info))
            }
        }
    }

    /** Play's own update screen; [otherwise] when it can't be shown. */
    fun start(otherwise: () -> Unit) {
        val m = manager(activity)
        m.appUpdateInfo.addOnSuccessListener(activity) { info ->
            if (newer(info) > 0 && info.isUpdateTypeAllowed(AppUpdateType.IMMEDIATE)) {
                this.otherwise = otherwise
                if (!launch(m, info)) otherwise()
            } else {
                otherwise()
            }
        }.addOnFailureListener(activity) { otherwise() }
    }

    private fun launch(m: AppUpdateManager, info: AppUpdateInfo): Boolean = try {
        val ok = m.startUpdateFlowForResult(info, launcher, AppUpdateOptions.newBuilder(AppUpdateType.IMMEDIATE).build())
        if (m is FakeAppUpdateManager) Log.i("yawmi", "update screen shown: ${m.isImmediateFlowVisible}")
        ok
    } catch (e: Exception) {
        false
    }

    companion object {
        /** For the twice-a-day check; 0 when Play can't be asked. Waits, so never on the main thread. */
        fun available(ctx: Context): Int = try {
            newer(Tasks.await(manager(ctx).appUpdateInfo, 8, TimeUnit.SECONDS))
        } catch (e: Exception) {
            0
        }

        private fun newer(info: AppUpdateInfo) =
            if (info.updateAvailability() == UpdateAvailability.UPDATE_AVAILABLE) info.availableVersionCode() else 0

        /** The preview app isn't on Google Play: tools/alarm-check.sh gives it Google's pretend store with a version in it. */
        private fun manager(ctx: Context): AppUpdateManager {
            if (BuildConfig.BUILD_TYPE == "preview") {
                val v = try {
                    File(ctx.filesDir, "pretend-update").readText().trim().toInt()
                } catch (e: Exception) {
                    0
                }
                if (v > 0) return FakeAppUpdateManager(ctx).apply { setUpdateAvailable(v) }
            }
            return AppUpdateManagerFactory.create(ctx.applicationContext)
        }
    }
}
