package app.yawmi

import android.Manifest
import android.annotation.SuppressLint
import android.app.NotificationManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.net.Uri
import android.os.Build
import android.graphics.BitmapFactory
import android.os.Bundle
import android.util.Base64
import android.os.PowerManager
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.content.pm.PackageInfoCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.print.PrintHelper
import androidx.webkit.WebViewAssetLoader
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId
import java.util.Locale
import java.util.concurrent.atomic.AtomicReference

class MainActivity : AppCompatActivity() {
    private lateinit var web: WebView
    private lateinit var root: FrameLayout
    private var changeListener: ((String) -> Unit)? = null
    private val store = StoreUpdate(this)

    /** Adhkar asked for by a notification, until the page picks it up (startAt). */
    private val openAdhkar = AtomicReference("")

    private fun takeAdhkar(i: Intent?) {
        val which = i?.getStringExtra(EXTRA_ADHKAR) ?: return
        i.removeExtra(EXTRA_ADHKAR)
        // reopened from the recent apps list: the old notification's request is over
        if (which !in Adhkar.NAMES || i.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0) return
        openAdhkar.set(which)
        NotificationManagerCompat.from(this).cancel(Scheduler.CODE_ADHKAR + if (which == "am") 0 else 1)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        takeAdhkar(intent)      // onResume follows, and the page asks for it there
    }

    private val scanLauncher = registerForActivityResult(ScanContract()) { r ->
        val c = r.contents
        js("window.onNativeScan&&window.onNativeScan(" + (if (c == null) "null" else JSONObject.quote(c)) + ")")
    }

