#!/usr/bin/env python3
"""
app_packager.py — 图形化 Python 应用打包工具

支持：
  - macOS  → py2app
  - Windows → PyInstaller
"""

from __future__ import annotations

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional

# --- 导入核心逻辑 -----------------------------------------------------------
try:
    from packager_core import package_app, cleanup_build_files
except ImportError:
    package_app = None  # type: ignore
    cleanup_build_files = None  # type: ignore


# ============================================================================
# 主窗口
# ============================================================================

class AppPackagerGUI:
    """图形化打包工具主窗口。"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Python App Packager")
        self.root.geometry("760x720")
        self.root.minsize(640, 580)

        style = ttk.Style()
        if sys.platform == "darwin":
            style.theme_use("aqua")
        else:
            style.theme_use("clam")

        self._packing = False
        self._build_ui()

    # ========================================================================
    # UI 构建
    # ========================================================================

    def _build_ui(self) -> None:
        """构建全部 UI 组件。"""

        # ---- 外层容器 ----
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        # ---- 标题 ----
        title = ttk.Label(
            outer,
            text="Python App Packager",
            font=("Helvetica", 20, "bold"),
        )
        title.pack(anchor="w", pady=(0, 4))

        subtitle = ttk.Label(
            outer,
            text="macOS py2app  ·  Windows PyInstaller  ·  跨平台一键打包",
            foreground="gray",
        )
        subtitle.pack(anchor="w", pady=(0, 14))

        # ================================================================
        # 第一组：项目设置
        # ================================================================
        grp1 = ttk.LabelFrame(outer, text=" 项目设置 ", padding=10)
        grp1.pack(fill="x", pady=(0, 8))

        # 行 1 — 入口脚本
        row1 = ttk.Frame(grp1)
        row1.pack(fill="x", pady=2)
        ttk.Label(row1, text="入口脚本", width=10, anchor="e").pack(side="left")
        self._entry_var = tk.StringVar()
        ttk.Entry(row1, textvariable=self._entry_var).pack(
            side="left", padx=6, fill="x", expand=True
        )
        ttk.Button(row1, text="浏览...", command=self._browse_entry).pack(side="left")

        # 行 2 — 应用名称 + 版本号
        row2 = ttk.Frame(grp1)
        row2.pack(fill="x", pady=2)
        ttk.Label(row2, text="应用名称", width=10, anchor="e").pack(side="left")
        self._name_var = tk.StringVar()
        ttk.Entry(row2, textvariable=self._name_var, width=24).pack(
            side="left", padx=6
        )
        ttk.Label(row2, text="版本号").pack(side="left", padx=(16, 0))
        self._version_var = tk.StringVar(value="1.0.0")
        ttk.Entry(row2, textvariable=self._version_var, width=8).pack(
            side="left", padx=6
        )

        # ================================================================
        # 第二组：打包配置
        # ================================================================
        grp2 = ttk.LabelFrame(outer, text=" 打包配置 ", padding=10)
        grp2.pack(fill="x", pady=(0, 8))

        # 行 3 — 打包工具
        row3 = ttk.Frame(grp2)
        row3.pack(fill="x", pady=2)
        ttk.Label(row3, text="打包工具", width=10, anchor="e").pack(side="left")
        self._tool_var = tk.StringVar(value="py2app")
        ttk.Radiobutton(
            row3, text="py2app (macOS)", variable=self._tool_var, value="py2app"
        ).pack(side="left", padx=6)
        ttk.Radiobutton(
            row3, text="PyInstaller (跨平台)", variable=self._tool_var, value="pyinstaller"
        ).pack(side="left", padx=6)
        ttk.Label(
            grp2,
            text="          当前系统是 macOS，产出 .app；在 Windows 上运行则产出 .exe",
            foreground="gray",
            font=("Helvetica", 9),
        ).pack(anchor="w")

        # 行 4 — 图标
        row4 = ttk.Frame(grp2)
        row4.pack(fill="x", pady=2)
        ttk.Label(row4, text="应用图标", width=10, anchor="e").pack(side="left")
        self._icon_var = tk.StringVar()
        ttk.Entry(row4, textvariable=self._icon_var).pack(
            side="left", padx=6, fill="x", expand=True
        )
        ttk.Button(row4, text="浏览...", command=self._browse_icon).pack(side="left")

        hint4 = ttk.Frame(grp2)
        hint4.pack(fill="x")
        ttk.Label(
            hint4,
            text="          macOS: .icns    Windows: .ico",
            foreground="gray",
            font=("Helvetica", 9),
        ).pack(anchor="w")

        # ================================================================
        # 第三组：高级选项
        # ================================================================
        grp3 = ttk.LabelFrame(outer, text=" 高级选项 ", padding=10)
        grp3.pack(fill="x", pady=(0, 8))

        # 行 5 — 附加模块
        row5 = ttk.Frame(grp3)
        row5.pack(fill="x", pady=2)
        ttk.Label(row5, text="附加模块", width=10, anchor="e").pack(side="left")
        self._extra_pkgs_var = tk.StringVar()
        ttk.Entry(row5, textvariable=self._extra_pkgs_var).pack(
            side="left", padx=6, fill="x", expand=True
        )
        hint5 = ttk.Frame(grp3)
        hint5.pack(fill="x")
        ttk.Label(
            hint5,
            text="          逗号分隔，如: requests, PIL, numpy",
            foreground="gray",
            font=("Helvetica", 9),
        ).pack(anchor="w")

        # 行 6 — 输出目录
        row6 = ttk.Frame(grp3)
        row6.pack(fill="x", pady=2)
        ttk.Label(row6, text="输出目录", width=10, anchor="e").pack(side="left")
        self._output_var = tk.StringVar()
        ttk.Entry(row6, textvariable=self._output_var).pack(
            side="left", padx=6, fill="x", expand=True
        )
        ttk.Button(row6, text="浏览...", command=self._browse_output).pack(side="left")

        hint6 = ttk.Frame(grp3)
        hint6.pack(fill="x")
        ttk.Label(
            hint6,
            text="          留空则在入口脚本所在目录的 dist/ 下生成",
            foreground="gray",
            font=("Helvetica", 9),
        ).pack(anchor="w")

        # ================================================================
        # 操作按钮
        # ================================================================
        btn_bar = ttk.Frame(outer)
        btn_bar.pack(fill="x", pady=(4, 8))

        self._pack_btn = ttk.Button(
            btn_bar,
            text="开始打包",
            command=self._on_pack,
        )
        self._pack_btn.pack(side="left", padx=(0, 10))

        self._open_btn = ttk.Button(
            btn_bar,
            text="打开输出目录",
            command=self._on_open_output,
        )
        self._open_btn.pack(side="left", padx=(0, 10))

        self._clean_btn = ttk.Button(
            btn_bar,
            text="清理构建文件",
            command=self._on_cleanup,
        )
        self._clean_btn.pack(side="left")

        self._status_label = ttk.Label(btn_bar, text="", foreground="gray")
        self._status_label.pack(side="right")

        # ================================================================
        # 日志区
        # ================================================================
        log_label = ttk.Label(outer, text="打包日志", font=("Helvetica", 11, "bold"))
        log_label.pack(anchor="w", pady=(4, 2))

        log_frame = ttk.Frame(outer)
        log_frame.pack(fill="both", expand=True)

        self._log_text = tk.Text(
            log_frame,
            wrap="word",
            font=("Menlo", 10),
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="white",
            relief="flat",
            borderwidth=1,
            highlightthickness=1,
            highlightbackground="#444",
        )

        log_scroll_y = ttk.Scrollbar(log_frame, orient="vertical", command=self._log_text.yview)
        self._log_text.configure(yscrollcommand=log_scroll_y.set)

        self._log_text.pack(side="left", fill="both", expand=True)
        log_scroll_y.pack(side="right", fill="y")

        # ================================================================
        # 底栏
        # ================================================================
        footer = ttk.Label(
            outer,
            text="PyInstaller  macOS/py2app 可选",
            foreground="gray",
            font=("Helvetica", 9),
        )
        footer.pack(anchor="e", pady=(4, 0))

    # ========================================================================
    # 文件浏览
    # ========================================================================

    def _browse_entry(self) -> None:
        path = filedialog.askopenfilename(
            title="选择 Python 入口脚本",
            filetypes=[("Python 文件", "*.py"), ("所有文件", "*.*")],
        )
        if path:
            self._entry_var.set(path)

    def _browse_icon(self) -> None:
        tool = self._tool_var.get()
        if tool == "pyinstaller-win":
            exts = [("Windows 图标", "*.ico"), ("macOS 图标", "*.icns")]
        else:
            exts = [("macOS 图标", "*.icns"), ("Windows 图标", "*.ico")]
        path = filedialog.askopenfilename(
            title="选择图标文件",
            filetypes=exts + [("所有文件", "*.*")],
        )
        if path:
            self._icon_var.set(path)

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title="选择输出目录")
        if path:
            self._output_var.set(path)

    # ========================================================================
    # 打包动作
    # ========================================================================

    def _on_pack(self) -> None:
        """点击打包按钮。"""
        if self._packing:
            messagebox.showinfo("提示", "正在打包中，请稍候。")
            return

        entry = self._entry_var.get().strip()
        if not entry:
            messagebox.showwarning("缺少参数", "请先选择入口 Python 脚本。")
            return
        if not os.path.isfile(entry):
            messagebox.showerror("文件不存在", f"找不到脚本：\n{entry}")
            return

        name = self._name_var.get().strip() or os.path.splitext(os.path.basename(entry))[0]
        version = self._version_var.get().strip() or "1.0.0"
        tool = self._tool_var.get()
        icon = self._icon_var.get().strip() or ""
        output_dir = self._output_var.get().strip() or ""

        # 安全检查：输出目录不能是用户数据目录
        dangerous = _check_dangerous_dir(output_dir)
        if dangerous:
            ok = messagebox.askyesno(
                "警告 — 输出目录包含重要数据",
                f"输出目录设置为：\n{output_dir}\n\n"
                f"该目录可能包含您的个人文件。\n"
                f"打包产物 (.app) 将直接放在此目录中，\n"
                f"但打包前会先清理目录下同名的旧 .app。\n\n"
                f"建议使用项目内的 dist/ 子目录（留空即可）。\n\n"
                f"确定要继续吗？",
            )
            if not ok:
                return

        extra_pkgs = [
            p.strip()
            for p in self._extra_pkgs_var.get().split(",")
            if p.strip()
        ]

        self._log_text.delete("1.0", "end")
        self._status_label.config(text="打包中...", foreground="#e67e22")

        self._packing = True
        self._pack_btn.config(state="disabled")

        thread = threading.Thread(
            target=self._run_pack,
            args=(entry, name, version, tool, icon, output_dir, extra_pkgs),
            daemon=True,
        )
        thread.start()

    def _run_pack(
        self,
        entry: str,
        name: str,
        version: str,
        tool: str,
        icon: str,
        output_dir: str,
        extra_pkgs: List[str],
    ) -> None:
        """后台线程：执行打包。"""
        global package_app

        def log(msg: str) -> None:
            self.root.after(0, self._append_log, msg)

        log("=" * 60)
        log(f"  Python App Packager")
        log(f"  入口脚本:   {entry}")
        log(f"  应用名称:   {name}")
        log(f"  版本号:     {version}")
        log(f"  打包工具:   {tool}")
        log(f"  图标:       {icon or '(未设置)'}")
        log(f"  输出目录:   {output_dir or '(自动)'}")
        log(f"  附加模块:   {', '.join(extra_pkgs) if extra_pkgs else '(无)'}")
        log("=" * 60)
        log("")

        if package_app is None:
            try:
                from packager_core import package_app as pa
                globals()["package_app"] = pa
            except ImportError:
                log("[ERROR] 无法加载 packager_core 模块。")
                self.root.after(0, self._pack_done, False)
                return

        fn = package_app or _fallback_package
        success = fn(
            entry_script=entry,
            app_name=name,
            app_version=version,
            tool=tool,
            icon_path=icon,
            output_dir=output_dir,
            extra_packages=extra_pkgs,
            on_output=log,
        )

        self.root.after(0, self._pack_done, success)

    def _pack_done(self, success: bool) -> None:
        self._packing = False
        self._pack_btn.config(state="normal")
        if success:
            self._status_label.config(text="打包成功", foreground="#27ae60")
        else:
            self._status_label.config(text="打包失败", foreground="#e74c3c")
            # 失败时弹窗询问是否清理
            ask = messagebox.askyesno(
                "打包失败",
                "是否清理本次打包产生的临时文件？\n\n（build/ 目录、自动生成的 setup.py 等）",
            )
            if ask:
                self._on_cleanup()

    def _append_log(self, msg: str) -> None:
        self._log_text.insert("end", msg + "\n")
        self._log_text.see("end")

    def _on_open_output(self) -> None:
        output_dir = self._output_var.get().strip()
        if not output_dir:
            entry = self._entry_var.get().strip()
            if entry:
                output_dir = os.path.join(
                    os.path.dirname(os.path.abspath(entry)), "dist"
                )
        if output_dir and os.path.isdir(output_dir):
            _open_in_finder(output_dir)
        else:
            messagebox.showinfo("提示", "输出目录尚不存在，请先打包。")

    def _on_cleanup(self) -> None:
        """清理构建文件。"""
        entry = self._entry_var.get().strip()
        if not entry:
            messagebox.showwarning("缺少参数", "请先选择入口 Python 脚本（用于定位构建目录）。")
            return
        if not os.path.isfile(entry):
            messagebox.showerror("文件不存在", f"找不到脚本：\n{entry}")
            return

        ok = messagebox.askyesno(
            "确认清理",
            f"将删除入口脚本所在目录下的:\n\n"
            f"  • build/ 目录\n"
            f"  • dist/ 目录\n"
            f"  • setup.py（仅限自动生成的）\n"
            f"  • *.spec 文件\n\n"
            f"确定继续？",
        )
        if not ok:
            return

        # 不清空日志，保留之前的输出供用户查看
        self._append_log("--- 开始清理 ---")
        self._status_label.config(text="清理中...", foreground="#e67e22")

        if cleanup_build_files is not None:
            try:
                cleanup_build_files(entry, on_output=self._append_log)
                self._status_label.config(text="清理完成", foreground="#27ae60")
            except Exception as exc:
                self._append_log(f"[ERROR] {exc}")
                self._status_label.config(text="清理失败", foreground="#e74c3c")
        else:
            self._append_log("[ERROR] cleanup_build_files 未加载。")
            self._status_label.config(text="清理失败", foreground="#e74c3c")


# ============================================================================
# 工具函数
# ============================================================================

_DANGEROUS_DIRS = [
    os.path.expanduser("~"),
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Downloads"),
    os.path.expanduser("~/Documents"),
    os.path.expanduser("~/Movies"),
    os.path.expanduser("~/Music"),
    os.path.expanduser("~/Pictures"),
    os.path.expanduser("~/Public"),
]


def _check_dangerous_dir(path: str) -> bool:
    """检查路径是否为用户数据目录（不应作为打包输出目录）。"""
    if not path:
        return False
    real = os.path.realpath(os.path.expanduser(path))
    for d in _DANGEROUS_DIRS:
        if real == os.path.realpath(d):
            return True
    return False


def _open_in_finder(path: str) -> None:
    import subprocess as sp
    if sys.platform == "darwin":
        sp.run(["open", path])
    elif sys.platform == "win32":
        sp.run(["explorer", os.path.abspath(path)])
    else:
        sp.run(["xdg-open", path])


def _fallback_package(**kwargs: object) -> bool:
    print("[ERROR] packager_core 模块未加载，无法打包。")
    return False


# ============================================================================
# 入口
# ============================================================================

def main() -> None:
    root = tk.Tk()
    AppPackagerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
