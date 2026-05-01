"""
packager_core.py — 跨平台 Python 应用打包核心逻辑

macOS:  py2app
Windows: PyInstaller
"""

from __future__ import annotations

import ast
import os
import sys
import shutil
import subprocess
from typing import Callable, List, Optional, Sequence


# ---------------------------------------------------------------------------
# 公开 API
# ---------------------------------------------------------------------------

def package_app(
    *,
    entry_script: str,
    app_name: str,
    app_version: str,
    tool: str = "py2app",        # "py2app" | "pyinstaller"
    icon_path: str = "",
    output_dir: str = "",
    extra_packages: Optional[List[str]] = None,
    extra_files: Optional[List[str]] = None,
    on_output: Optional[Callable[[str], None]] = None,
) -> bool:
    """打包一个 Python 脚本为独立应用。

    tool 可选值:
      - "py2app"          macOS 专用
      - "pyinstaller"     macOS / Linux 跨平台
      - "pyinstaller-win" Windows（指定 .exe 扩展名）
    """

    if tool == "py2app":
        return _package_macos_py2app(
            entry_script=entry_script,
            app_name=app_name,
            app_version=app_version,
            icon_path=icon_path,
            output_dir=output_dir,
            extra_packages=extra_packages,
            extra_files=extra_files,
            on_output=on_output,
        )
    elif tool == "pyinstaller":
        return _package_pyinstaller(
            entry_script=entry_script,
            app_name=app_name,
            app_version=app_version,
            icon_path=icon_path,
            output_dir=output_dir,
            extra_packages=extra_packages,
            extra_files=extra_files,
            on_output=on_output,
        )
    else:
        _emit(on_output, f"[ERROR] 不支持的打包工具: {tool}")
        return False


