package com.classnote.ai;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.os.Build;
import android.os.Bundle;

/**
 * 原生系统通知与 Android 16 实况通知（Live Updates）封装。
 */
public class LiveNotificationHelper {
    public static final String CHANNEL_ALERT = "classnote_alert_high";
    public static final String CHANNEL_LIVE = "classnote_live_updates";
    public static final int LIVE_NOTIF_ID = 1001;

    public static void ensureChannels(Context ctx) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;

        NotificationChannel alert = new NotificationChannel(
                CHANNEL_ALERT,
                "课前提醒",
                NotificationManager.IMPORTANCE_HIGH
        );
        alert.setDescription("上课前高优先级提醒通知与提示音");
        alert.enableVibration(true);
        alert.setVibrationPattern(new long[]{0, 180, 100, 220});
        alert.enableLights(true);
        alert.setLightColor(Color.parseColor("#D97757"));
        alert.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        AudioAttributes attrs = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
        alert.setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION), attrs);
        nm.createNotificationChannel(alert);

        NotificationChannel live = new NotificationChannel(
                CHANNEL_LIVE,
                "实况倒计时",
                NotificationManager.IMPORTANCE_DEFAULT
        );
        live.setDescription("锁屏与状态栏实况课程倒计时");
        live.setSound(null, null);
        live.enableVibration(false);
        live.setShowBadge(false);
        live.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        nm.createNotificationChannel(live);
    }

    public static Notification buildLiveNotification(
            Context ctx,
            String courseName,
            String subtitle,
            String shortChip,
            long targetEpochMs,
            int progressPct,
            boolean isOngoingClass
    ) {
        ensureChannels(ctx);
        Intent openIntent = new Intent(ctx, MainActivity.class);
        openIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(
                ctx,
                LIVE_NOTIF_ID,
                openIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        int clay = Color.parseColor("#D97757");
        String title = (isOngoingClass ? "上课中 · " : "即将上课 · ") + courseName;

        Notification.Builder builder = (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                ? new Notification.Builder(ctx, CHANNEL_LIVE)
                : new Notification.Builder(ctx);

        builder.setSmallIcon(R.drawable.ic_stat_spark)
                .setContentTitle(title)
                .setContentText(subtitle)
                .setSubText(isOngoingClass ? "上课中" : "课程倒计时")
                .setColor(clay)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setShowWhen(true)
                .setWhen(targetEpochMs)
                .setUsesChronometer(true)
                .setVisibility(Notification.VISIBILITY_PUBLIC)
                .setCategory(Notification.CATEGORY_PROGRESS)
                .setContentIntent(pi);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
            builder.setChronometerCountDown(true);
        }

        // Android 16 (API 36) 官方原生 Live Updates 实况胶囊与进度条
        if (Build.VERSION.SDK_INT >= 36) {
            try {
                Bundle liveExtras = new Bundle();
                liveExtras.putBoolean("android.requestPromotedOngoing", true);
                builder.addExtras(liveExtras);
                if (shortChip != null && !shortChip.isEmpty()) {
                    builder.setShortCriticalText(shortChip);
                }
                int clamped = Math.max(0, Math.min(100, progressPct));
                Notification.ProgressStyle style = new Notification.ProgressStyle()
                        .setProgress(clamped)
                        .addProgressSegment(new Notification.ProgressStyle.Segment(100).setColor(clay));
                builder.setStyle(style);
            } catch (Throwable ignored) {}
        } else {
            builder.setProgress(100, Math.max(0, Math.min(100, progressPct)), false);
        }

        return builder.build();
    }

    public static boolean postLiveNotification(
            Context ctx,
            String courseName,
            String subtitle,
            String shortChip,
            long targetEpochMs,
            int progressPct,
            boolean isOngoingClass
    ) {
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return false;
        Notification n = buildLiveNotification(
                ctx, courseName, subtitle, shortChip, targetEpochMs, progressPct, isOngoingClass
        );
        nm.notify(LIVE_NOTIF_ID, n);
        if (Build.VERSION.SDK_INT >= 36) {
            try {
                return n.hasPromotableCharacteristics();
            } catch (Throwable ignored) {}
        }
        return false;
    }

    public static void cancelLiveNotification(Context ctx) {
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) nm.cancel(LIVE_NOTIF_ID);
    }
}
