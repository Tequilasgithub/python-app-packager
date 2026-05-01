# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec — 将 Python App Packager 打包为 Windows .exe

用法：
    pyinstaller packager.spec
"""

a = Analysis(
    ['app_packager.py', 'packager_core.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['tkinter', 'packager_core'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter.test'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Python App Packager',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # 不显示终端窗口（GUI 应用）
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,              # 可替换为 .ico 路径
)
