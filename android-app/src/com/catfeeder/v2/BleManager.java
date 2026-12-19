package com.catfeeder.v2;

import android.annotation.SuppressLint;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothGatt;
import android.bluetooth.BluetoothGattCallback;
import android.bluetooth.BluetoothGattCharacteristic;
import android.bluetooth.BluetoothGattDescriptor;
import android.bluetooth.BluetoothGattService;
import android.bluetooth.BluetoothManager;
import android.bluetooth.BluetoothProfile;
import android.bluetooth.le.BluetoothLeScanner;
import android.bluetooth.le.ScanCallback;
import android.bluetooth.le.ScanRecord;
import android.bluetooth.le.ScanResult;
import android.bluetooth.le.ScanSettings;
import android.content.Context;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelUuid;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;
import java.util.UUID;

/**
 * Self-contained Android BLE GATT client for CatFeeder v2 (XIAO ESP32C3 / NimBLE).
 * Handles MTU 256 negotiation, sequential GATT operation queueing, and API 26-36 compatibility.
 */
public class BleManager {
    public static final UUID SVC_FEEDER = UUID.fromString("4fafc201-1fb5-459e-8fcc-c5c9c331914b");
    public static final UUID CHR_CONFIG = UUID.fromString("beb5483e-36e1-4688-b7f5-ea07361b26a8");
    public static final UUID CHR_STATUS = UUID.fromString("beb5483e-36e1-4688-b7f5-ea07361b26a9");
    public static final UUID CHR_CMD    = UUID.fromString("beb5483e-36e1-4688-b7f5-ea07361b26aa");
    private static final UUID CCCD_UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb");

    public interface Listener {
        void onLog(String message);
        void onConnectionState(boolean scanning, boolean connected, String deviceName);
        void onConfigJson(String json);
        void onStatusJson(String json);
        void onWriteSuccess(String label);
    }

    private final Context context;
    private final Listener listener;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final Queue<Runnable> gattQueue = new ArrayDeque<>();

    private BluetoothAdapter adapter;
    private BluetoothLeScanner scanner;
    private BluetoothGatt gatt;
    private BluetoothGattCharacteristic charConfig;
    private BluetoothGattCharacteristic charStatus;
    private BluetoothGattCharacteristic charCmd;

    private boolean scanning = false;
    private boolean connected = false;
    private boolean opInFlight = false;
    private boolean servicesRequested = false;
    private String connectedName = "";

    private final Runnable scanTimeoutRunnable = () -> {
        if (scanning) {
            stopScan();
            emitLog("Scan timed out. Hold feeder button 3s until 2x chirp, then try again.");
            emitConnState(false, false, "");
        }
    };

    private final Runnable opTimeoutRunnable = () -> {
        if (opInFlight) {
            opInFlight = false;
            runNextOp();
        }
    };

    private final Runnable mtuFallbackRunnable = () -> {
        if (gatt != null && !servicesRequested) {
            servicesRequested = true;
            emitLog("Discovering services (MTU fallback)...");
            try {
                gatt.discoverServices();
            } catch (SecurityException e) {
                emitLog("Permission error: " + e.getMessage());
            }
        }
    };

    public BleManager(Context ctx, Listener listener) {
        this.context = ctx.getApplicationContext();
        this.listener = listener;
        BluetoothManager bm = (BluetoothManager) context.getSystemService(Context.BLUETOOTH_SERVICE);
        if (bm != null) {
            this.adapter = bm.getAdapter();
        }
    }

    public boolean isBluetoothEnabled() {
        return adapter != null && adapter.isEnabled();
    }

    public boolean isScanning() {
        return scanning;
    }

    public boolean isConnected() {
        return connected;
    }

