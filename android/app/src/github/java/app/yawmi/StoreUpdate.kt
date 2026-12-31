package app.yawmi

import android.content.Context
import androidx.appcompat.app.AppCompatActivity

/** The GitHub build looks for a newer APK by itself (Updates.kt and the page), so there is no store to ask. */
@Suppress("UNUSED_PARAMETER")
class StoreUpdate(activity: AppCompatActivity) {
    fun check(found: (Int) -> Unit) {}
    fun start(otherwise: () -> Unit) = otherwise()

    companion object {
        fun available(ctx: Context): Int = 0
    }
}
