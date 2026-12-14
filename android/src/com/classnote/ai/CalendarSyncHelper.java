package com.classnote.ai;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.CalendarContract;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.TimeZone;

/**
 * 原生 CalendarContract 写入工具：
 * 一键将整学期课表与课前闹钟直接写入 vivo 原生系统日历，
 * 由 OriginOS 官方原子岛在课前自动接管上岛、锁屏卡片与熄屏提醒（零厂商白名单门槛）。
 */
public class CalendarSyncHelper {
    private static final String SYNC_TAG = "[课小助同步]";

    private static long findPrimaryCalendarId(ContentResolver cr) {
        String[] projection = new String[]{
                CalendarContract.Calendars._ID,
                CalendarContract.Calendars.IS_PRIMARY,
                CalendarContract.Calendars.VISIBLE
        };
        try (Cursor c = cr.query(CalendarContract.Calendars.CONTENT_URI, projection, null, null, null)) {
            if (c == null) return -1L;
            long fallbackId = -1L;
            while (c.moveToNext()) {
                long id = c.getLong(0);
                int primary = c.getInt(1);
                int visible = c.getInt(2);
                if (fallbackId == -1L && visible == 1) fallbackId = id;
                if (primary == 1) return id;
            }
            return fallbackId;
        }
    }

    public static JSONObject syncEventsToSystemCalendar(Context ctx, String eventsJson) {
        JSONObject result = new JSONObject();
        try {
            ContentResolver cr = ctx.getContentResolver();
            long calId = findPrimaryCalendarId(cr);
            if (calId < 0) {
                result.put("ok", false);
                result.put("error", "未找到可写入的系统日历账户，请先打开一次手机自带「日历」应用。");
                return result;
            }

            // 清理此前由课小助写入的旧日程，避免重复
            cr.delete(
                    CalendarContract.Events.CONTENT_URI,
                    CalendarContract.Events.DESCRIPTION + " LIKE ?",
                    new String[]{"%" + SYNC_TAG + "%"}
            );

            JSONArray arr = new JSONArray(eventsJson);
            String tz = TimeZone.getDefault().getID();
            int inserted = 0;

            for (int i = 0; i < arr.length(); i++) {
                JSONObject ev = arr.getJSONObject(i);
                ContentValues cv = new ContentValues();
                cv.put(CalendarContract.Events.CALENDAR_ID, calId);
                cv.put(CalendarContract.Events.TITLE, ev.optString("title", "课程提醒"));
                cv.put(CalendarContract.Events.EVENT_LOCATION, ev.optString("location", ""));
                cv.put(CalendarContract.Events.DESCRIPTION, ev.optString("description", "") + "\n" + SYNC_TAG);
                cv.put(CalendarContract.Events.DTSTART, ev.optLong("startMs"));
                cv.put(CalendarContract.Events.DTEND, ev.optLong("endMs"));
                cv.put(CalendarContract.Events.EVENT_TIMEZONE, tz);

                Uri uri = cr.insert(CalendarContract.Events.CONTENT_URI, cv);
                if (uri != null) {
                    long eventId = Long.parseLong(uri.getLastPathSegment());
                    int remindMin = ev.optInt("remindMinutes", 15);
                    if (remindMin > 0) {
                        ContentValues rem = new ContentValues();
                        rem.put(CalendarContract.Reminders.EVENT_ID, eventId);
                        rem.put(CalendarContract.Reminders.MINUTES, remindMin);
                        rem.put(CalendarContract.Reminders.METHOD, CalendarContract.Reminders.METHOD_ALERT);
                        cr.insert(CalendarContract.Reminders.CONTENT_URI, rem);
                    }
                    inserted++;
                }
            }

            result.put("ok", true);
            result.put("count", inserted);
            return result;
        } catch (Throwable t) {
            try {
                result.put("ok", false);
                result.put("error", t.getMessage());
            } catch (Throwable ignored) {}
            return result;
        }
    }
}