    @SuppressLint("MissingPermission")
    public void startScanAndConnect() {
        if (adapter == null || !adapter.isEnabled()) {
            emitLog("Bluetooth is OFF.");
            return;
        }
        if (connected) {
            disconnect();
            return;
        }
        if (scanning) {
            stopScan();
            emitConnState(false, false, "");
            return;
        }
        scanner = adapter.getBluetoothLeScanner();
        if (scanner == null) {
            emitLog("BLE scanner unavailable on this device.");
            return;
        }

        scanning = true;
        emitConnState(true, false, "");
        emitLog("Scanning for CatFeeder-v2...");

        ScanSettings settings = new ScanSettings.Builder()
                .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
                .build();

        try {
            scanner.startScan(null, settings, scanCallback);
            mainHandler.removeCallbacks(scanTimeoutRunnable);
            mainHandler.postDelayed(scanTimeoutRunnable, 12000);
        } catch (SecurityException e) {
            scanning = false;
            emitLog("Missing BLE scan permission: " + e.getMessage());
            emitConnState(false, false, "");
        }
    }

    @SuppressLint("MissingPermission")
    public void stopScan() {
        mainHandler.removeCallbacks(scanTimeoutRunnable);
        if (scanning && scanner != null) {
            try {
                scanner.stopScan(scanCallback);
            } catch (Exception ignored) {
            }
        }
        scanning = false;
    }

    @SuppressLint("MissingPermission")
    public void disconnect() {
        stopScan();
        mainHandler.removeCallbacks(mtuFallbackRunnable);
        mainHandler.removeCallbacks(opTimeoutRunnable);
        synchronized (gattQueue) {
            gattQueue.clear();
            opInFlight = false;
        }
        servicesRequested = false;
        charConfig = null;
        charStatus = null;
        charCmd = null;
        if (gatt != null) {
            try {
                gatt.disconnect();
                gatt.close();
            } catch (Exception ignored) {
            }
            gatt = null;
        }
        boolean wasConn = connected;
        connected = false;
        connectedName = "";
        if (wasConn) {
            emitLog("Disconnected.");
        }
        emitConnState(false, false, "");
    }

    public void writeConfig(String json) {
        if (!connected || charConfig == null) {
            emitLog("Not connected.");
            return;
        }
        enqueueOp(() -> writeCharInternal(charConfig, json.getBytes(StandardCharsets.UTF_8), "Config saved"));
    }

    public void sendCommand(String cmd) {
        if (!connected || charCmd == null) {
            emitLog("Not connected.");
            return;
        }
        enqueueOp(() -> writeCharInternal(charCmd, cmd.getBytes(StandardCharsets.UTF_8), "Cmd " + cmd));
    }

    private final ScanCallback scanCallback = new ScanCallback() {
        @SuppressLint("MissingPermission")
        @Override
        public void onScanResult(int callbackType, ScanResult result) {
            if (!scanning || result == null || result.getDevice() == null) return;
            BluetoothDevice dev = result.getDevice();
            ScanRecord rec = result.getScanRecord();

            String name = null;
            if (rec != null && rec.getDeviceName() != null) {
                name = rec.getDeviceName();
            } else {
                try {
                    name = dev.getName();
                } catch (SecurityException ignored) {
                }
            }

            boolean matchesName = name != null && name.startsWith("CatFeeder");
            boolean matchesUuid = false;
            if (rec != null && rec.getServiceUuids() != null) {
                List<ParcelUuid> uuids = rec.getServiceUuids();
                for (ParcelUuid pu : uuids) {
                    if (SVC_FEEDER.equals(pu.getUuid())) {
                        matchesUuid = true;
                        break;
                    }
                }
            }

            if (matchesName || matchesUuid) {
                stopScan();
                connectedName = (name != null && !name.isEmpty()) ? name : "CatFeeder-v2";
                emitLog("Found " + connectedName + " (" + dev.getAddress() + ") — connecting...");
                connectDevice(dev);
            }
        }

        @Override
        public void onScanFailed(int errorCode) {
            scanning = false;
            emitLog("BLE scan failed (code " + errorCode + ").");
            emitConnState(false, false, "");
        }
    };

