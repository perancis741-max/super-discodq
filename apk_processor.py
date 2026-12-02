import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

from config import (
    APKTOOL_JAR, ZIPALIGN_BIN, APKSIGNER_BIN,
    KEYSTORE_PATH, KEYSTORE_PASS, KEY_ALIAS, KEY_PASS,
    BUBBLE_TEMPLATE_DIR,
)

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ET.register_namespace("android", ANDROID_NS)


class ProcessingError(Exception):
    pass


def _run(cmd, cwd=None):
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise ProcessingError(f"Command failed: {' '.join(cmd)}\n{result.stderr}")
    return result.stdout


# ── 1. Ringkasan cepat (tanpa decode penuh) ───────────────────────────────
def summarize_apk(apk_path: str) -> dict:
    try:
        from androguard.core.apk import APK          # androguard >= 4.0
    except ImportError:
        try:
            from androguard.core.bytecodes.apk import APK   # androguard < 4.0
        except ImportError:
            raise ProcessingError("androguard belum terinstall (pip install androguard)")

    a = APK(apk_path)
    return {
        "package": a.get_package(),
        "version_name": a.get_androidversion_name(),
        "version_code": a.get_androidversion_code(),
        "min_sdk": a.get_min_sdk_version(),
        "target_sdk": a.get_target_sdk_version(),
        "permissions": a.get_permissions(),
        "main_activity": a.get_main_activity(),
    }


# ── 2. Decode dengan apktool ───────────────────────────────────────────────
def decode_apk(apk_path: str, out_dir: str) -> str:
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    _run(["java", "-jar", APKTOOL_JAR, "d", apk_path, "-o", out_dir, "-f"])
    return out_dir


# ── 3a. Patch AndroidManifest.xml ─────────────────────────────────────────
def patch_manifest(decoded_dir: str, package_name: str, service_name: str) -> None:
    manifest_path = os.path.join(decoded_dir, "AndroidManifest.xml")
    tree = ET.parse(manifest_path)
    root = tree.getroot()
    ns = f"{{{ANDROID_NS}}}"

    existing_perms = {p.get(f"{ns}name") for p in root.findall("uses-permission")}
    for perm in ("android.permission.SYSTEM_ALERT_WINDOW",):
        if perm not in existing_perms:
            node = ET.SubElement(root, "uses-permission")
            node.set(f"{ns}name", perm)

    application = root.find("application")
    if application is None:
        raise ProcessingError("Tag <application> tidak ditemukan di manifest")

    already = any(
        s.get(f"{ns}name") == f"{package_name}.floatingbubble.{service_name}"
        for s in application.findall("service")
    )
    if not already:
        service = ET.SubElement(application, "service")
        service.set(f"{ns}name", f"{package_name}.floatingbubble.{service_name}")
        service.set(f"{ns}exported", "false")

    tree.write(manifest_path, encoding="utf-8", xml_declaration=True)


# ── 3b. Copy smali + resource bubble dari template ────────────────────────
def copy_bubble_assets(decoded_dir: str, package_name: str) -> None:
    pkg_path = package_name.split(".")
    dst_smali = os.path.join(decoded_dir, "smali", *pkg_path, "floatingbubble")
    src_smali = os.path.join(BUBBLE_TEMPLATE_DIR, "smali_bubble")

    if not os.path.isdir(src_smali):
        raise ProcessingError(f"Template smali tidak ditemukan di {src_smali}")
    shutil.copytree(src_smali, dst_smali, dirs_exist_ok=True)

    for rel in ("res/layout/floating_bubble.xml", "res/drawable/ic_bubble.xml"):
        src = os.path.join(BUBBLE_TEMPLATE_DIR, rel)
        if os.path.exists(src):
            dst = os.path.join(decoded_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(src, dst)


# ── 3c. Sisipkan trigger start-service di smali Activity utama ───────────
def patch_launcher_activity(decoded_dir: str, package_name: str, main_activity_smali_rel: str, service_name: str) -> None:
    """
    main_activity_smali_rel: path relatif file smali activity utama,
    misal 'smali/com/example/myapp/MainActivity.smali'
    Menyisipkan panggilan startService() tepat sebelum 'return-void' pertama
    di method onCreate. Pendekatan regex ini best-effort — selalu review
    hasil decompile ulang sebelum rilis ke pengguna nyata.
    """
    smali_path = os.path.join(decoded_dir, main_activity_smali_rel)
    if not os.path.exists(smali_path):
        raise ProcessingError(f"Smali activity tidak ditemukan: {smali_path}")

    with open(smali_path, "r", encoding="utf-8") as f:
        content = f.read()

    service_class = f"L{package_name.replace('.', '/')}/floatingbubble/{service_name};"
    inject_snippet = f"""
    new-instance v0, Landroid/content/Intent;
    invoke-direct {{v0, p0, {service_class}}}, Landroid/content/Intent;-><init>(Landroid/content/Context;Ljava/lang/Class;)V
    invoke-virtual {{p0, v0}}, Landroid/app/Activity;->startService(Landroid/content/Intent;)Landroid/content/ComponentName;
"""

    pattern = re.compile(r"(\.method protected onCreate\(.*?\n)(.*?)(\n\s*return-void)", re.DOTALL)
    match = pattern.search(content)
    if not match:
        raise ProcessingError("Pola onCreate tidak ditemukan — sisipkan manual atau sesuaikan regex")

    patched = content[:match.end(2)] + inject_snippet + content[match.end(2):]
    with open(smali_path, "w", encoding="utf-8") as f:
        f.write(patched)


# ── 4. Rebuild ──────────────────────────────────────────────────────────
def rebuild_apk(decoded_dir: str, output_apk: str) -> str:
    _run(["java", "-jar", APKTOOL_JAR, "b", decoded_dir, "-o", output_apk])
    return output_apk


# ── 5. Zipalign + sign ──────────────────────────────────────────────────
def align_and_sign(unsigned_apk: str, aligned_apk: str, signed_apk: str) -> str:
    if not all([KEYSTORE_PATH, KEYSTORE_PASS, KEY_ALIAS, KEY_PASS]):
        raise ProcessingError("Konfigurasi keystore belum lengkap (lihat env vars di config.py)")

    _run([ZIPALIGN_BIN, "-f", "-p", "4", unsigned_apk, aligned_apk])
    _run([
        APKSIGNER_BIN, "sign",
        "--ks", KEYSTORE_PATH,
        "--ks-pass", f"pass:{KEYSTORE_PASS}",
        "--key-pass", f"pass:{KEY_PASS}",
        "--ks-key-alias", KEY_ALIAS,
        "--out", signed_apk,
        aligned_apk,
    ])
    _run([APKSIGNER_BIN, "verify", signed_apk])
    return signed_apk
