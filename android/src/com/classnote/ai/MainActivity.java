package com.classnote.ai;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlarmManager;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.Settings;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    public static final String PREFS_NAME = "classnote_native_prefs";
    private static final int REQ_FILE_CHOOSER = 2001;
    private static final int REQ_NOTIF_PERM = 2002;
    private static final int REQ_CALENDAR_PERM = 2003;

    private FrameLayout rootContainer;
    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private final ExecutorService httpPool = Executors.newCachedThreadPool();

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        Window window = getWindow();
        int paperColor = Color.parseColor("#FAF9F5");
        window.setStatusBarColor(paperColor);
        window.setNavigationBarColor(paperColor);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.setDecorFitsSystemWindows(false);
            WindowInsetsController ctrl = window.getInsetsController();
            if (ctrl != null) {
                ctrl.setSystemBarsAppearance(
                        WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                                | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS,
                        WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                                | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
                );
            }
        } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            window.getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
            );
        }

        LiveNotificationHelper.ensureChannels(this);
        requestNotificationPermissionIfNeeded();

        // 原生安全区容器：自动避让状态栏、居中挖孔、底部手势条和软键盘
        rootContainer = new FrameLayout(this);
        rootContainer.setBackgroundColor(paperColor);

        webView = new WebView(this);
        webView.setBackgroundColor(paperColor);
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        rootContainer.addView(
                webView,
                new FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                )
        );

        rootContainer.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars()
                                | WindowInsets.Type.displayCutout()
                                | WindowInsets.Type.ime()
                );
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            } else {
                v.setPadding(
                        insets.getSystemWindowInsetLeft(),
                        insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(),
                        insets.getSystemWindowInsetBottom()
                );
                return insets.consumeSystemWindowInsets();
            }
        });

        setContentView(rootContainer);
        rootContainer.requestApplyInsets();

        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setAllowFileAccessFromFileURLs(true);
        ws.setAllowUniversalAccessFromFileURLs(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setUseWideViewPort(false);
        ws.setLoadWithOverviewMode(false);
        ws.setBuiltInZoomControls(false);
        ws.setDisplayZoomControls(false);
        ws.setTextZoom(100);

        webView.addJavascriptInterface(new AndroidBridge(this), "AndroidBridge");
        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(
                    WebView view,
                    ValueCallback<Uri[]> callback,
                    FileChooserParams params
            ) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = callback;
                try {
                    startActivityForResult(params.createIntent(), REQ_FILE_CHOOSER);
                    return true;
                } catch (Exception e) {
                    filePathCallback = null;
                    return false;
                }
            }
        });

        webView.loadUrl("file:///android_asset/www/index.html");
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (rootContainer != null) rootContainer.requestApplyInsets();
        if (webView != null) {
            webView.evaluateJavascript(
                    "(function(){ if(window.onAndroidResume) window.onAndroidResume(); })()", null
            );
        }
    }

    private void requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= 33) {
            if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTIF_PERM);
            }
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_FILE_CHOOSER && filePathCallback != null) {
            Uri[] results = WebChromeClient.FileChooserParams.parseResult(resultCode, data);
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (webView != null) {
            webView.evaluateJavascript(
                    "(function(){ if(window.onAndroidResume) window.onAndroidResume(); })()", null
            );
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null) {
            webView.evaluateJavascript(
                    "(function(){ return window.handleAndroidBack ? window.handleAndroidBack() : false; })()",
                    val -> {
                        if (!"true".equals(val)) MainActivity.super.onBackPressed();
                    }
            );
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        httpPool.shutdownNow();
        super.onDestroy();
    }

    public static void scheduleAlarmInternal(
            Context ctx, int reqCode, long triggerAtMillis, String title, String body
    ) {
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        Intent intent = new Intent(ctx, ReminderReceiver.class);
        intent.putExtra(ReminderReceiver.EXTRA_ID, reqCode);
        intent.putExtra(ReminderReceiver.EXTRA_TITLE, title);
        intent.putExtra(ReminderReceiver.EXTRA_BODY, body);
        PendingIntent pi = PendingIntent.getBroadcast(
                ctx, reqCode, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && !am.canScheduleExactAlarms()) {
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMillis, pi);
            } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMillis, pi);
            } else {
                am.setExact(AlarmManager.RTC_WAKEUP, triggerAtMillis, pi);
            }
        } catch (SecurityException se) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMillis, pi);
        }
    }

    public static void scheduleAlarmsFromJson(Context ctx, String alarmsJson) {
        try {
            JSONArray arr = new JSONArray(alarmsJson);
            for (int i = 0; i < arr.length(); i++) {
                JSONObject obj = arr.getJSONObject(i);
                int id = obj.optInt("id", 2000 + i);
                long triggerAt = obj.optLong("triggerAt", 0L);
                String title = obj.optString("title", "上课提醒");
                String body = obj.optString("body", "");
                if (triggerAt > System.currentTimeMillis() + 3000L) {
                    scheduleAlarmInternal(ctx, id, triggerAt, title, body);
                }
            }
        } catch (Throwable ignored) {}
    }

    public class AndroidBridge {
        private final MainActivity activity;

        AndroidBridge(MainActivity activity) {
            this.activity = activity;
        }

        @JavascriptInterface
        public void httpPostJsonAsync(String reqId, String urlStr, String authBearer, String jsonBody) {
            httpPool.execute(() -> {
                JSONObject respObj = new JSONObject();
                HttpURLConnection conn = null;
                long startNs = System.nanoTime();
                try {
                    URL url = new URL(urlStr);
                    conn = (HttpURLConnection) url.openConnection();
                    conn.setRequestMethod("POST");
                    conn.setConnectTimeout(15000);
                    conn.setReadTimeout(45000);
                    conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                    conn.setRequestProperty("Accept", "application/json");
                    if (authBearer != null && !authBearer.isEmpty()) {
                        conn.setRequestProperty("Authorization", "Bearer " + authBearer);
                    }

                    byte[] payload = jsonBody.getBytes(StandardCharsets.UTF_8);
                    try (OutputStream os = conn.getOutputStream()) {
                        os.write(payload);
                    }

                    int code = conn.getResponseCode();
                    InputStream is = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
                    StringBuilder sb = new StringBuilder();
                    if (is != null) {
                        try (BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
                            String line;
                            while ((line = br.readLine()) != null) sb.append(line).append('\n');
                        }
                    }
                    long ms = (System.nanoTime() - startNs) / 1_000_000L;
                    respObj.put("ok", code >= 200 && code < 300);
                    respObj.put("status", code);
                    respObj.put("ms", ms);
                    respObj.put("body", sb.toString().trim());
                } catch (Throwable t) {
                    try {
                        respObj.put("ok", false);
                        respObj.put("status", 0);
                        respObj.put("error", t.getMessage() != null ? t.getMessage() : t.getClass().getSimpleName());
                    } catch (Throwable ignored) {}
                } finally {
                    if (conn != null) conn.disconnect();
                }

                final String payloadStr = respObj.toString();
                activity.runOnUiThread(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript(
                                "window.__onNativeHttpResult && window.__onNativeHttpResult("
                                        + JSONObject.quote(reqId) + "," + JSONObject.quote(payloadStr) + ");",
                                null
                        );
                    }
                });
            });
        }

        @JavascriptInterface
        public String getSystemStatus() {
            JSONObject obj = new JSONObject();
            try {
                boolean notifOk = true;
                if (Build.VERSION.SDK_INT >= 33) {
                    notifOk = activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED;
                }
                boolean calOk = activity.checkSelfPermission(Manifest.permission.WRITE_CALENDAR) == PackageManager.PERMISSION_GRANTED
                        && activity.checkSelfPermission(Manifest.permission.READ_CALENDAR) == PackageManager.PERMISSION_GRANTED;
                boolean exactAlarmOk = true;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    AlarmManager am = (AlarmManager) activity.getSystemService(Context.ALARM_SERVICE);
                    exactAlarmOk = am != null && am.canScheduleExactAlarms();
                }
                boolean supportsPromoted = Build.VERSION.SDK_INT >= 36;
                boolean promotedOk = false;
                if (supportsPromoted) {
                    try {
                        NotificationManager nm = (NotificationManager) activity.getSystemService(Context.NOTIFICATION_SERVICE);
                        promotedOk = nm != null && nm.canPostPromotedNotifications();
                    } catch (Throwable ignored) {}
                }

                obj.put("sdkInt", Build.VERSION.SDK_INT);
                obj.put("notifOk", notifOk);
                obj.put("calOk", calOk);
                obj.put("exactAlarmOk", exactAlarmOk);
                obj.put("supportsPromoted", supportsPromoted);
                obj.put("promotedOk", promotedOk);
            } catch (Throwable ignored) {}
            return obj.toString();
        }

        @JavascriptInterface
        public void requestNotificationPermission() {
            if (Build.VERSION.SDK_INT >= 33 &&
                    activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                activity.requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTIF_PERM);
            } else {
                Intent intent = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS);
                intent.putExtra(Settings.EXTRA_APP_PACKAGE, activity.getPackageName());
                activity.startActivity(intent);
            }
        }

        @JavascriptInterface
        public void requestPromotedNotificationPermission() {
            try {
                if (Build.VERSION.SDK_INT >= 36) {
                    Intent intent = new Intent(Settings.ACTION_APP_NOTIFICATION_PROMOTION_SETTINGS);
                    intent.putExtra(Settings.EXTRA_APP_PACKAGE, activity.getPackageName());
                    activity.startActivity(intent);
                    return;
                }
            } catch (Throwable ignored) {}
            Intent fallback = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS);
            fallback.putExtra(Settings.EXTRA_APP_PACKAGE, activity.getPackageName());
            activity.startActivity(fallback);
        }

        @JavascriptInterface
        public void requestCalendarPermission() {
            activity.requestPermissions(
                    new String[]{Manifest.permission.READ_CALENDAR, Manifest.permission.WRITE_CALENDAR},
                    REQ_CALENDAR_PERM
            );
        }

        @JavascriptInterface
        public void requestExactAlarmPermission() {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                Intent intent = new Intent(
                        Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,
                        Uri.parse("package:" + activity.getPackageName())
                );
                activity.startActivity(intent);
            }
        }

        @JavascriptInterface
        public void updateLiveNotification(
                String courseName,
                String subtitle,
                String shortChip,
                long targetEpochMs,
                int progressPct,
                boolean isOngoing
        ) {
            LiveNotificationHelper.postLiveNotification(
                    activity, courseName, subtitle, shortChip, targetEpochMs, progressPct, isOngoing
            );
        }

        @JavascriptInterface
        public void cancelLiveNotification() {
            LiveNotificationHelper.cancelLiveNotification(activity);
        }

        @JavascriptInterface
        public void syncWeeklyAlarms(String alarmsJson) {
            activity.getSharedPreferences(PREFS_NAME, MODE_PRIVATE).edit()
                    .putString("saved_alarms_json", alarmsJson)
                    .apply();
            scheduleAlarmsFromJson(activity, alarmsJson);
        }

        @JavascriptInterface
        public String syncToSystemCalendar(String eventsJson) {
            if (activity.checkSelfPermission(Manifest.permission.WRITE_CALENDAR) != PackageManager.PERMISSION_GRANTED) {
                activity.requestPermissions(
                        new String[]{Manifest.permission.READ_CALENDAR, Manifest.permission.WRITE_CALENDAR},
                        REQ_CALENDAR_PERM
                );
                return "{\"ok\":false,\"needPermission\":true,\"error\":\"请先允许日历权限，授权后再次点击即可同步\"}";
            }
            return CalendarSyncHelper.syncEventsToSystemCalendar(activity, eventsJson).toString();
        }

        @JavascriptInterface
        public void exportIcs(String filename, String content) {
            try {
                byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.Downloads.DISPLAY_NAME, filename);
                    values.put(MediaStore.Downloads.MIME_TYPE, "text/calendar");
                    values.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                    Uri uri = activity.getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                    if (uri != null) {
                        try (OutputStream out = activity.getContentResolver().openOutputStream(uri)) {
                            if (out != null) out.write(bytes);
                        }
                        Intent viewIntent = new Intent(Intent.ACTION_VIEW);
                        viewIntent.setDataAndType(uri, "text/calendar");
                        viewIntent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                        try {
                            activity.startActivity(Intent.createChooser(viewIntent, "选择日历导入课表"));
                        } catch (Throwable e) {
                            activity.runOnUiThread(() -> Toast.makeText(activity, "已保存到「下载」目录：" + filename, Toast.LENGTH_LONG).show());
                        }
                    }
                } else {
                    File dir = activity.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                    if (dir != null) {
                        File outFile = new File(dir, filename);
                        try (FileOutputStream fos = new FileOutputStream(outFile)) {
                            fos.write(bytes);
                        }
                        activity.runOnUiThread(() -> Toast.makeText(activity, "已导出：" + outFile.getAbsolutePath(), Toast.LENGTH_LONG).show());
                    }
                }
            } catch (Throwable e) {
                activity.runOnUiThread(() -> Toast.makeText(activity, "导出失败：" + e.getMessage(), Toast.LENGTH_SHORT).show());
            }
        }
    }
}