    @SuppressLint("MissingPermission")
    private void connectDevice(BluetoothDevice device) {
        if (gatt != null) {
            try {
                gatt.close();
            } catch (Exception ignored) {
            }
            gatt = null;
        }
        servicesRequested = false;
        try {
            gatt = device.connectGatt(context, false, gattCallback, BluetoothDevice.TRANSPORT_LE);
        } catch (SecurityException e) {
            emitLog("Missing BLE connect permission: " + e.getMessage());
            emitConnState(false, false, "");
        }
    }

    private final BluetoothGattCallback gattCallback = new BluetoothGattCallback() {
        @SuppressLint("MissingPermission")
        @Override
        public void onConnectionStateChange(BluetoothGatt g, int status, int newState) {
            if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                emitLog("Link up! Negotiating MTU 256...");
                servicesRequested = false;
                try {
                    boolean mtuOk = g.requestMtu(256);
                    if (!mtuOk) {
                        servicesRequested = true;
                        g.discoverServices();
                    } else {
                        mainHandler.postDelayed(mtuFallbackRunnable, 1500);
                    }
                } catch (SecurityException e) {
                    emitLog("Permission error: " + e.getMessage());
                }
            } else {
                emitLog("Disconnected (status=" + status + ").");
                mainHandler.post(BleManager.this::disconnect);
            }
        }

        @SuppressLint("MissingPermission")
        @Override
        public void onMtuChanged(BluetoothGatt g, int mtu, int status) {
            mainHandler.removeCallbacks(mtuFallbackRunnable);
            emitLog("MTU negotiated: " + mtu + " bytes.");
            if (!servicesRequested) {
                servicesRequested = true;
                try {
                    g.discoverServices();
                } catch (SecurityException e) {
                    emitLog("Permission error: " + e.getMessage());
                }
            }
        }

        @Override
        public void onServicesDiscovered(BluetoothGatt g, int status) {
            if (status != BluetoothGatt.GATT_SUCCESS) {
                emitLog("Service discovery failed (status=" + status + ").");
                mainHandler.post(BleManager.this::disconnect);
                return;
            }
            BluetoothGattService svc = g.getService(SVC_FEEDER);
            if (svc == null) {
                emitLog("CatFeeder GATT service not found!");
                mainHandler.post(BleManager.this::disconnect);
                return;
            }
            charConfig = svc.getCharacteristic(CHR_CONFIG);
            charStatus = svc.getCharacteristic(CHR_STATUS);
            charCmd    = svc.getCharacteristic(CHR_CMD);

            if (charConfig == null || charStatus == null || charCmd == null) {
                emitLog("Required CatFeeder characteristics missing!");
                mainHandler.post(BleManager.this::disconnect);
                return;
            }

            connected = true;
            emitConnState(false, true, connectedName);
            emitLog("Connected to " + connectedName + "! Loading settings...");

            // 1. Enable live status notifications, 2. Read config, 3. Read status
            enqueueOp(() -> enableNotificationsInternal(charStatus));
            enqueueOp(() -> readCharInternal(charConfig));
            enqueueOp(() -> readCharInternal(charStatus));
        }

        @Override
        public void onDescriptorWrite(BluetoothGatt g, BluetoothGattDescriptor d, int status) {
            finishOp();
        }

