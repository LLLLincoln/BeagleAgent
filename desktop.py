"""Windows launcher. One in-process, loopback-only workspace per launch."""
import argparse
import ctypes
from pathlib import Path
from queue import Empty, Queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser

import beagleagent
import host_config

VERSION = "0.9.3"
GUIDE = "https://github.com/LLLLincoln/BeagleAgent"
MODES = {
    "demo": ("离线演示", "三位模拟成员讨论同一个问题，无需账号", 8812),
    "local": ("本机工作台", "接入自己的模型，未备份的会话仅留在内存", 8795),
    "server": ("连接服务器", "通过已配置的 SSH 连接自己的 Linux 主机", 8794),
}
BG, PANEL, WHITE, MUTED, BLUE = "#11151d", "#1d2432", "#f3f6fc", "#b3bfd3", "#315fc9"


def run(mode, port, ready):
    if mode == "server" and not host_config.remote_enabled():
        raise ValueError("请先按使用说明配置 SSH，并在启动前设置 BEAGLE_SERVER2=1。")
    beagleagent.serve(port or MODES[mode][2], standalone=mode != "server",
                      demo=mode == "demo", on_ready=ready)


class Launcher:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.events = Queue()
        self.server = self.mode = None
        self.failed = False
        root.title("BeagleAgent  ·  " + VERSION)
        root.configure(bg=BG)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.px = lambda n: round(n * root.winfo_fpixels("1i") / 96)
        box = tk.Frame(root, bg=BG, padx=self.px(26), pady=self.px(22))
        box.pack()
        top = tk.Frame(box, bg=BG)
        top.pack(fill="x")
        icon = Path(__file__).with_name("beagle.png")
        if icon.exists():
            self.logo = tk.PhotoImage(file=str(icon))
            root.iconphoto(True, self.logo)
            tk.Label(top, image=self.logo, bg=BG).pack(side="left", padx=(0, self.px(10)))
        self.label(top, "BeagleAgent", 19, WHITE, True).pack(side="left")
        self.label(top, "v" + VERSION, 10, MUTED).pack(side="right")
        self.subtitle = self.label(box, "", 10, MUTED)
        self.subtitle.pack(anchor="w", pady=(self.px(10), self.px(14)))
        self.body = tk.Frame(box, bg=BG)
        self.body.pack(fill="both")
        bottom = tk.Frame(box, bg=BG)
        bottom.pack(fill="x", pady=(self.px(14), 0))
        self.label(bottom, "仅监听本机  ·  不写本地聊天日志", 9, MUTED).pack(side="left")
        tk.Button(bottom, text="使用说明 ↗", command=lambda: webbrowser.open(GUIDE+"#readme"),
                  bg=BG, fg="#99bbff", relief="flat", cursor="hand2",
                  font=("Microsoft YaHei UI", 10), bd=0).pack(side="right")
        self.menu()
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
        if not args.no_open:
            root.deiconify()
        if args.mode:
            self.start(args.mode)
        root.after(80, self.poll)

    @staticmethod
    def label(parent, text, size, color, bold=False):
        return tk.Label(parent, text=text, font=("Microsoft YaHei UI", size, "bold" if bold else "normal"),
                        fg=color, bg=BG, anchor="w", justify="left", padx=0, pady=0)

    def button(self, title, action, main=False):
        tk.Button(self.body, text=title, command=action, font=("Microsoft YaHei UI", 11, "bold"),
                  anchor="w", justify="left", width=38, bd=0, relief="flat", cursor="hand2",
                  bg=BLUE if main else PANEL, fg=WHITE, activebackground="#416ed0",
                  activeforeground=WHITE, padx=self.px(16), pady=self.px(11)).pack(fill="x", pady=self.px(4))

    def clear(self, text):
        self.subtitle.configure(text=text)
        for child in self.body.winfo_children():
            child.destroy()

    def menu(self):
        self.mode = None
        self.clear("选择一个工作台。首次使用可先体验离线讨论。")
        for name, (title, intro, _) in MODES.items():
            self.button(title + "    ›\n" + intro, lambda m=name: self.start(m), name == "demo")

    def start(self, mode):
        self.mode = mode
        self.clear("正在启动" + MODES[mode][0] + "，请稍候…")

        def work():
            try:
                run(mode, self.args.port, lambda srv, url: self.events.put(("ready", srv, url)))
            except ValueError as exc:
                self.events.put(("error", str(exc)))
            except OSError:
                self.events.put(("error", "无法启动。请检查端口是否已占用，或使用 --port 指定空闲端口。"))
            except Exception:
                self.events.put(("error", "启动失败。请核对安装包和运行环境。"))
            else:
                self.events.put(("done",))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            event, *data = self.events.get_nowait()
        except Empty:
            pass
        else:
            if event == "done":
                self.root.destroy()
                return
            if event == "error":
                if self.args.no_open:
                    self.failed = True
                    self.root.destroy()
                    return
                messagebox.showerror("BeagleAgent", data[0], parent=self.root)
                self.menu()
            elif event == "ready":
                self.server, url = data
                self.clear(MODES[self.mode][0] + "已启动。关闭浏览器后仍可从这里重新打开。")
                self.label(self.body, url.split("#")[0], 11, WHITE).pack(anchor="w", pady=self.px(16))
                self.button("重新打开工作台    ↗", lambda: webbrowser.open(url), True)
                self.button("退出工作台", self.close)
                if not self.args.no_open:
                    webbrowser.open(url)
        self.root.after(80, self.poll)

    def close(self):
        if not self.mode:
            self.root.destroy()
            return
        if not self.server:
            return
        text = {"local": "本机任务将停止，未备份的会话会清空。",
                "server": "服务器继续运行，需要本机参与的步骤可能暂停。",
                "demo": "本次演示会话将清空。"}[self.mode]
        if not messagebox.askokcancel("退出工作台", text + "\n确定退出吗？", parent=self.root):
            return
        try:
            beagleagent.check_backups(self.server.room)
        except ValueError as exc:
            messagebox.showwarning("备份尚未完成", str(exc), parent=self.root)
            return
        self.clear("正在退出，请稍候…")
        threading.Thread(target=self.server.shutdown, daemon=True).start()
        self.server = None


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    for name in MODES:
        modes.add_argument("--" + name, dest="mode", action="store_const", const=name)
    parser.add_argument("--port", type=int)
    parser.add_argument("--no-open", action="store_true", help="Run a selected mode without opening windows")
    args = parser.parse_args()
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    if args.no_open and not args.mode:
        parser.error("--no-open requires a mode")
    if sys.platform == "win32":
        ctypes.windll.user32.SetProcessDPIAware()
        if getattr(sys, "frozen", False):
            # Do not pass the one-file extraction directory to external CLIs.
            ctypes.windll.kernel32.SetDllDirectoryW(None)
    root = tk.Tk()
    root.withdraw()
    launcher = Launcher(root, args)
    root.mainloop()
    return int(launcher.failed)


if __name__ == "__main__":
    raise SystemExit(main())
