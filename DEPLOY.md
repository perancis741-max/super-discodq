# Panduan Supaya Beneran Jalan (End-to-End)

Ada 3 bagian yang HARUS selesai semua. Kalau salah satu dilewat, fitur inject akan gagal.

---

## Bagian A — Siapkan Template Floating Bubble

Source-nya sudah ada di `bubble_template_source/` (service + layout + icon).

1. Buka Android Studio, buat project baru kosong, package name bebas misal `com.example.bubbletemplate`.
2. Copy isi `bubble_template_source/src/main/java/...` dan `res/...` ke project itu (timpa struktur default).
3. Build APK debug (**Build > Build Bundle(s)/APK(s) > Build APK(s)**). Hasilnya `app-debug.apk`.
4. Decode APK itu di komputer kamu (butuh apktool + Java terinstall lokal):
   ```bash
   java -jar apktool.jar d app-debug.apk -o bubble_template_decoded
   ```
5. Dari hasil decode, ambil 3 hal ini dan susun jadi folder `bubble_template/`:
   ```
   bubble_template/
   ├── smali_bubble/                        ← dari bubble_template_decoded/smali/com/example/bubbletemplate/floatingbubble/
   ├── res/layout/floating_bubble.xml
   └── res/drawable/ic_bubble.xml
   ```
6. Taruh folder `bubble_template/` ini di dalam folder `bubble-injector-backend/` (sejajar dengan `Dockerfile`).
7. Buka `Dockerfile`, hapus tanda `#` di baris ini supaya template ikut ter-bake ke image:
   ```dockerfile
   COPY bubble_template /opt/tools/bubble_template
   ```

> Catatan: karena package name template (`com.example.bubbletemplate`) beda dengan package APK target kamu, `apk_processor.py` otomatis menaruh ulang smali ini ke path package APK target saat proses inject (lihat fungsi `copy_bubble_assets`). Kamu tidak perlu rename manual.

---

## Bagian B — Siapkan Keystore

Kalau belum punya keystore signing sendiri:

```bash
keytool -genkeypair -v \
  -keystore release.keystore \
  -alias mybubblekey \
  -keyalg RSA -keysize 2048 -validity 10000
```

Simpan baik-baik: `release.keystore`, alias (`mybubblekey`), password keystore, password key.

---

## Bagian C — Deploy Backend ke Railway

Vercel tidak bisa (sudah dibahas). **Railway** paling gampang karena support Dockerfile langsung dan kasih URL public otomatis.

1. Buat akun di https://railway.app
2. **New Project > Deploy from GitHub repo** — push folder `bubble-injector-backend/` (sudah berisi `Dockerfile`, `bubble_template/`) ke repo GitHub kamu dulu.
   - Kalau belum mau pakai GitHub: Railway juga punya CLI (`railway up`) yang bisa deploy langsung dari folder lokal tanpa push ke GitHub publik.
3. Railway otomatis mendeteksi `Dockerfile` dan build image (install Java + Android SDK + apktool — proses build pertama agak lama, wajar).
4. Di tab **Variables**, set environment variables:
   ```
   KEYSTORE_PASS=...
   KEY_ALIAS=mybubblekey
   KEY_PASS=...
   ```
5. Keystore file-nya sendiri (`release.keystore`) perlu ikut masuk ke image — cara paling simpel: taruh file itu juga di folder `bubble-injector-backend/secrets/release.keystore`, tambahkan di `Dockerfile`:
   ```dockerfile
   COPY secrets/release.keystore /secrets/release.keystore
   ENV KEYSTORE_PATH=/secrets/release.keystore
   ```
   **Jangan push folder `secrets/` ke GitHub public** — kalau repo publik, gunakan Railway Volume atau secret file upload alih-alih commit ke repo.
6. Setelah deploy sukses, Railway kasih URL publik, misal:
   ```
   https://bubble-injector-production.up.railway.app
   ```

---

## Bagian D — Sambungkan Frontend

Di `index.html` (atau `frontend.html`), ubah satu baris:
```js
const API_BASE = "https://bubble-injector-production.up.railway.app";
```

Upload ulang `index.html` ini ke Vercel (drag-drop seperti biasa, atau yang dari `bubble-injector-vercel-ready.zip`, cukup ganti isi `API_BASE` lalu zip ulang).

---

## Checklist akhir sebelum tes

- [ ] `bubble_template/` sudah ada isinya (bukan folder kosong) dan di-COPY di Dockerfile
- [ ] Env var keystore sudah diisi lengkap di Railway
- [ ] Build Railway sukses tanpa error (cek tab **Deployments > Logs**)
- [ ] `API_BASE` di frontend sudah diarahkan ke URL Railway
- [ ] Test upload APK kecil dulu, lihat tab Logs Railway kalau ada error di step inject/sign
