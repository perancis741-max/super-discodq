# Bubble Injector — Backend

API internal untuk pipeline: upload APK → parse manifest → inject Floating Bubble → sign → download.

## Prasyarat server

- Java (JDK 11+) — untuk `apktool`
- Android SDK Build-Tools — untuk `zipalign` dan `apksigner` (pastikan ada di `PATH`, atau set env var penuh)
- `apktool.jar` — download dari https://apktool.org
- Python 3.10+

## Install

```bash
pip install -r requirements.txt
```

## Konfigurasi (environment variables)

```bash
export APKTOOL_JAR=/opt/tools/apktool.jar
export ZIPALIGN_BIN=zipalign
export APKSIGNER_BIN=apksigner

export KEYSTORE_PATH=/secrets/release.keystore
export KEYSTORE_PASS=xxxxx
export KEY_ALIAS=myalias
export KEY_PASS=xxxxx

export BUBBLE_TEMPLATE_DIR=/opt/tools/bubble_template
```

**Jangan** commit nilai keystore/password ke git — pakai secret manager atau `.env` yang di-gitignore.

## Menyiapkan template Floating Bubble

`apk_processor.py` tidak menulis smali dari nol. Caranya:

1. Buat project Android Studio kecil berisi `FloatingBubbleService` (Kotlin/Java) + `res/layout/floating_bubble.xml` + ikon.
2. Build APK debug dari project itu.
3. Decode dengan apktool:
   ```bash
   java -jar apktool.jar d bubble-template.apk -o bubble_template_decoded
   ```
4. Salin folder yang relevan ke `BUBBLE_TEMPLATE_DIR`:
   ```
   bubble_template/
   ├── smali_bubble/              # isi: FloatingBubbleService.smali, dst
   ├── res/layout/floating_bubble.xml
   └── res/drawable/ic_bubble.xml
   ```

## Menjalankan

```bash
uvicorn main:app --reload --port 8000
```

Lalu di file HTML frontend, set:
```js
const API_BASE = "http://localhost:8000";
```

## Endpoint

| Method | Path | Keterangan |
|---|---|---|
| POST | `/api/upload` | Multipart field `apk`. Return `job_id` + ringkasan manifest |
| POST | `/api/inject/{job_id}` | Trigger pipeline inject → rebuild → sign (async) |
| GET | `/api/status/{job_id}` | Polling status: `parsed → decoding → injecting → rebuilding → signing → done` / `error` |
| GET | `/api/download/{job_id}` | Download APK hasil, hanya jika status `done` |

## Catatan produksi

- Job disimpan di memory (`dict`) — cocok untuk pemakaian internal/single-instance. Untuk multi-worker, pindahkan ke Redis dan jalankan job lewat Celery/RQ.
- `patch_launcher_activity` pakai regex pada smali — cukup rapuh terhadap APK yang di-obfuscate (ProGuard/R8). Review hasil decompile ulang sebelum dipakai ke build penting.
- Bersihkan folder di `JOBS_DIR` secara berkala (cron/TTL), karena tiap job menyimpan beberapa salinan APK.
