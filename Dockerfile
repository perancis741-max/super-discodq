
FROM eclipse-temurin:17-jdk-jammy

# ── System deps ────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y \
    wget unzip python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

# ── Android SDK command-line tools (untuk zipalign & apksigner) ─────────
ENV ANDROID_SDK_ROOT=/opt/android-sdk
RUN mkdir -p $ANDROID_SDK_ROOT/cmdline-tools && \
    wget -q https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip -O /tmp/cmdtools.zip && \
    unzip -q /tmp/cmdtools.zip -d $ANDROID_SDK_ROOT/cmdline-tools && \
    mv $ANDROID_SDK_ROOT/cmdline-tools/cmdline-tools $ANDROID_SDK_ROOT/cmdline-tools/latest && \
    rm /tmp/cmdtools.zip

ENV PATH="$ANDROID_SDK_ROOT/cmdline-tools/latest/bin:$ANDROID_SDK_ROOT/build-tools/34.0.0:$PATH"

RUN yes | $ANDROID_SDK_ROOT/cmdline-tools/latest/bin/sdkmanager --licenses > /dev/null && \
    $ANDROID_SDK_ROOT/cmdline-tools/latest/bin/sdkmanager "build-tools;34.0.0" "platform-tools"

# ── apktool ──────────────────────────────────────────────────────────────
RUN mkdir -p /opt/tools && \
    wget -q https://raw.githubusercontent.com/iBotPeaches/Apktool/master/scripts/linux/apktool -O /usr/local/bin/apktool-wrapper && \
    wget -q https://github.com/iBotPeaches/Apktool/releases/download/v2.9.3/apktool_2.9.3.jar -O /opt/tools/apktool.jar

# ── App ──────────────────────────────────────────────────────────────────
WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .

# Template floating bubble di-bake ke image lewat folder ini (lihat DEPLOY.md)
# COPY bubble_template /opt/tools/bubble_template

ENV APKTOOL_JAR=/opt/tools/apktool.jar
ENV ZIPALIGN_BIN=$ANDROID_SDK_ROOT/build-tools/34.0.0/zipalign
ENV APKSIGNER_BIN=$ANDROID_SDK_ROOT/build-tools/34.0.0/apksigner
ENV BUBBLE_TEMPLATE_DIR=/opt/tools/bubble_template
ENV JOBS_DIR=/tmp/bubble_jobs

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