    private val notifLauncher = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (!granted) openNotifSettings()
        js("window.onNativeStatus&&window.onNativeStatus()")
    }

    private val camLauncher = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        // refused for good: Android doesn't ask again, only the settings can allow it
        if (!granted && !shouldShowRequestPermissionRationale(Manifest.permission.CAMERA)) openAppDetails()
        js("window.onNativeStatus&&window.onNativeStatus()")
    }

    private val locLauncher = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) sendLocation() else js("window.onNativeLocation&&window.onNativeLocation(null)")
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) takeAdhkar(intent)
        Notifs.ensureChannels(this)
        web = WebView(this)
        web.setBackgroundColor(ContextCompat.getColor(this, R.color.bg))
        root = FrameLayout(this)
        root.setBackgroundColor(ContextCompat.getColor(this, R.color.bg))
        root.addView(web, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
        setContentView(root)
        // The app draws edge to edge (required from Android 15); keep the page clear of the system bars and keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val b = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime() or WindowInsetsCompat.Type.displayCutout())
            v.setPadding(b.left, b.top, b.right, b.bottom)
            WindowInsetsCompat.CONSUMED
        }

        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.allowFileAccess = false
        web.settings.allowContentAccess = false
        web.settings.textZoom = 100
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
                loader.shouldInterceptRequest(request.url)

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val u = request.url
                if (u.host == HOST) return false
                // only web links leave the app; intent:, file: and other schemes are ignored
                if (u.scheme != "https" && u.scheme != "http") return true
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, u))
                } catch (e: Exception) {
                    // no browser
                }
                return true
            }
        }
        web.addJavascriptInterface(Bridge(), "Android")
        // changes made by the widget, notification buttons or the alarm while the app is open
        val onChange: (String) -> Unit = { ev -> js("window.onNativeChange&&window.onNativeChange($ev)") }
        changeListener = onChange
        Store.listener = onChange

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                web.evaluateJavascript("(window.onNativeBack&&window.onNativeBack())?'1':'0'") { r ->
                    if (r?.contains("1") != true) {
                        isEnabled = false
                        onBackPressedDispatcher.onBackPressed()
                        isEnabled = true
                    }
                }
            }
        })

        web.loadUrl("https://$HOST/assets/index.html")
        Thread { Scheduler.rescheduleAll(this) }.start()
    }

    override fun onDestroy() {
        if (Store.listener === changeListener) Store.listener = null
        super.onDestroy()
    }

    override fun onStart() {
        super.onStart()
        visible = true
    }

    override fun onStop() {
        visible = false
        super.onStop()
    }

    override fun onResume() {
        super.onResume()
        // Something is ringing and its own screen didn't show (notifications off, or the phone hid it):
        // opening the app must always lead to the way to stop it.
        AlarmService.screen?.let { startActivity(it) }
        if (Scheduler.markOpened(this)) Thread { Scheduler.rescheduleAll(this) }.start()
        js("window.onNativeResume&&window.onNativeResume()")
    }

    private fun js(code: String) {
        runOnUiThread { if (::web.isInitialized) web.evaluateJavascript(code, null) }
    }

    private fun openNotifSettings() {
        try {
            startActivity(
                Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
            )
        } catch (e: Exception) {
            openAppDetails()
        }
    }

    private fun openAppDetails() {
        try {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
        } catch (e: Exception) {
            // nothing to open
        }
    }

    private fun open(intent: Intent) {
        runOnUiThread {
            try {
                startActivity(intent)
            } catch (e: Exception) {
                openAppDetails()
            }
        }
    }

    @SuppressLint("MissingPermission")
    private fun sendLocation() {
        val deliver = { l: Location? ->
            js(
                if (l == null) "window.onNativeLocation&&window.onNativeLocation(null)"
                else "window.onNativeLocation&&window.onNativeLocation({lat:${l.latitude},lng:${l.longitude}})"
            )
        }
        try {
            val lm = getSystemService(LocationManager::class.java)
            val last = listOf(
                LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER, LocationManager.PASSIVE_PROVIDER
            ).mapNotNull { p ->
                try {
                    lm.getLastKnownLocation(p)
                } catch (e: Exception) {
                    null
                }
            }.maxByOrNull { it.time }
            if (last != null) {
                deliver(last)
                return
            }
            if (Build.VERSION.SDK_INT >= 30 && lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER)) {
                lm.getCurrentLocation(LocationManager.NETWORK_PROVIDER, null, mainExecutor) { l -> deliver(l) }
                return
            }
        } catch (e: Exception) {
            // fall through
        }
        deliver(null)
    }

    inner class Bridge {
        private val ctx get() = this@MainActivity

        @JavascriptInterface
        fun load(): String = Store.read(ctx)

        /** Returns false if the document was rejected; the app then keeps its copy and tells the user. */
        @JavascriptInterface
        fun save(json: String): Boolean {
            if (!Store.write(ctx, json)) return false
            Scheduler.rescheduleAll(ctx)
            return true
        }

        /** Dates of the daily snapshots, newest first, as a JSON array. */
        @JavascriptInterface
        fun snapshots(): String = org.json.JSONArray(Store.snapshots(ctx)).toString()

        @JavascriptInterface
        fun restore(date: String): Boolean {
            val ok = Store.restore(ctx, date)
            if (ok) Scheduler.rescheduleAll(ctx)
            return ok
        }

        /** The last crash ("Type at File.kt:line"), once; "" if none. */
        @JavascriptInterface
        fun startAt(): String = openAdhkar.getAndSet("")

        @JavascriptInterface
        fun lastCrash(): String = Crash.take(ctx)

        /** How the Fajr alarm ended since the last time the page asked, once. */
        @JavascriptInterface
        fun alarmLog(): String = AlarmLog.take(ctx)

        /** The country of the mobile network (or the SIM), like "EG"; "" without one. Needs no permission. */
        @JavascriptInterface
        fun country(): String = try {
            val tm = getSystemService(android.telephony.TelephonyManager::class.java)
            tm.networkCountryIso.ifBlank { tm.simCountryIso }.uppercase(Locale.US)
        } catch (e: Exception) {
            ""
        }

        @JavascriptInterface
        fun prayerTimes(date: String): String {
            val d = try {
                LocalDate.parse(date)
            } catch (e: Exception) {
                LocalDate.now()
            }
            val o = JSONObject()
            Scheduler.times(Store.settings(ctx), d, ZoneId.systemDefault()).forEach { (k, v) ->
                o.put(k, String.format(Locale.US, "%02d:%02d", v / 60, v % 60))
            }
            return o.toString()
        }

        @JavascriptInterface
        fun status(): String {
            val o = JSONObject()
            o.put("notifications", Notifs.canPost(ctx) && !Notifs.alarmBlocked(ctx))
            o.put("exact", Scheduler.canExact(ctx))
            o.put(
                "fullScreen",
                if (Build.VERSION.SDK_INT >= 34) getSystemService(NotificationManager::class.java).canUseFullScreenIntent()
                else true
            )
            o.put("battery", getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName))
            o.put(
                "camera",
                ContextCompat.checkSelfPermission(ctx, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
            )
            val pi = packageManager.getPackageInfo(packageName, 0)
            o.put("version", pi.versionName ?: "")
            o.put("versionCode", PackageInfoCompat.getLongVersionCode(pi))
            o.put("nextAlarm", Scheduler.nextAlarm(ctx))
            o.put("selfUpdate", BuildConfig.SELF_UPDATE)
            return o.toString()
        }

        @JavascriptInterface
        fun requestNotifications() {
            runOnUiThread {
                if (Build.VERSION.SDK_INT >= 33 &&
                    ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) !=
                    PackageManager.PERMISSION_GRANTED
                ) {
                    notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                } else {
                    openNotifSettings()
                }
            }
        }

        /** The alarm scans while it rings, and a code made in the app never opened the camera before that. */
        @JavascriptInterface
        fun requestCamera() {
            runOnUiThread { camLauncher.launch(Manifest.permission.CAMERA) }
        }

        @JavascriptInterface
        fun openExactAlarmSettings() {
            if (Build.VERSION.SDK_INT >= 31) {
                open(Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:$packageName")))
            }
        }

        @JavascriptInterface
        fun openFullScreenSettings() {
            if (Build.VERSION.SDK_INT >= 34) {
                open(Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:$packageName")))
            }
        }

        /** The phone's date and time screen, to turn on automatic time and time zone. */
        @JavascriptInterface
        fun openDateSettings() {
            open(Intent(Settings.ACTION_DATE_SETTINGS))
        }

        @SuppressLint("BatteryLife")
        @JavascriptInterface
        fun requestBattery() {
            open(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName")))
        }

        @JavascriptInterface
        fun scanCode() {
            runOnUiThread {
                scanLauncher.launch(
                    ScanOptions()
                        .setPrompt("امسح الباركود أو الـ QR اللي في الحمام")
                        .setBeepEnabled(true)
                        .setOrientationLocked(false)
                )
            }
        }

        @JavascriptInterface
        fun testAlarm(seconds: Int) {
            Scheduler.testAlarm(ctx, seconds)
        }

        @JavascriptInterface
        fun requestLocation() {
            runOnUiThread {
                if (ContextCompat.checkSelfPermission(ctx, Manifest.permission.ACCESS_COARSE_LOCATION) ==
                    PackageManager.PERMISSION_GRANTED
                ) {
                    sendLocation()
                } else {
                    locLauncher.launch(Manifest.permission.ACCESS_COARSE_LOCATION)
                }
            }
        }

        @JavascriptInterface
        fun openUrl(url: String) {
            val u = Uri.parse(url)
            if (u.scheme != "https") return // the page only ever opens Play, GitHub and the web app
            open(Intent(Intent.ACTION_VIEW, u))
        }

        /** Google Play build: is there a newer version for this phone? The answer comes to onStoreUpdate. */
        @JavascriptInterface
        fun checkStoreUpdate() {
            runOnUiThread { store.check { v -> js("window.onStoreUpdate&&window.onStoreUpdate($v)") } }
        }

        @JavascriptInterface
        fun startStoreUpdate() {
            runOnUiThread { store.start { open(Intent(Intent.ACTION_VIEW, Uri.parse(Updates.PLAY))) } }
        }

        /** Status bar follows the in-app theme (which can differ from the system theme). */
        @JavascriptInterface
        fun setBars(color: String, light: Boolean) {
            runOnUiThread {
                try {
                    val c = android.graphics.Color.parseColor(color)
                    root.setBackgroundColor(c)
                    web.setBackgroundColor(c)
                    val ctl = WindowCompat.getInsetsController(window, window.decorView)
                    ctl.isAppearanceLightStatusBars = light
                    ctl.isAppearanceLightNavigationBars = light
                } catch (e: Exception) {
                    // keep the theme colors
                }
            }
        }

        /** Saves a PNG data URL from the page into the cache; null if it isn't one. */
        private fun pngFromDataUrl(dataUrl: String): java.io.File? {
            if (!dataUrl.startsWith("data:image/png;base64,")) return null
            return try {
                val bytes = Base64.decode(dataUrl.substringAfter(","), Base64.DEFAULT)
                val dir = java.io.File(cacheDir, "shared").apply { mkdirs() }
                java.io.File(dir, "yawmi-alarm-code.png").apply { writeBytes(bytes) }
            } catch (e: Exception) {
                null
            }
        }

        /** Opens the sink photo setup (experimental alarm method). */
        @JavascriptInterface
        fun photoSetup() {
            runOnUiThread { startActivity(Intent(this@MainActivity, PhotoSetupActivity::class.java)) }
        }

        @JavascriptInterface
        fun shareImage(dataUrl: String) {
            val f = pngFromDataUrl(dataUrl) ?: return
            runOnUiThread {
                try {
                    val uri = FileProvider.getUriForFile(this@MainActivity, "$packageName.files", f)
                    val i = Intent(Intent.ACTION_SEND).setType("image/png")
                        .putExtra(Intent.EXTRA_STREAM, uri)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    startActivity(Intent.createChooser(i, "ابعت كود المنبه"))
                } catch (e: Exception) {
                    // nothing to share with
                }
            }
        }

        @JavascriptInterface
        fun printImage(dataUrl: String) {
            val f = pngFromDataUrl(dataUrl) ?: return
            runOnUiThread {
                try {
                    val bmp = BitmapFactory.decodeFile(f.path) ?: return@runOnUiThread
                    PrintHelper(this@MainActivity).apply { scaleMode = PrintHelper.SCALE_MODE_FIT }
                        .printBitmap("كود منبه الفجر", bmp)
                } catch (e: Exception) {
                    // no print service on this phone
                }
            }
        }

        @JavascriptInterface
        fun share(text: String) {
            runOnUiThread {
                try {
                    val i = Intent(Intent.ACTION_SEND).setType("text/plain")
                        .putExtra(Intent.EXTRA_SUBJECT, "نسخة احتياطية من يومي")
                        .putExtra(Intent.EXTRA_TEXT, text)
                    startActivity(Intent.createChooser(i, "ابعت النسخة الاحتياطية"))
                } catch (e: Exception) {
                    // nothing to share with
                }
            }
        }

        @JavascriptInterface
        fun copy(text: String) {
            runOnUiThread {
                getSystemService(ClipboardManager::class.java)
                    .setPrimaryClip(ClipData.newPlainText("yawmi", text))
            }
        }
    }

    companion object {
        @Volatile
        var visible = false

        /** Notification extra: open the app on the "am" or "pm" adhkar. */
        const val EXTRA_ADHKAR = "adhkar"
        const val HOST = "appassets.androidplatform.net"
    }
}
