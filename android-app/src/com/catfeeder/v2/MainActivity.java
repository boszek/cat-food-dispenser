package com.catfeeder.v2;

import android.Manifest;
import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * Native Android BLE Companion App for Outdoor Automatic Cat Food Dispenser v2.
 * Zero external library dependencies — crisp dark-mode Material UI.
 */
public class MainActivity extends Activity implements BleManager.Listener {
    private static final int REQ_BLE_PERMS = 101;
    private static final int REQ_ENABLE_BT = 102;

    // Color palette (dark slate)
    private static final int C_BG       = Color.parseColor("#0B1120");
    private static final int C_CARD     = Color.parseColor("#131C31");
    private static final int C_BORDER   = Color.parseColor("#1E293B");
    private static final int C_INPUT    = Color.parseColor("#0A1222");
    private static final int C_TEXT     = Color.parseColor("#F1F5F9");
    private static final int C_MUTED    = Color.parseColor("#94A3B8");
    private static final int C_ACCENT   = Color.parseColor("#38BDF8");
    private static final int C_BLUE_BTN = Color.parseColor("#0284C7");
    private static final int C_GREEN    = Color.parseColor("#16A34A");
    private static final int C_AMBER    = Color.parseColor("#D97706");
    private static final int C_RED      = Color.parseColor("#DC2626");
    private static final int C_SLATE    = Color.parseColor("#1E293B");

    private BleManager ble;

    // UI references
    private TextView tvStatusPill;
    private TextView tvJamBanner;
    private Button btnConnect;
    private Button btnSleep;
    private TextView tvBleTimer;
    private TextView tvNextFeed;

    private TextView tvBatPct;
    private TextView tvBatVolts;
    private TextView tvAdcRaw;
    private View vBatFill;
    private EditText etCalVolts;
    private Button btnCalibrate;
    private TextView tvCalFactor;

    private TextView tvPulseSummary;
    private SeekBar sbPulses;
    private final List<Button> pulseChips = new ArrayList<>();
    private final int[] pulseChipVals = {3, 6, 9, 12, 18};

    private EditText etHours;
    private EditText etMinutes;
    private final List<Button> intChips = new ArrayList<>();
    private final int[] intChipMins = {240, 360, 480, 720, 1440};

    private EditText etStallMs;
    private EditText etPwm;
    private Button btnResetTimer;
    private Button btnSave;

    private TextView tvStatLast;
    private TextView tvStatUnclogs;
    private TextView tvStatFeeds;
    private Button btnFeed;
    private Button btnStop;
    private TextView tvLog;

