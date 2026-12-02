import os

# ── Tools (harus sudah terpasang di server) ──────────────────────────────
APKTOOL_JAR   = os.environ.get("APKTOOL_JAR", "/opt/tools/apktool.jar")
ZIPALIGN_BIN  = os.environ.get("ZIPALIGN_BIN", "zipalign")   # dari Android SDK build-tools
APKSIGNER_BIN = os.environ.get("APKSIGNER_BIN", "apksigner") # dari Android SDK build-tools

# ── Keystore signing (JANGAN commit nilai asli ke git) ───────────────────
KEYSTORE_PATH  = os.environ.get("KEYSTORE_PATH", "/secrets/release.keystore")
KEYSTORE_PASS  = os.environ.get("KEYSTORE_PASS", "")
KEY_ALIAS      = os.environ.get("KEY_ALIAS", "")
KEY_PASS       = os.environ.get("KEY_PASS", "")

# ── Template Floating Bubble (hasil decode APK template kamu sendiri) ───
# Isi folder ini dengan smali service + layout + drawable floating bubble
# yang sudah dicompile dari project Android Studio terpisah (lihat README).
BUBBLE_TEMPLATE_DIR = os.environ.get("BUBBLE_TEMPLATE_DIR", "/opt/tools/bubble_template")

# ── Storage job sementara ─────────────────────────────────────────────────
JOBS_DIR = os.environ.get("JOBS_DIR", "/tmp/bubble_jobs")
os.makedirs(JOBS_DIR, exist_ok=True)
