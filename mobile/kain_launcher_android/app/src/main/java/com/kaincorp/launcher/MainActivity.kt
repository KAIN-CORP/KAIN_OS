package com.kaincorp.launcher

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.BatteryManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this)
        setContentView(webView)
        enableEdgeToEdge()

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = true
        }
        webView.webViewClient = WebViewClient()
        webView.webChromeClient = WebChromeClient()
        webView.addJavascriptInterface(KainAndroidBridge(this), "KainBridge")
        webView.loadUrl("file:///android_asset/kain_launcher.html")
    }

    override fun onBackPressed() {
        // Launchers stay on the Home Screen instead of exiting on Back
        webView.evaluateJavascript("window.kainGoHome && window.kainGoHome();", null)
    }

    private fun enableEdgeToEdge() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.setDecorFitsSystemWindows(false)
            window.insetsController?.let { ctrl ->
                ctrl.hide(WindowInsets.Type.statusBars() or WindowInsets.Type.navigationBars())
                ctrl.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            }
        } else {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    or View.SYSTEM_UI_FLAG_FULLSCREEN
            )
        }
    }

    class KainAndroidBridge(private val ctx: Context) {

        @JavascriptInterface
        fun getDeviceInfo(): String {
            val bm = ctx.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
            val battery = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
            val isTablet = ctx.resources.configuration.smallestScreenWidthDp >= 600
            return JSONObject().apply {
                put("formFactor", if (isTablet) "TABLET" else "PHONE")
                put("model", "${Build.MANUFACTURER} ${Build.MODEL}")
                put("androidVersion", Build.VERSION.RELEASE)
                put("battery", battery)
            }.toString()
        }

        @JavascriptInterface
        fun getInstalledApps(): String {
            val pm = ctx.packageManager
            val intent = Intent(Intent.ACTION_MAIN, null).addCategory(Intent.CATEGORY_LAUNCHER)
            val resolved = pm.queryIntentActivities(intent, PackageManager.MATCH_ALL)
            val arr = JSONArray()
            for (ri in resolved) {
                val pkg = ri.activityInfo.packageName
                if (pkg == ctx.packageName) continue
                arr.put(JSONObject().apply {
                    put("label", ri.loadLabel(pm).toString())
                    put("pkg", pkg)
                })
            }
            return arr.toString()
        }

        @JavascriptInterface
        fun launchPackage(pkg: String): Boolean {
            val launchIntent = ctx.packageManager.getLaunchIntentForPackage(pkg) ?: return false
            launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            ctx.startActivity(launchIntent)
            return true
        }

        @JavascriptInterface
        fun openHomeChooser() {
            val intent = Intent(Settings.ACTION_HOME_SETTINGS).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            ctx.startActivity(intent)
        }
    }
}