def cleanup_build_files(
    entry_script: str,
    on_output: Optional[Callable[[str], None]] = None,
) -> None:
    """清理入口脚本所在目录下的打包临时文件。

    删除：build/  dist/  setup.py（仅当它是自动生成的） *.spec
    """
    project_dir = os.path.dirname(os.path.abspath(entry_script))
    targets = [
        os.path.join(project_dir, "build"),
        os.path.join(project_dir, "dist"),
    ]

    # 清理 setup.py —— 只删有"自动生成"标记的
    setup_path = os.path.join(project_dir, "setup.py")
    if os.path.isfile(setup_path):
        try:
            with open(setup_path, "r") as f:
                first_lines = "".join(f.readline() for _ in range(4))
            if "自动生成" in first_lines or "Python App Packager" in first_lines:
                targets.append(setup_path)
        except Exception:
            pass

    # .spec 文件
    for fname in os.listdir(project_dir):
        if fname.endswith(".spec"):
            targets.append(os.path.join(project_dir, fname))

    for p in targets:
        if not os.path.exists(p):
            continue
        _emit(on_output, f"[CLEAN] {p}")
        try:
            if os.path.isdir(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        except Exception as exc:
            _emit(on_output, f"[WARN] 无法删除 {p}: {exc}")

    _emit(on_output, "[OK] 清理完成。")


# ---------------------------------------------------------------------------
# 脚本分析
# ---------------------------------------------------------------------------

def analyze_script_imports(entry_script: str) -> List[str]:
    """解析 Python 脚本，返回它直接 import 的顶层模块名列表。

    例如脚本写了 ``import tkinter`` 或 ``from tkinter import ...``，
    都会返回包含 ``"tkinter"`` 的列表。
    """
    try:
        with open(entry_script, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except Exception:
        return []

    imports: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                imports.append(top)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                top = node.module.split(".")[0]
                imports.append(top)

    # 去重并保持顺序
    seen: set = set()
    result: List[str] = []
    for m in imports:
        if m not in seen:
            seen.add(m)
            result.append(m)
    return result


def _uses_tkinter(entry_script: str) -> bool:
    """检测入口脚本是否使用了 tkinter。"""
    return "tkinter" in analyze_script_imports(entry_script)


# ---------------------------------------------------------------------------
# macOS — py2app
# ---------------------------------------------------------------------------

def _package_macos_py2app(
    *,
    entry_script: str,
    app_name: str,
    app_version: str,
    icon_path: str,
    output_dir: str,
    extra_packages: Optional[List[str]],
    extra_files: Optional[List[str]],
    on_output: Optional[Callable[[str], None]],
) -> bool:

    _emit(on_output, "[INFO] 检查 py2app 是否已安装 ...")
    if not _check_module("py2app"):
        _emit(on_output, "[ERROR] py2app 未安装，请先在终端执行：")
        _emit(on_output, "  pip3 install py2app --break-system-packages")
        return False

    project_dir = os.path.dirname(os.path.abspath(entry_script))
    if not output_dir:
        output_dir = os.path.join(project_dir, "dist")

    # 清理旧构建（只删和本次打包相关的，绝不删用户目录）
    build_dir = os.path.join(project_dir, "build")
    if os.path.exists(build_dir):
        _emit(on_output, f"[INFO] 清理: {build_dir}")
        shutil.rmtree(build_dir, ignore_errors=True)

    # 只删除即将生成的 .app，保护 output_dir 中的其他文件
    target_app = os.path.join(output_dir, f"{app_name}.app")
    if os.path.exists(target_app):
        _emit(on_output, f"[INFO] 清理旧 app: {target_app}")
        shutil.rmtree(target_app, ignore_errors=True)

    # 生成 setup.py
    setup_path = os.path.join(project_dir, "setup.py")
    _emit(on_output, "[INFO] 生成 setup.py ...")

    options = _build_py2app_options(
        app_name=app_name,
        app_version=app_version,
        icon_path=icon_path,
        extra_packages=extra_packages,
    )

    setup_content = _render_setup_py(
        app_name=app_name,
        app_version=app_version,
        entry_script=os.path.basename(entry_script),
        options=options,
        extra_files=extra_files,
    )

    with open(setup_path, "w", encoding="utf-8") as f:
        f.write(setup_content)

    # 执行 py2app
    python_exe = sys.executable
    _emit(on_output, f"[INFO] 使用 Python: {python_exe}")
    _emit(on_output, "[INFO] 开始打包（py2app）...")

    cmd = [python_exe, setup_path, "py2app"]
    success = _run_cmd(cmd, cwd=project_dir, on_output=on_output)

    if success:
        app_path = os.path.join(output_dir, f"{app_name}.app")
        _emit(on_output, f"[OK] 打包完成！")
        _emit(on_output, f"  -> {app_path}")
    else:
        _emit(on_output, "[FAIL] 打包失败，上方日志中有错误详情。")

    return success


def _build_py2app_options(
    app_name: str,
    app_version: str,
    icon_path: str,
    extra_packages: Optional[List[str]],
) -> str:
    """构造 py2app OPTIONS 字典。极简——只放 plist 和用户指定的额外包，
    不干涉 py2app 的依赖自动发现，避免 macholib 冲突。"""
    lines: List[str] = []

    # plist
    plist_entries = [
        f"        'CFBundleName': '{app_name}',",
        f"        'CFBundleDisplayName': '{app_name}',",
        f"        'CFBundleShortVersionString': '{app_version}',",
    ]
    if icon_path and os.path.exists(icon_path):
        plist_entries.append(f"        'CFBundleIconFile': '{os.path.basename(icon_path)}',")

    lines.append("    'plist': {")
    lines.extend(plist_entries)
    lines.append("    },")

    # 用户额外指定的包
    extra = list(extra_packages or [])
    if extra:
        quoted = ", ".join(f"'{p}'" for p in extra)
        lines.append(f"    'includes': [{quoted}],")

    return "\n".join(lines)


def _find_tcl_tk_frameworks() -> Sequence[str]:
    """探测当前 Python 环境下的 Tcl/Tk .framework 实际路径。"""
    candidates: List[str] = [
        "/Library/Frameworks/Tcl.framework",
        "/Library/Frameworks/Tk.framework",
        "/System/Library/Frameworks/Tcl.framework",
        "/System/Library/Frameworks/Tk.framework",
    ]
    return [c for c in candidates if os.path.isdir(c)]


def _render_setup_py(
    app_name: str,
    app_version: str,
    entry_script: str,
    options: str,
    extra_files: Optional[List[str]],
) -> str:
    """渲染 py2app setup.py 内容。"""
    data_files = ""
    if extra_files:
        paths = ", ".join(f"'{f}'" for f in extra_files)
        data_files = f"    DATA_FILES = [{paths}]\n"

    return f'''"""
自动生成的 setup.py — 由 Python App Packager 创建
"""
import sys
from setuptools import setup

APP = ['{entry_script}']
{data_files}
OPTIONS = {{
{options}
}}

setup(
    app=APP,
    name='{app_name}',
    version='{app_version}',
    options={{'py2app': OPTIONS}},
    setup_requires=['py2app'],
)
'''


# ---------------------------------------------------------------------------
# Windows — PyInstaller
# ---------------------------------------------------------------------------

def _package_pyinstaller(
    *,
    entry_script: str,
    app_name: str,
    app_version: str,
    icon_path: str,
    output_dir: str,
    extra_packages: Optional[List[str]],
    extra_files: Optional[List[str]],
    on_output: Optional[Callable[[str], None]],
) -> bool:

    _emit(on_output, f"[INFO] 检查 PyInstaller (当前 Python: {sys.executable}) ...")
    if not _check_module("PyInstaller"):
        _emit(on_output, f"[ERROR] PyInstaller 未安装到当前 Python ({sys.executable})。")
        _emit(on_output, "[ERROR] 请在终端执行：")
        _emit(on_output, f"  {sys.executable} -m pip install pyinstaller --break-system-packages")
        return False

    # 分析入口脚本
    script_imports = analyze_script_imports(entry_script)
    _emit(on_output, f"[INFO] 检测到脚本导入的模块: {', '.join(script_imports) if script_imports else '(未检测到)'}")

    project_dir = os.path.dirname(os.path.abspath(entry_script))
    if not output_dir:
        output_dir = os.path.join(project_dir, "dist")

    # 清理旧产物
    build_dir = os.path.join(project_dir, "build")
    if os.path.exists(build_dir):
        _emit(on_output, f"[INFO] 清理: {build_dir}")
        shutil.rmtree(build_dir, ignore_errors=True)

    # 只删除即将生成的产物（.app on macOS, .exe on Windows）
    if sys.platform == "darwin":
        target = os.path.join(output_dir, f"{app_name}.app")
    elif sys.platform == "win32":
        target = os.path.join(output_dir, f"{app_name}.exe")
    else:
        target = os.path.join(output_dir, app_name)
    if os.path.exists(target):
        _emit(on_output, f"[INFO] 清理旧产物: {target}")
        if os.path.isdir(target):
            shutil.rmtree(target, ignore_errors=True)
        else:
            os.remove(target)

    spec_file = os.path.join(project_dir, f"{app_name}.spec")
    if os.path.exists(spec_file):
        os.remove(spec_file)

    # 构造 PyInstaller 命令
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", app_name,
        "--distpath", output_dir,
        "--workpath", build_dir,
        "--onefile",
        "--windowed",
        "--clean",
    ]

    if icon_path and os.path.exists(icon_path):
        cmd.extend(["--icon", icon_path])

    for pkg in (extra_packages or []):
        cmd.extend(["--hidden-import", pkg])

    for f in (extra_files or []):
        cmd.extend(["--add-data", f])

    cmd.append(entry_script)

    _emit(on_output, f"[INFO] 使用 Python: {sys.executable}")
    _emit(on_output, "[INFO] 开始打包（PyInstaller）...")

    success = _run_cmd(cmd, cwd=project_dir, on_output=on_output)

    if success:
        if sys.platform == "darwin":
            result_path = os.path.join(output_dir, f"{app_name}.app")
        elif sys.platform == "win32":
            result_path = os.path.join(output_dir, f"{app_name}.exe")
        else:
            result_path = os.path.join(output_dir, app_name)
        _emit(on_output, f"[OK] 打包完成！")
        _emit(on_output, f"  -> {result_path}")
    else:
        _emit(on_output, "[FAIL] 打包失败，上方日志中有错误详情。")

    return success


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _check_module(name: str) -> bool:
    """检查 Python 模块是否可导入。"""
    try:
        __import__(name)
        return True
    except ImportError:
        return False


def _run_cmd(
    cmd: List[str],
    cwd: str,
    on_output: Optional[Callable[[str], None]],
) -> bool:
    """运行外部命令并实时输出 stdout/stderr。"""
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        if proc.stdout:
            for line in proc.stdout:
                stripped = line.rstrip("\n")
                _emit(on_output, stripped)
        proc.wait()
        return proc.returncode == 0
    except FileNotFoundError:
        _emit(on_output, f"[ERROR] 命令未找到: {cmd[0]}")
        return False
    except Exception as exc:
        _emit(on_output, f"[ERROR] {exc}")
        return False


def _emit(callback: Optional[Callable[[str], None]], msg: str) -> None:
    """安全地调用日志回调。"""
    if callback:
        callback(msg)