    private final SimpleDateFormat timeFmt = new SimpleDateFormat("HH:mm:ss", Locale.US);
    private final StringBuilder logBuf = new StringBuilder();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        ble = new BleManager(this, this);
        setContentView(buildUi());
        updatePulseLabel(6);
        setConnectedUi(false, false);
        appendLog("Ready. Hold feeder button 3s until 2x chirp, then tap Connect.");
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        if (ble != null) ble.disconnect();
    }

    // ===================== UI BUILDER =====================================
    private View buildUi() {
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(C_BG);
        scroll.setFillViewport(true);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(14), dp(14), dp(14), dp(28));

        // Edge-to-edge safe system bar padding (Android 15+ & Xiaomi punch-hole safe)
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int top = dp(14);
            int bot = dp(28);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                android.graphics.Insets sys = insets.getInsets(WindowInsets.Type.systemBars());
                top = sys.top + dp(10);
                bot = sys.bottom + dp(20);
            } else {
                top = insets.getSystemWindowInsetTop() + dp(10);
                bot = insets.getSystemWindowInsetBottom() + dp(20);
            }
            v.setPadding(dp(14), top, dp(14), bot);
            return insets;
        });

        // --- Header ---
        LinearLayout hdr = new LinearLayout(this);
        hdr.setOrientation(LinearLayout.HORIZONTAL);
        hdr.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        TextView tvTitle = makeText("CatFeeder v2", 21, C_TEXT, true);
        TextView tvSub = makeText("Hold button 3s -> Bluetooth active 5 min", 12, C_MUTED, false);
        titleCol.addView(tvTitle);
        titleCol.addView(tvSub);
        hdr.addView(titleCol, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        tvStatusPill = makeText("OFFLINE", 11, C_MUTED, true);
        tvStatusPill.setPadding(dp(11), dp(5), dp(11), dp(5));
        tvStatusPill.setBackground(roundRect(C_SLATE, Color.parseColor("#334155"), 20));
        hdr.addView(tvStatusPill);
        root.addView(hdr, marginLp(0, 0, 0, 12));

        // --- Jam Alert Banner (hidden unless jam/retry) ---
        tvJamBanner = makeText("", 13, Color.parseColor("#FDE68A"), true);
        tvJamBanner.setPadding(dp(12), dp(10), dp(12), dp(10));
        tvJamBanner.setBackground(roundRect(Color.parseColor("#3B2608"), C_AMBER, 10));
        tvJamBanner.setVisibility(View.GONE);
        root.addView(tvJamBanner, marginLp(0, 0, 0, 10));

        // --- Card 1: Connection ---
        LinearLayout cConn = makeCard();
        LinearLayout connRow = hRow();
        btnConnect = makeButton("Connect Bluetooth", C_BLUE_BTN, C_TEXT);
        btnConnect.setOnClickListener(v -> onConnectClicked());
        btnSleep = makeButton("Sleep Now", C_SLATE, C_TEXT);
        btnSleep.setOnClickListener(v -> {
            ble.sendCommand("SLEEP");
            toast("Feeder entering deep sleep");
        });
        connRow.addView(btnConnect, weightLp(1.4f, 0, 0, 8, 0));
        connRow.addView(btnSleep, weightLp(0.9f, 0, 0, 0, 0));
        cConn.addView(connRow);

        LinearLayout timersRow = hRow();
        tvBleTimer = makeText("BLE window: --", 12, C_MUTED, false);
        tvNextFeed = makeText("Next meal: --", 12, C_MUTED, false);
        tvNextFeed.setGravity(Gravity.END);
        timersRow.addView(tvBleTimer, weightLp(1f, 0, 8, 0, 0));
        timersRow.addView(tvNextFeed, weightLp(1f, 0, 8, 0, 0));
        cConn.addView(timersRow);
        root.addView(cConn, marginLp(0, 0, 0, 12));

        // --- Card 2: 2S Li-Ion Battery & Multimeter Calibration ---
        LinearLayout cBat = makeCard();
        LinearLayout batHdr = hRow();
        batHdr.addView(makeText("2S Li-Ion Battery", 15, C_TEXT, true), weightLp(1f, 0, 0, 0, 0));
        tvAdcRaw = makeText("ADC: --", 12, C_MUTED, false);
        tvAdcRaw.setTypeface(Typeface.MONOSPACE);
        batHdr.addView(tvAdcRaw);
        cBat.addView(batHdr, marginLp(0, 0, 0, 10));

        LinearLayout batGaugeRow = hRow();
        batGaugeRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout batNumCol = new LinearLayout(this);
        batNumCol.setOrientation(LinearLayout.VERTICAL);
        tvBatPct = makeText("--%", 28, C_TEXT, true);
        tvBatVolts = makeText("-.- V", 13, C_MUTED, false);
        tvBatVolts.setTypeface(Typeface.MONOSPACE);
        batNumCol.addView(tvBatPct);
        batNumCol.addView(tvBatVolts);
        batGaugeRow.addView(batNumCol, marginLp(0, 0, 14, 0));

        LinearLayout batBarOuter = new LinearLayout(this);
        batBarOuter.setBackground(roundRect(C_INPUT, Color.parseColor("#334155"), 8));
        batBarOuter.setPadding(dp(3), dp(3), dp(3), dp(3));
        vBatFill = new View(this);
        vBatFill.setBackground(roundRect(C_GREEN, 0, 6));
        batBarOuter.addView(vBatFill, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 0f));
        View vBatSpacer = new View(this);
        batBarOuter.addView(vBatSpacer, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 100f));
        batBarOuter.setTag(vBatSpacer);
        LinearLayout.LayoutParams barLp = new LinearLayout.LayoutParams(0, dp(24), 1f);
        batGaugeRow.addView(batBarOuter, barLp);
        cBat.addView(batGaugeRow, marginLp(0, 0, 0, 12));

        // Multimeter Calibration Row
        cBat.addView(makeText("Multimeter Calibration (enter measured 2S Volts)", 12, C_MUTED, true), marginLp(0, 0, 0, 6));
        LinearLayout calRow = hRow();
        etCalVolts = makeNumberInput("e.g. 7.84", true);
        btnCalibrate = makeButton("Calibrate", C_AMBER, C_TEXT);
        btnCalibrate.setOnClickListener(v -> onCalibrateClicked());
        calRow.addView(etCalVolts, weightLp(1.2f, 0, 0, 8, 0));
        calRow.addView(btnCalibrate, weightLp(0.9f, 0, 0, 0, 0));
        cBat.addView(calRow);
        tvCalFactor = makeText("Multiplier: 4.0000 (300k/100k nominal) - saved in flash", 11, C_MUTED, false);
        cBat.addView(tvCalFactor, marginLp(0, 6, 0, 0));
        root.addView(cBat, marginLp(0, 0, 0, 12));

        // --- Card 3: Feeding Schedule & Portion ---
        LinearLayout cCfg = makeCard();
        LinearLayout cfgHdr = hRow();
        cfgHdr.setGravity(Gravity.CENTER_VERTICAL);
        cfgHdr.addView(makeText("Feeding Schedule & Portion", 15, C_TEXT, true), weightLp(1f, 0, 0, 0, 0));
        btnResetTimer = makeSmallButton("Reset Timer", C_SLATE);
        btnResetTimer.setOnClickListener(v -> {
            ble.sendCommand("RESET_TIMER");
            toast("Feeding countdown reset");
        });
        cfgHdr.addView(btnResetTimer);
        cCfg.addView(cfgHdr, marginLp(0, 0, 0, 10));

        // Feed Size (Pulses / Revolutions)
        tvPulseSummary = makeText("Single Feed Size: 6 pulses (1.00 rev)", 13, C_ACCENT, true);
        cCfg.addView(tvPulseSummary, marginLp(0, 0, 0, 4));
        sbPulses = new SeekBar(this);
        sbPulses.setMax(29); // maps 0..29 -> 1..30 pulses
        sbPulses.setProgress(5);
        sbPulses.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar s, int prog, boolean fromUser) {
                updatePulseLabel(prog + 1);
            }
            @Override public void onStartTrackingTouch(SeekBar s) {}
            @Override public void onStopTrackingTouch(SeekBar s) {}
        });
        cCfg.addView(sbPulses, marginLp(0, 0, 0, 6));

        LinearLayout pChipRow = hRow();
        String[] pLabels = {"0.5x", "1.0x", "1.5x", "2.0x", "3.0x"};
        for (int i = 0; i < pulseChipVals.length; i++) {
            final int val = pulseChipVals[i];
            Button ch = makeChip(pLabels[i]);
            ch.setOnClickListener(v -> {
                sbPulses.setProgress(val - 1);
                updatePulseLabel(val);
            });
            pulseChips.add(ch);
            pChipRow.addView(ch, weightLp(1f, i > 0 ? 4 : 0, 0, 0, 0));
        }
        cCfg.addView(pChipRow, marginLp(0, 0, 0, 14));

        // Feeding Interval (Hours + Minutes)
        cCfg.addView(makeText("Feeding Interval (Every X Hours / Minutes)", 12, C_MUTED, true), marginLp(0, 0, 0, 6));
        LinearLayout intRow = hRow();
        LinearLayout hCol = new LinearLayout(this);
        hCol.setOrientation(LinearLayout.VERTICAL);
        hCol.addView(makeText("Hours", 11, C_MUTED, false));
        etHours = makeNumberInput("8", false);
        etHours.setText("8");
        hCol.addView(etHours);

        LinearLayout mCol = new LinearLayout(this);
        mCol.setOrientation(LinearLayout.VERTICAL);
        mCol.addView(makeText("Minutes", 11, C_MUTED, false));
        etMinutes = makeNumberInput("0", false);
        etMinutes.setText("0");
        mCol.addView(etMinutes);

        intRow.addView(hCol, weightLp(1f, 0, 0, 8, 0));
        intRow.addView(mCol, weightLp(1f, 0, 0, 0, 0));
        cCfg.addView(intRow, marginLp(0, 0, 0, 6));

        LinearLayout iChipRow = hRow();
        String[] iLabels = {"4h", "6h", "8h", "12h", "24h"};
        for (int i = 0; i < intChipMins.length; i++) {
            final int mins = intChipMins[i];
            Button ch = makeChip(iLabels[i]);
            ch.setOnClickListener(v -> {
                etHours.setText(String.valueOf(mins / 60));
                etMinutes.setText(String.valueOf(mins % 60));
                highlightIntervalChips(mins);
            });
            intChips.add(ch);
            iChipRow.addView(ch, weightLp(1f, i > 0 ? 4 : 0, 0, 0, 0));
        }
        highlightIntervalChips(480);
        cCfg.addView(iChipRow, marginLp(0, 0, 0, 14));

        // Anti-Jam & Motor Speed
        cCfg.addView(makeText("Anti-Jam & Motor Tuning", 12, C_MUTED, true), marginLp(0, 0, 0, 6));
        LinearLayout advRow = hRow();
        LinearLayout stCol = new LinearLayout(this);
        stCol.setOrientation(LinearLayout.VERTICAL);
        stCol.addView(makeText("Stall Timeout (ms)", 11, C_MUTED, false));
        etStallMs = makeNumberInput("1000", false);
        etStallMs.setText("1000");
        stCol.addView(etStallMs);

        LinearLayout pwCol = new LinearLayout(this);
        pwCol.setOrientation(LinearLayout.VERTICAL);
        pwCol.addView(makeText("Motor PWM (120-255)", 11, C_MUTED, false));
        etPwm = makeNumberInput("255", false);
        etPwm.setText("255");
        pwCol.addView(etPwm);

        advRow.addView(stCol, weightLp(1f, 0, 0, 8, 0));
        advRow.addView(pwCol, weightLp(1f, 0, 0, 0, 0));
        cCfg.addView(advRow, marginLp(0, 0, 0, 14));

        btnSave = makeButton("Save Configuration", C_GREEN, C_TEXT);
        btnSave.setOnClickListener(v -> onSaveClicked());
        cCfg.addView(btnSave);
        root.addView(cCfg, marginLp(0, 0, 0, 12));

        // --- Card 4: Live Controls & Diagnostics ---
        LinearLayout cCtl = makeCard();
        cCtl.addView(makeText("Live Control & Diagnostics", 15, C_TEXT, true), marginLp(0, 0, 0, 10));

        LinearLayout statRow = hRow();
        tvStatLast = makeStatBox(statRow, "LAST FEED", "--");
        tvStatUnclogs = makeStatBox(statRow, "UNCLOGS", "0");
        tvStatFeeds = makeStatBox(statRow, "TOTAL FEEDS", "0");
        cCtl.addView(statRow, marginLp(0, 0, 0, 10));

        LinearLayout actRow = hRow();
        btnFeed = makeButton("Feed Now (Test)", C_BLUE_BTN, C_TEXT);
        btnFeed.setOnClickListener(v -> {
            ble.sendCommand("FEED");
            toast("Feeding 1 round...");
        });
        btnStop = makeButton("STOP", C_RED, C_TEXT);
        btnStop.setOnClickListener(v -> {
            ble.sendCommand("STOP");
            toast("Emergency STOP sent");
        });
        actRow.addView(btnFeed, weightLp(1.3f, 0, 0, 8, 0));
        actRow.addView(btnStop, weightLp(0.8f, 0, 0, 0, 0));
        cCtl.addView(actRow, marginLp(0, 0, 0, 10));

        tvLog = makeText("", 11, C_MUTED, false);
        tvLog.setTypeface(Typeface.MONOSPACE);
        tvLog.setBackground(roundRect(Color.parseColor("#060A14"), C_BORDER, 8));
        tvLog.setPadding(dp(9), dp(8), dp(9), dp(8));
        tvLog.setMinLines(4);
        tvLog.setMaxLines(7);
        cCtl.addView(tvLog);
        root.addView(cCtl);

        scroll.addView(root);
        return scroll;
    }

    // ===================== USER ACTIONS & PERMISSIONS =====================
    private void onConnectClicked() {
        if (ble.isConnected()) {
            ble.disconnect();
            return;
        }
        if (ble.isScanning()) {
            ble.stopScan();
            setConnectedUi(false, false);
            return;
        }
        if (!ensureBlePermissions()) return;
        if (!ble.isBluetoothEnabled()) {
            try {
                startActivityForResult(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE), REQ_ENABLE_BT);
            } catch (Exception e) {
                toast("Please enable Bluetooth in Settings");
            }
            return;
        }
        ble.startScanAndConnect();
    }

    private boolean ensureBlePermissions() {
        List<String> needed = new ArrayList<>();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            if (checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_SCAN);
            }
            if (checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.BLUETOOTH_CONNECT);
            }
        } else {
            if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
                needed.add(Manifest.permission.ACCESS_FINE_LOCATION);
            }
        }
        if (!needed.isEmpty()) {
            requestPermissions(needed.toArray(new String[0]), REQ_BLE_PERMS);
            return false;
        }
        return true;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_BLE_PERMS) {
            boolean allOk = grantResults.length > 0;
            for (int r : grantResults) {
                if (r != PackageManager.PERMISSION_GRANTED) allOk = false;
            }
            if (allOk) {
                onConnectClicked();
            } else {
                toast("Bluetooth permissions are required to connect");
            }
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_ENABLE_BT && resultCode == RESULT_OK) {
            ble.startScanAndConnect();
        }
    }

    private void onSaveClicked() {
        int pulses = clamp(sbPulses.getProgress() + 1, 1, 60);
        int hours = clamp(parseIntSafe(etHours.getText().toString(), 8), 0, 168);
        int mins = clamp(parseIntSafe(etMinutes.getText().toString(), 0), 0, 59);
        int totalMin = clamp(hours * 60 + mins, 1, 10080);
        int pwm = clamp(parseIntSafe(etPwm.getText().toString(), 255), 120, 255);
        int stallMs = clamp(parseIntSafe(etStallMs.getText().toString(), 1000), 400, 5000);

        highlightIntervalChips(totalMin);
        String json = String.format(Locale.US,
                "{\"pulses\":%d,\"interval_min\":%d,\"pwm\":%d,\"stall_ms\":%d}",
                pulses, totalMin, pwm, stallMs);
        ble.writeConfig(json);
    }

    private void onCalibrateClicked() {
        String txt = etCalVolts.getText().toString().trim().replace(',', '.');
        double volts;
        try {
            volts = Double.parseDouble(txt);
        } catch (Exception e) {
            toast("Enter measured voltage (e.g. 7.84)");
            return;
        }
        if (volts < 5.0 || volts > 9.0) {
            toast("Voltage must be between 5.00 V and 9.00 V");
            return;
        }
        int mv = (int) Math.round(volts * 1000.0);
        ble.sendCommand("CAL:" + mv);
        toast(String.format(Locale.US, "Calibrated to %.2f V", volts));
    }

    // ===================== BLE LISTENER CALLBACKS =========================
    @Override
    public void onLog(String message) {
        appendLog(message);
    }

    @Override
    public void onConnectionState(boolean scanning, boolean connected, String deviceName) {
        setConnectedUi(scanning, connected);
    }

    @Override
    public void onConfigJson(String json) {
        appendLog("RX Config: " + json);
        try {
            JSONObject o = new JSONObject(json);
            if (o.has("pulses")) {
                int p = clamp(o.getInt("pulses"), 1, 30);
                sbPulses.setProgress(p - 1);
                updatePulseLabel(p);
            }
            if (o.has("interval_min")) {
                int m = clamp(o.getInt("interval_min"), 1, 10080);
                etHours.setText(String.valueOf(m / 60));
                etMinutes.setText(String.valueOf(m % 60));
                highlightIntervalChips(m);
            }
            if (o.has("pwm")) etPwm.setText(String.valueOf(o.getInt("pwm")));
            if (o.has("stall_ms")) etStallMs.setText(String.valueOf(o.getInt("stall_ms")));
        } catch (Exception e) {
            appendLog("Config JSON parse error: " + e.getMessage());
        }
    }

    @Override
    public void onStatusJson(String json) {
        try {
            JSONObject t = new JSONObject(json);
            int pct = clamp(t.optInt("bat_pct", 0), 0, 100);
            int batMv = t.optInt("bat_mv", 0);
            int adcMv = t.optInt("adc_mv", 0);
            double cal = t.optDouble("cal", 4.0);
            String st = t.optString("state", "IDLE");
            long bleSec = t.optLong("ble_sec", 0);
            long nextSec = t.optLong("next_sec", 0);
            String last = t.optString("last", "--");
            int unclogs = t.optInt("unclogs", 0);
            int retries = t.optInt("retries", 0);
            long feeds = t.optLong("feeds", 0);

            tvBatPct.setText(pct + "%");
            tvBatVolts.setText(String.format(Locale.US, "%.2f V", batMv / 1000.0));
            tvAdcRaw.setText("ADC: " + adcMv + " mV");
            tvCalFactor.setText(String.format(Locale.US,
                    "Multiplier: %.4f (300k/100k nominal = 4.0000) - saved in flash", cal));

            // Update battery progress bar fill & color
            int barCol = pct >= 50 ? C_GREEN : (pct >= 20 ? C_AMBER : C_RED);
            vBatFill.setBackground(roundRect(barCol, 0, 6));
            LinearLayout parent = (LinearLayout) vBatFill.getParent();
            View spacer = (View) parent.getTag();
            ((LinearLayout.LayoutParams) vBatFill.getLayoutParams()).weight = Math.max(1, pct);
            ((LinearLayout.LayoutParams) spacer.getLayoutParams()).weight = Math.max(0, 100 - pct);
            parent.requestLayout();

            // Pill status
            if ("FEEDING".equals(st)) setPill("FEEDING", Color.parseColor("#0C4A6E"), C_ACCENT);
            else if ("UNCLOGGING".equals(st)) setPill("UNCLOGGING!", Color.parseColor("#451A03"), C_AMBER);
            else if ("JAMMED".equals(st)) setPill("JAMMED", Color.parseColor("#450A0A"), C_RED);
            else setPill("CONNECTED", Color.parseColor("#052E16"), Color.parseColor("#22C55E"));

            tvBleTimer.setText("BLE window: " + fmtDuration(bleSec) + " left");
            tvNextFeed.setText("Next meal: " + fmtDuration(nextSec));
            tvStatLast.setText(last);
            tvStatUnclogs.setText(String.valueOf(unclogs));
            tvStatFeeds.setText(String.valueOf(feeds));

            if ("JAM_RETRY".equals(last)) {
                tvJamBanner.setText("Rotor stalled! Auto-retry " + retries + "/3 in " + fmtDuration(nextSec) + ".");
                tvJamBanner.setBackground(roundRect(Color.parseColor("#3B2608"), C_AMBER, 10));
                tvJamBanner.setTextColor(Color.parseColor("#FDE68A"));
                tvJamBanner.setVisibility(View.VISIBLE);
            } else if ("JAMMED".equals(last) || "JAMMED".equals(st)) {
                tvJamBanner.setText("Rotor jammed after 2-stage vibration & retries. Inspect rotor/chute.");
                tvJamBanner.setBackground(roundRect(Color.parseColor("#450A0A"), C_RED, 10));
                tvJamBanner.setTextColor(Color.parseColor("#FECACA"));
                tvJamBanner.setVisibility(View.VISIBLE);
            } else {
                tvJamBanner.setVisibility(View.GONE);
            }
        } catch (Exception e) {
            appendLog("Status JSON parse error: " + e.getMessage());
        }
    }

    @Override
    public void onWriteSuccess(String label) {
        toast(label);
    }

    // ===================== UI HELPERS =====================================
    private void setConnectedUi(boolean scanning, boolean connected) {
        if (scanning) {
            btnConnect.setText("Scanning... (Tap to Cancel)");
            btnConnect.setBackground(roundRect(C_AMBER, 0, 10));
            setPill("SCANNING", Color.parseColor("#451A03"), C_AMBER);
        } else if (connected) {
            btnConnect.setText("Disconnect");
            btnConnect.setBackground(roundRect(C_SLATE, Color.parseColor("#475569"), 10));
            setPill("CONNECTED", Color.parseColor("#052E16"), Color.parseColor("#22C55E"));
        } else {
            btnConnect.setText("Connect Bluetooth");
            btnConnect.setBackground(roundRect(C_BLUE_BTN, 0, 10));
            setPill("OFFLINE", C_SLATE, C_MUTED);
            tvBleTimer.setText("BLE window: --");
        }

        Button[] gated = {btnSleep, btnCalibrate, btnResetTimer, btnSave, btnFeed, btnStop};
        for (Button b : gated) {
            b.setEnabled(connected);
            b.setAlpha(connected ? 1.0f : 0.42f);
        }
    }

    private void setPill(String text, int bg, int fg) {
        tvStatusPill.setText(text);
        tvStatusPill.setTextColor(fg);
        tvStatusPill.setBackground(roundRect(bg, fg, 20));
    }

    private void updatePulseLabel(int pulses) {
        double rev = pulses / 6.0;
        double pockets = rev * 5.0;
        tvPulseSummary.setText(String.format(Locale.US,
                "Single Feed Size: %d pulses (%.2f rev · ~%.1f pockets)", pulses, rev, pockets));
        for (int i = 0; i < pulseChips.size(); i++) {
            styleChip(pulseChips.get(i), pulseChipVals[i] == pulses);
        }
    }

    private void highlightIntervalChips(int totalMins) {
        for (int i = 0; i < intChips.size(); i++) {
            styleChip(intChips.get(i), intChipMins[i] == totalMins);
        }
    }

    private void appendLog(String msg) {
        String line = "[" + timeFmt.format(new Date()) + "] " + msg + "\n";
        logBuf.insert(0, line);
        if (logBuf.length() > 1400) logBuf.setLength(1400);
        tvLog.setText(logBuf.toString().trim());
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show();
    }

    private LinearLayout makeCard() {
        LinearLayout ll = new LinearLayout(this);
        ll.setOrientation(LinearLayout.VERTICAL);
        ll.setBackground(roundRect(C_CARD, C_BORDER, 14));
        ll.setPadding(dp(14), dp(14), dp(14), dp(14));
        return ll;
    }

    private LinearLayout hRow() {
        LinearLayout ll = new LinearLayout(this);
        ll.setOrientation(LinearLayout.HORIZONTAL);
        return ll;
    }

    private TextView makeText(String txt, float sp, int color, boolean bold) {
        TextView tv = new TextView(this);
        tv.setText(txt);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        tv.setTextColor(color);
        if (bold) tv.setTypeface(Typeface.DEFAULT_BOLD);
        return tv;
    }

    private Button makeButton(String txt, int bg, int fg) {
        Button b = new Button(this);
        b.setText(txt);
        b.setAllCaps(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        b.setTextColor(fg);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(roundRect(bg, 0, 10));
        b.setPadding(dp(12), dp(10), dp(12), dp(10));
        b.setMinHeight(dp(44));
        return b;
    }

    private Button makeSmallButton(String txt, int bg) {
        Button b = new Button(this);
        b.setText(txt);
        b.setAllCaps(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        b.setTextColor(C_TEXT);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(roundRect(bg, Color.parseColor("#334155"), 8));
        b.setPadding(dp(10), dp(6), dp(10), dp(6));
        b.setMinHeight(dp(34));
        b.setMinWidth(0);
        return b;
    }

    private Button makeChip(String txt) {
        Button b = new Button(this);
        b.setText(txt);
        b.setAllCaps(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setPadding(dp(4), dp(6), dp(4), dp(6));
        b.setMinHeight(dp(34));
        b.setMinWidth(0);
        styleChip(b, false);
        return b;
    }

    private void styleChip(Button b, boolean active) {
        if (active) {
            b.setTextColor(Color.parseColor("#7DD3FC"));
            b.setBackground(roundRect(Color.parseColor("#0C4A6E"), C_ACCENT, 8));
        } else {
            b.setTextColor(Color.parseColor("#CBD5E1"));
            b.setBackground(roundRect(C_SLATE, Color.parseColor("#334155"), 8));
        }
    }

    private EditText makeNumberInput(String hint, boolean decimal) {
        EditText et = new EditText(this);
        et.setHint(hint);
        et.setHintTextColor(Color.parseColor("#64748B"));
        et.setTextColor(C_TEXT);
        et.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        et.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        et.setInputType(decimal
                ? (InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL)
                : InputType.TYPE_CLASS_NUMBER);
        et.setBackground(roundRect(C_INPUT, Color.parseColor("#334155"), 9));
        et.setPadding(dp(12), dp(10), dp(12), dp(10));
        return et;
    }

    private TextView makeStatBox(LinearLayout parent, String label, String initVal) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setBackground(roundRect(C_INPUT, C_BORDER, 9));
        box.setPadding(dp(6), dp(8), dp(6), dp(8));
        box.addView(makeText(label, 10, C_MUTED, true));
        TextView val = makeText(initVal, 13, C_TEXT, true);
        val.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        box.addView(val);
        parent.addView(box, weightLp(1f, parent.getChildCount() > 0 ? 6 : 0, 0, 0, 0));
        return val;
    }

    private GradientDrawable roundRect(int fill, int stroke, int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(radiusDp));
        if (stroke != 0) d.setStroke(dp(1), stroke);
        return d;
    }

    private LinearLayout.LayoutParams marginLp(int l, int t, int r, int b) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(dp(l), dp(t), dp(r), dp(b));
        return lp;
    }

    private LinearLayout.LayoutParams weightLp(float w, int l, int t, int r, int b) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, w);
        lp.setMargins(dp(l), dp(t), dp(r), dp(b));
        return lp;
    }

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private static int clamp(int v, int lo, int hi) {
        return Math.max(lo, Math.min(hi, v));
    }

    private static int parseIntSafe(String s, int def) {
        try {
            return Integer.parseInt(s.trim());
        } catch (Exception e) {
            return def;
        }
    }

    private static String fmtDuration(long sec) {
        if (sec < 0) sec = 0;
        long h = sec / 3600;
        long m = (sec % 3600) / 60;
        long s = sec % 60;
        if (h > 0) return String.format(Locale.US, "%dh %02dm", h, m);
        return String.format(Locale.US, "%dm %02ds", m, s);
    }
}
