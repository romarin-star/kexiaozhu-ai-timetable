package com.classnote.ai;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        SharedPreferences sp = context.getSharedPreferences(MainActivity.PREFS_NAME, Context.MODE_PRIVATE);
        String savedAlarms = sp.getString("saved_alarms_json", "");
        if (savedAlarms != null && !savedAlarms.isEmpty()) {
            MainActivity.scheduleAlarmsFromJson(context, savedAlarms);
        }
    }
}
