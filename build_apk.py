"""
一键构建独立可安装安卓 APK（课小助.apk）
无需 Android Studio / Gradle，直接使用 JDK 17 + Android SDK Build-Tools (aapt2 + javac + d8 + zipalign + apksigner)
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.resolve()
STATIC_DIR = ROOT / "static"
ANDROID_DIR = ROOT / "android"
BUILD_DIR = ANDROID_DIR / "build"
ASSETS_WWW = ANDROID_DIR / "assets" / "www"
RES_DIR = ANDROID_DIR / "res"
SRC_DIR = ANDROID_DIR / "src"

JDK_ROOT = next(Path(r"D:\android-tools\jdk").glob("jdk-*"))
SDK_ROOT = Path(r"D:\android-tools\sdk")
BUILD_TOOLS = SDK_ROOT / "build-tools" / "36.0.0"
ANDROID_JAR = SDK_ROOT / "platforms" / "android-36" / "android.jar"

JAVAC = JDK_ROOT / "bin" / "javac.exe"
KEYTOOL = JDK_ROOT / "bin" / "keytool.exe"
AAPT2 = BUILD_TOOLS / "aapt2.exe"
D8 = BUILD_TOOLS / "d8.bat"
ZIPALIGN = BUILD_TOOLS / "zipalign.exe"
APKSIGNER = BUILD_TOOLS / "apksigner.bat"

KEYSTORE = ANDROID_DIR / "classnote-release.jks"
OUTPUT_APK = ROOT / "课小助.apk"


def run(cmd: list[str], cwd: Path | None = None) -> None:
    env = os.environ.copy()
    env["JAVA_HOME"] = str(JDK_ROOT)
    env["PATH"] = f"{JDK_ROOT / 'bin'};{env.get('PATH', '')}"
    print(">>", " ".join(str(x) for x in cmd))
    res = subprocess.run(cmd, cwd=str(cwd or ROOT), env=env, capture_output=True, text=True, errors="replace")
    if res.stdout.strip():
        print(res.stdout.strip())
    if res.returncode != 0:
        if res.stderr.strip():
            print("STDERR:", res.stderr.strip())
        raise RuntimeError(f"Command failed ({res.returncode}): {cmd[0]}")


def draw_sparkle_icon(size: int, bg_mode: str = "launcher") -> Image.Image:
    """高倍率超采样绘制 Claude 暖白陶土八芒星 App 图标 / 状态栏图标"""
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx = cy = s / 2.0
    if bg_mode == "launcher":
        pad = int(s * 0.04)
        rad = int(s * 0.24)
        # 暖白纸面底色 + 陶土极细描边
        draw.rounded_rectangle(
            [pad, pad, s - pad, s - pad],
            radius=rad,
            fill=(250, 249, 245, 255),
            outline=(232, 224, 212, 255),
            width=max(2, int(s * 0.015)),
        )
        # 柔和陶土内圆晕
        r_soft = s * 0.34
        draw.ellipse(
            [cx - r_soft, cy - r_soft, cx + r_soft, cy + r_soft],
            fill=(251, 240, 235, 255),
        )
        stroke_color = (217, 119, 87, 255)
        ray_len = s * 0.27
        ray_w = max(4, int(s * 0.055))
    else:
        # 状态栏通知图标必须是纯白剪影 + 透明背景
        stroke_color = (255, 255, 255, 255)
        ray_len = s * 0.36
        ray_w = max(3, int(s * 0.095))

    # 绘制 8 条等距射线（圆头）
    for i in range(8):
        angle = math.radians(i * 45)
        length = ray_len if i % 2 == 0 else ray_len * 0.88
        x1 = cx + math.cos(angle) * (ray_w * 0.35)
        y1 = cy + math.sin(angle) * (ray_w * 0.35)
        x2 = cx + math.cos(angle) * length
        y2 = cy + math.sin(angle) * length
        draw.line([x1, y1, x2, y2], fill=stroke_color, width=ray_w)
        r_cap = ray_w / 2.0
        draw.ellipse([x2 - r_cap, y2 - r_cap, x2 + r_cap, y2 + r_cap], fill=stroke_color)

    # 中心圆点衔接
    r_mid = ray_w * 0.72
    draw.ellipse([cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid], fill=stroke_color)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_icons() -> None:
    densities = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder, px in densities.items():
        d = RES_DIR / folder
        d.mkdir(parents=True, exist_ok=True)
        draw_sparkle_icon(px, "launcher").save(d / "ic_launcher.png")

    stat_dir = RES_DIR / "drawable-xhdpi"
    stat_dir.mkdir(parents=True, exist_ok=True)
    draw_sparkle_icon(48, "stat").save(stat_dir / "ic_stat_spark.png")
    print("Generated Claude-style app icons.")


def prepare_web_assets() -> None:
    if ASSETS_WWW.exists():
        shutil.rmtree(ASSETS_WWW)
    ASSETS_WWW.mkdir(parents=True, exist_ok=True)

    for file in STATIC_DIR.iterdir():
        if not file.is_file():
            continue
        dst = ASSETS_WWW / file.name
        if file.name == "index.html":
            html = file.read_text(encoding="utf-8")
            # 将 /static/ 路径改为相对路径 ./ 以支持 file:///android_asset/www/ 离线加载
            html = html.replace('href="/static/', 'href="./').replace('src="/static/', 'src="./')
            dst.write_text(html, encoding="utf-8")
        else:
            shutil.copy2(file, dst)
    print("Prepared offline web assets in android/assets/www.")


def ensure_keystore() -> None:
    if KEYSTORE.exists():
        return
    run(
        [
            str(KEYTOOL),
            "-genkeypair",
            "-v",
            "-keystore",
            str(KEYSTORE),
            "-storepass",
            "classnote2026",
            "-keypass",
            "classnote2026",
            "-alias",
            "classnote",
            "-keyalg",
            "RSA",
            "-keysize",
            "2048",
            "-validity",
            "10000",
            "-dname",
            "CN=ClassNote AI, OU=Campus, O=ClassNote, L=Beijing, S=Beijing, C=CN",
        ]
    )


def build_apk() -> None:
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    gen_dir = BUILD_DIR / "gen"
    obj_dir = BUILD_DIR / "obj"
    dex_dir = BUILD_DIR / "dex"
    res_flat = BUILD_DIR / "res_flat.zip"
    for d in (gen_dir, obj_dir, dex_dir):
        d.mkdir(parents=True, exist_ok=True)

    generate_icons()
    prepare_web_assets()
    ensure_keystore()

    # 1. 编译资源
    run([str(AAPT2), "compile", "--dir", str(RES_DIR), "-o", str(res_flat)])

    # 2. 链接资源与 assets 生成基础 APK + R.java
    unsigned_apk = BUILD_DIR / "app-unsigned.apk"
    run(
        [
            str(AAPT2),
            "link",
            "-I",
            str(ANDROID_JAR),
            "--manifest",
            str(ANDROID_DIR / "AndroidManifest.xml"),
            "-A",
            str(ANDROID_DIR / "assets"),
            "--java",
            str(gen_dir),
            "-o",
            str(unsigned_apk),
            str(res_flat),
        ]
    )

    # 3. 编译 Java 源码
    java_files = [str(p) for p in SRC_DIR.rglob("*.java")] + [str(p) for p in gen_dir.rglob("*.java")]
    run(
        [
            str(JAVAC),
            "--release",
            "8",
            "-encoding",
            "UTF-8",
            "-classpath",
            str(ANDROID_JAR),
            "-d",
            str(obj_dir),
            *java_files,
        ]
    )

    # 4. 打包 classes.dex
    class_files = [str(p) for p in obj_dir.rglob("*.class")]
    run([str(D8), "--min-api", "26", "--lib", str(ANDROID_JAR), "--output", str(dex_dir), *class_files])

    # 5. 将 classes.dex 注入 APK
    with zipfile.ZipFile(unsigned_apk, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(dex_dir / "classes.dex", "classes.dex")

    # 6. zipalign 对齐
    aligned_apk = BUILD_DIR / "app-aligned.apk"
    run([str(ZIPALIGN), "-f", "-p", "4", str(unsigned_apk), str(aligned_apk)])

    # 7. apksigner 签名（v1 + v2 + v3 全兼容）
    run(
        [
            str(APKSIGNER),
            "sign",
            "--ks",
            str(KEYSTORE),
            "--ks-pass",
            "pass:classnote2026",
            "--key-pass",
            "pass:classnote2026",
            "--ks-key-alias",
            "classnote",
            "--out",
            str(OUTPUT_APK),
            str(aligned_apk),
        ]
    )

    # 8. 验签与检查包信息
    run([str(APKSIGNER), "verify", "--verbose", str(OUTPUT_APK)])
    size_kb = OUTPUT_APK.stat().st_size / 1024.0
    print(f"\nBUILD SUCCESS: {OUTPUT_APK} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    build_apk()