        // API <= 32 callback
        @SuppressWarnings("deprecation")
        @Override
        public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic c, int status) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
                handleRead(c, c.getValue(), status);
            }
        }

        // API 33+ callback
        @Override
        public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic c, byte[] value, int status) {
            handleRead(c, value, status);
        }

        // API <= 32 callback
        @SuppressWarnings("deprecation")
        @Override
        public void onCharacteristicChanged(BluetoothGatt g, BluetoothGattCharacteristic c) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
                handleNotify(c, c.getValue());
            }
        }

        // API 33+ callback
        @Override
        public void onCharacteristicChanged(BluetoothGatt g, BluetoothGattCharacteristic c, byte[] value) {
            handleNotify(c, value);
        }

        @Override
        public void onCharacteristicWrite(BluetoothGatt g, BluetoothGattCharacteristic c, int status) {
            if (status == BluetoothGatt.GATT_SUCCESS) {
                String lbl = CHR_CONFIG.equals(c.getUuid()) ? "Configuration saved!" : "Command sent";
                mainHandler.post(() -> listener.onWriteSuccess(lbl));
            } else {
                emitLog("Write failed (status=" + status + ")");
            }
            finishOp();
        }
    };

    private void handleRead(BluetoothGattCharacteristic c, byte[] value, int status) {
        if (status == BluetoothGatt.GATT_SUCCESS && value != null) {
            String txt = new String(value, StandardCharsets.UTF_8).trim();
            if (CHR_CONFIG.equals(c.getUuid())) {
                mainHandler.post(() -> listener.onConfigJson(txt));
            } else if (CHR_STATUS.equals(c.getUuid())) {
                mainHandler.post(() -> listener.onStatusJson(txt));
            }
        }
        finishOp();
    }

    private void handleNotify(BluetoothGattCharacteristic c, byte[] value) {
        if (value == null) return;
        String txt = new String(value, StandardCharsets.UTF_8).trim();
        if (CHR_STATUS.equals(c.getUuid())) {
            mainHandler.post(() -> listener.onStatusJson(txt));
        }
    }

    private void enqueueOp(Runnable op) {
        synchronized (gattQueue) {
            gattQueue.add(op);
            if (!opInFlight) {
                runNextOp();
            }
        }
    }

    private void finishOp() {
        mainHandler.removeCallbacks(opTimeoutRunnable);
        synchronized (gattQueue) {
            opInFlight = false;
            runNextOp();
        }
    }

    private void runNextOp() {
        Runnable next;
        synchronized (gattQueue) {
            if (opInFlight) return;
            next = gattQueue.poll();
            if (next == null) return;
            opInFlight = true;
        }
        mainHandler.postDelayed(opTimeoutRunnable, 3500);
        mainHandler.post(next);
    }

    @SuppressLint("MissingPermission")
    private void enableNotificationsInternal(BluetoothGattCharacteristic c) {
        if (gatt == null) {
            finishOp();
            return;
        }
        try {
            gatt.setCharacteristicNotification(c, true);
            BluetoothGattDescriptor cccd = c.getDescriptor(CCCD_UUID);
            if (cccd == null) {
                finishOp();
                return;
            }
            boolean ok;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                ok = gatt.writeDescriptor(cccd, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
                        == BluetoothGatt.GATT_SUCCESS;
            } else {
                cccd.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);
                ok = gatt.writeDescriptor(cccd);
            }
            if (!ok) finishOp();
        } catch (Exception e) {
            emitLog("Notify setup error: " + e.getMessage());
            finishOp();
        }
    }

    @SuppressLint("MissingPermission")
    private void readCharInternal(BluetoothGattCharacteristic c) {
        if (gatt == null) {
            finishOp();
            return;
        }
        try {
            if (!gatt.readCharacteristic(c)) {
                finishOp();
            }
        } catch (Exception e) {
            emitLog("Read error: " + e.getMessage());
            finishOp();
        }
    }

    @SuppressLint("MissingPermission")
    private void writeCharInternal(BluetoothGattCharacteristic c, byte[] data, String label) {
        if (gatt == null) {
            finishOp();
            return;
        }
        try {
            boolean ok;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                ok = gatt.writeCharacteristic(c, data, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
                        == BluetoothGatt.GATT_SUCCESS;
            } else {
                c.setWriteType(BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT);
                c.setValue(data);
                ok = gatt.writeCharacteristic(c);
            }
            emitLog("TX: " + label);
            if (!ok) {
                emitLog("Write initiation failed for " + label);
                finishOp();
            }
        } catch (Exception e) {
            emitLog("Write error: " + e.getMessage());
            finishOp();
        }
    }

    private void emitLog(String msg) {
        mainHandler.post(() -> listener.onLog(msg));
    }

    private void emitConnState(boolean isScan, boolean isConn, String name) {
        mainHandler.post(() -> listener.onConnectionState(isScan, isConn, name));
    }
}
