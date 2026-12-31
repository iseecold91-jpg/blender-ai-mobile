"""Adds startup diagnostics to a Blender `android` branch checkout.

Usage: python3 android/apply_patches.py <blender source dir>
Fails loudly if upstream changed, or lacks the Android Vulkan swapchain fix.
"""
import pathlib
import shutil
import sys

blender = pathlib.Path(sys.argv[1])
main = blender / "release/android/app/src/main"
activity = main / "java/org/blender/blender/BlenderActivity.java"
manifest = main / "AndroidManifest.xml"


def edit(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        sys.exit(f"{path.name}: expected exactly one {old!r}")
    path.write_text(text.replace(old, new))


# Regression guard: upstream 0fe933bc + 2ca6aa7b (swapchain crash and composite alpha).
context = (blender / "intern/ghost/intern/GHOST_ContextVK.cc").read_text()
for needed in ("frame_data_.reserve(7);", "VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR"):
    if needed not in context:
        sys.exit(f"Android Vulkan swapchain fix is missing: {needed}")
if "<<<<<<<" in context or ">>>>>>>" in context:
    sys.exit("GHOST_ContextVK.cc has merge conflict markers")

edit(activity, "import java.util.ArrayList;\n",
     "import java.io.FileDescriptor;\nimport java.io.FileOutputStream;\n"
     "import java.util.ArrayList;\nimport android.system.OsConstants;\n")

edit(activity, "    @Override\n    protected String[] getLibraries() {",
     '''    /* Startup diagnostics, read back by DiagnosticsActivity. */
    private File diagnosticsDir() {
        File dir = new File(getFilesDir(), "diagnostics");
        dir.mkdirs();
        return dir;
    }

    private void stage(String message) {
        Log.i(LOG_TAG, "STAGE " + message);
        try (FileOutputStream out = new FileOutputStream(
                 new File(diagnosticsDir(), "startup.txt"), true)) {
            out.write((System.currentTimeMillis() + " " + message + "\\n")
                          .getBytes(StandardCharsets.UTF_8));
        } catch (IOException e) {
            Log.w(LOG_TAG, "Cannot write startup log", e);
        }
    }

    private void startDiagnostics() {
        File dir = diagnosticsDir();
        for (String name : new String[] {"startup.txt", "blender.log", "native.txt"}) {
            new File(dir, name).delete();
        }
        new File(getCacheDir(), "blender.crash.txt").delete();
        try {
            /* Android discards stdout and stderr: keep them for the crash report. */
            FileDescriptor fd = Os.open(new File(dir, "native.txt").getAbsolutePath(),
                                        OsConstants.O_WRONLY | OsConstants.O_CREAT
                                            | OsConstants.O_APPEND, 0600);
            Os.dup2(fd, 1);
            Os.dup2(fd, 2);
            Os.setenv("PYTHONUNBUFFERED", "1", true);
        } catch (Exception e) {
            Log.w(LOG_TAG, "Cannot capture native output", e);
        }
        Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
            stage("JAVA EXCEPTION " + Log.getStackTraceString(error));
            previous.uncaughtException(thread, error);
        });
    }

    @Override
    protected void onPause() {
        stage("activity paused");
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        stage("activity destroyed");
        super.onDestroy();
    }

    @Override
    protected String[] getLibraries() {''')

edit(activity, "        List<String> arguments = new ArrayList<>();\n",
     '''        stage("surface ready, starting Blender main with libraries loaded");
        /* Set again through SDL's native setenv, so that the C library libblender.so uses
         * sees them: under ARM translation Os.setenv() in onCreate is not visible to it. */
        nativeSetenv("BLENDER_ANDROID_EXTRACT_DIR",
                     new File(getFilesDir(), "extract").getAbsolutePath());
        nativeSetenv("HOME", new File(getFilesDir(), "home").getAbsolutePath());
        nativeSetenv("TMPDIR", getCacheDir().getAbsolutePath());
        nativeSetenv("PYTHONUNBUFFERED", "1");
        List<String> arguments = new ArrayList<>();
        Collections.addAll(arguments, "--log", "*", "--log-level", "info", "--log-file",
                           new File(diagnosticsDir(), "blender.log").getAbsolutePath());
''')

edit(activity, "        try {\n            File extractDir = extractIfNeeded();\n",
     '''        startDiagnostics();
        stage("activity created, extracting runtime files");
        try {
            File extractDir = extractIfNeeded();
            stage("runtime files ready");
''')

edit(activity, "        super.onCreate(savedInstanceState);\n",
     '''        stage("loading native libraries and creating the surface");
        super.onCreate(savedInstanceState);
        stage("activity onCreate finished");
''')

edit(manifest, "    </application>", '''        <activity android:name="org.blender.blender.DiagnosticsActivity"
                  android:label="Blender Diagnostics"
                  android:process=":diagnostics"
                  android:taskAffinity="org.blender.blender.diagnostics"
                  android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>''')

shutil.copy(pathlib.Path(__file__).with_name("DiagnosticsActivity.java"), activity.parent)
print("Startup diagnostics applied")
