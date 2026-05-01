"""
setup.py — 将 Python App Packager 自身打包为独立应用

用法：
  macOS (py2app):
    python3 setup.py py2app

  Windows / 跨平台 (PyInstaller):
    pyinstaller packager.spec
"""
import os
import sys
from setuptools import setup


# ---- 动态探测 Tcl/Tk framework 路径 ----
def _find_tcl_tk():
    """只返回实际存在的 .framework 路径。"""
    candidates = [
        "/Library/Frameworks/Tcl.framework",
        "/Library/Frameworks/Tk.framework",
        "/System/Library/Frameworks/Tcl.framework",
        "/System/Library/Frameworks/Tk.framework",
    ]
    return [c for c in candidates if os.path.isdir(c)]


APP = ["app_packager.py"]
DATA_FILES = ["packager_core.py"]

OPTIONS = {
    "plist": {
        "CFBundleName": "Python App Packager",
        "CFBundleDisplayName": "Python App Packager",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleIdentifier": "com.packager.app",
        "NSHighResolutionCapable": True,
    },
    "includes": [
        "tkinter",
        "packager_core",
    ],
    "excludes": [
        "tkinter.test",
    ],
}

frameworks = _find_tcl_tk()
if frameworks:
    OPTIONS["frameworks"] = frameworks

setup(
    app=APP,
    name="Python App Packager",
    version="1.0.0",
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
