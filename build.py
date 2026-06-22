"""
Build standalone executable for Invoice Layout Tool.
Usage: python build.py
Output: dist/InvoiceLayout.exe  (single .exe, ~40 MB, no Python needed)
"""

import subprocess, sys, shutil, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist2"
BUILD = ROOT / "build2"
EXE_NAME = "InvoiceLayout"
SCRIPT = ROOT / "invoice_layout.py"


def clean():
    for d in [DIST, BUILD]:
        if d.exists():
            shutil.rmtree(d)
    for f in ROOT.glob("*.spec"):
        f.unlink()


def build_exe():
    clean()

    hidden = [
        "reportlab.graphics.shapes", "reportlab.graphics.renderPDF",
        "reportlab.graphics.renderPM", "reportlab.lib.rl_accel",
        "reportlab.pdfbase._fontdata_enc_winansi",
        "reportlab.pdfbase._fontdata_enc_macroman",
        "reportlab.pdfbase._fontdata_enc_standard",
        "reportlab.pdfbase._fontdata_enc_symbol",
        "reportlab.pdfbase._fontdata_enc_zapfdingbats",
        "PIL._imagingtk", "PIL.Image", "PIL.ImageTk", "PIL.ImageDraw",
        "fitz", "tkinter", "tkinter.ttk",
        "tkinter.filedialog", "tkinter.messagebox",
    ]

    cmd = [sys.executable, "-m", "PyInstaller",
           "--onefile", "--windowed", "--clean", "--name", EXE_NAME,
           "--distpath", str(DIST), "--workpath", str(BUILD)]
    for h in hidden:
        cmd += ["--hidden-import", h]
    cmd += ["--collect-data", "reportlab", str(SCRIPT)]

    print("=" * 60)
    print("PyInstaller --onefile --windowed")
    print("=" * 60)

    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        print("[FAIL]")
        sys.exit(1)

    exe = DIST / f"{EXE_NAME}.exe"
    if not exe.exists():
        print("[FAIL] .exe not found")
        sys.exit(1)

    mb = exe.stat().st_size / (1024*1024)
    print(f"\nBUILD OK: {exe} ({mb:.1f} MB)")
    return exe


def make_package(exe: Path):
    # README (UTF-8 with BOM for Notepad)
    readme = DIST / "使用说明.txt"
    readme.write_text(
        "=" * 50 + "\n"
        "  PDF 发票 A4 排版工具\n"
        "  PDF Invoice A4 Layout Tool\n"
        "=" * 50 + "\n\n"
        "【使用方法】\n"
        "1. 双击 InvoiceLayout.exe 启动\n"
        "2. 添加发票 PDF 文件\n"
        "3. 设置行列数、份数、缩放、纸张/方向\n"
        "4. 导出 PDF 或直接打印\n\n"
        "【功能】\n"
        "- 自动/手动布局  - 一式多份  - 缩放\n"
        "- A4/Letter  - 纵向/横向  - 中英切换\n"
        "- 直接打印（调用系统打印对话框）\n\n"
        "【系统要求】\n"
        "Windows 10/11 64位  |  无需安装 Python\n\n"
        "【注意】杀毒软件可能误报，请添加信任。\n",
        encoding="utf-8"
    )

    # Launcher batch
    launcher = DIST / "启动发票排版工具.bat"
    launcher.write_text(
        "@echo off\r\nstart \"\" \"%~dp0InvoiceLayout.exe\"\r\n",
        encoding="ascii"
    )

    # ZIP
    zip_path = DIST / "发票排版工具.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(exe, exe.name)
        zf.write(readme, readme.name)
        zf.write(launcher, launcher.name)

    mb = zip_path.stat().st_size / (1024*1024)
    print(f"\nZIP package: {zip_path} ({mb:.1f} MB)")
    print("Ready to share!")
    return zip_path


if __name__ == "__main__":
    exe = build_exe()
    make_package(exe)
