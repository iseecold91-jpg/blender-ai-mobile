/* SPDX-License-Identifier: GPL-3.0-or-later */
package org.blender.blender;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.FeatureInfo;
import android.os.Build;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Date;

/**
 * Crash report screen with its own launcher icon. Runs in a separate process and loads no native
 * code, so it still opens when Blender cannot.
 */
public class DiagnosticsActivity extends Activity {
    private static final int SECTION_LIMIT = 12000;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        final String report = buildReport();

        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setFitsSystemWindows(true);
        Button share = new Button(this);
        share.setText("Share report");
        share.setOnClickListener(v -> startActivity(Intent.createChooser(
            new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, report),
            "Share report")));
        Button copy = new Button(this);
        copy.setText("Copy report");
        copy.setOnClickListener(v -> getSystemService(ClipboardManager.class)
            .setPrimaryClip(ClipData.newPlainText("Blender report", report)));
        TextView text = new TextView(this);
        text.setTextIsSelectable(true);
        text.setTextSize(11);
        text.setText(report);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(text);
        layout.addView(share);
        layout.addView(copy);
        layout.addView(scroll);
        setContentView(layout);
    }

    private String buildReport() {
        StringBuilder out = new StringBuilder("BLENDER DIAGNOSTICS\n");
        out.append("Device: ").append(Build.MANUFACTURER).append(' ').append(Build.MODEL)
           .append("\nAndroid: ").append(Build.VERSION.RELEASE).append(" (API ")
           .append(Build.VERSION.SDK_INT).append(")\nHardware: ").append(Build.HARDWARE);
        if (Build.VERSION.SDK_INT >= 31) {
            out.append(" / ").append(Build.SOC_MANUFACTURER).append(' ').append(Build.SOC_MODEL);
        }
        out.append("\nABIs: ").append(String.join(", ", Build.SUPPORTED_ABIS));
        ActivityManager manager = getSystemService(ActivityManager.class);
        ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
        manager.getMemoryInfo(memory);
        out.append("\nRAM MB: ").append(memory.totalMem >> 20)
           .append(" (free ").append(memory.availMem >> 20).append(")\n");
        for (FeatureInfo feature : getPackageManager().getSystemAvailableFeatures()) {
            if (feature.name != null && feature.name.startsWith("android.hardware.vulkan")) {
                out.append(feature.name).append(" = 0x")
                   .append(Integer.toHexString(feature.version)).append('\n');
            }
        }

        File logs = new File(getFilesDir(), "diagnostics");
        section(out, "Previous exits", exits(manager));
        section(out, "Startup stages", read(new File(logs, "startup.txt")));
        section(out, "Blender crash file", read(new File(getCacheDir(), "blender.crash.txt")));
        section(out, "Blender log", read(new File(logs, "blender.log")));
        section(out, "Native output", read(new File(logs, "native.txt")));
        section(out, "Android log", logcat());
        return out.toString();
    }

    private static void section(StringBuilder out, String title, String body) {
        if (body.length() > SECTION_LIMIT) {
            /* Keep the start (first errors) and the end (last words before a crash). */
            body = body.substring(0, SECTION_LIMIT / 3) + "\n[...]\n"
                   + body.substring(body.length() - SECTION_LIMIT * 2 / 3);
        }
        out.append("\n=== ").append(title).append(" ===\n")
           .append(body.isEmpty() ? "(none)" : body).append('\n');
    }

    private String exits(ActivityManager manager) {
        if (Build.VERSION.SDK_INT < 30) {
            return "Needs Android 11 or newer.";
        }
        StringBuilder out = new StringBuilder();
        boolean traced = false;
        for (ApplicationExitInfo info : manager.getHistoricalProcessExitReasons(null, 0, 8)) {
            if (info.getProcessName().endsWith(":diagnostics")) {
                continue;
            }
            int reason = info.getReason();
            out.append(new Date(info.getTimestamp())).append(": ").append(reasonName(reason))
               .append(" status=").append(info.getStatus())
               .append(" ").append(info.getDescription()).append('\n');
            boolean hasTrace = reason == ApplicationExitInfo.REASON_CRASH_NATIVE
                               || reason == ApplicationExitInfo.REASON_ANR;
            if (hasTrace && !traced) {
                try (InputStream in = info.getTraceInputStream()) {
                    if (in != null) {
                        out.append("Trace of this exit:\n").append(printable(in)).append('\n');
                        traced = true;
                    }
                } catch (IOException e) {
                    out.append("Trace unreadable: ").append(e).append('\n');
                }
            }
        }
        return out.toString();
    }

    private static String reasonName(int reason) {
        switch (reason) {
            case ApplicationExitInfo.REASON_CRASH_NATIVE: return "CRASH_NATIVE";
            case ApplicationExitInfo.REASON_CRASH: return "CRASH_JAVA";
            case ApplicationExitInfo.REASON_ANR: return "NOT_RESPONDING";
            case ApplicationExitInfo.REASON_LOW_MEMORY: return "LOW_MEMORY";
            case ApplicationExitInfo.REASON_SIGNALED: return "KILLED_BY_SIGNAL";
            case ApplicationExitInfo.REASON_EXIT_SELF: return "EXITED_ITSELF";
            case ApplicationExitInfo.REASON_USER_REQUESTED: return "CLOSED_BY_USER";
            default: return "reason " + reason;
        }
    }

    /* Native tombstones are protocol buffers: keep the readable strings (libraries, functions,
     * abort message). */
    private static String printable(InputStream in) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        for (int n; (n = in.read(buffer)) > 0 && bytes.size() < 4_000_000;) {
            bytes.write(buffer, 0, n);
        }
        StringBuilder out = new StringBuilder();
        StringBuilder run = new StringBuilder();
        for (byte b : bytes.toByteArray()) {
            if (b >= 32 && b < 127) {
                run.append((char) b);
                continue;
            }
            if (run.length() >= 4 && out.length() < SECTION_LIMIT / 2) {
                out.append(run).append('\n');
            }
            run.setLength(0);
        }
        return out.toString();
    }

    private static String read(File file) {
        try {
            return file.isFile()
                ? new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8) : "";
        } catch (IOException | OutOfMemoryError e) {
            return "Unreadable: " + e;
        }
    }

    private static String logcat() {
        StringBuilder out = new StringBuilder();
        try {
            Process process = new ProcessBuilder(
                "logcat", "-d", "-t", "600", "*:I").redirectErrorStream(true).start();
            try (BufferedReader reader = new BufferedReader(
                     new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
                for (String line; (line = reader.readLine()) != null;) {
                    out.append(line).append('\n');
                }
            }
        } catch (IOException e) {
            out.append("Unavailable: ").append(e);
        }
        return out.toString();
    }
}
