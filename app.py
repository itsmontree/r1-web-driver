import ctypes
from ctypes import wintypes
import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser
import winreg

import server

APP_NAME = "AttackSharkR1Driver"
DISPLAY_NAME = "Attack Shark R1 Driver"
WEB_URL = "https://itsmontree.github.io/r1-web-driver/"
RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
INSTALL_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME
)
INSTALLED_EXE = os.path.join(INSTALL_DIR, f"{APP_NAME}.exe")

# Win32 constants for system tray
WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
NIM_ADD = 0x00000000
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
LR_DEFAULTSIZE = 0x00000040
IDI_APPLICATION = 32512
MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
CMD_OPEN = 1001
CMD_QUIT = 1002

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", ctypes.c_wchar * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", ctypes.c_wchar * 256),
        ("uTimeoutOrVersion", wintypes.UINT),
        ("szInfoTitle", ctypes.c_wchar * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT

user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = wintypes.ATOM

user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND

user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL

user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
    ctypes.c_int, ctypes.c_int, wintypes.UINT,
]
user32.LoadImageW.restype = wintypes.HANDLE

user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.LoadIconW.restype = wintypes.HICON

user32.DestroyIcon.argtypes = [wintypes.HICON]
user32.DestroyIcon.restype = wintypes.BOOL

user32.CreatePopupMenu.argtypes = []
user32.CreatePopupMenu.restype = wintypes.HMENU

user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.AppendMenuW.restype = wintypes.BOOL

user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.DestroyMenu.restype = wintypes.BOOL

user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL

user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL

user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
]
user32.TrackPopupMenu.restype = wintypes.BOOL

user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL

user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None

user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL

user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.TranslateMessage.restype = wintypes.BOOL

user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = LRESULT

shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


class TrayIcon:
    def __init__(self, tooltip: str, icon_path: str | None, on_open, on_quit):
        self.tooltip = tooltip
        self.icon_path = icon_path
        self.on_open = on_open
        self.on_quit = on_quit
        self.hwnd = None
        self.hicon = None
        self.custom_icon = False
        self._wndproc = None
        self._nid = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)

    def _load_icon(self):
        if self.icon_path and os.path.exists(self.icon_path):
            h = user32.LoadImageW(
                None,
                self.icon_path,
                IMAGE_ICON,
                0,
                0,
                LR_LOADFROMFILE | LR_DEFAULTSIZE,
            )
            if h:
                self.custom_icon = True
                return h
        return user32.LoadIconW(None, ctypes.cast(IDI_APPLICATION, wintypes.LPCWSTR))

    def _show_menu(self, hwnd):
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        try:
            user32.AppendMenuW(menu, MF_STRING, CMD_OPEN, "Open App")
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, CMD_QUIT, "Quit")
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(hwnd)
            cmd = user32.TrackPopupMenu(
                menu,
                TPM_RETURNCMD | TPM_RIGHTBUTTON,
                pt.x,
                pt.y,
                0,
                hwnd,
                None,
            )
            user32.PostMessageW(hwnd, WM_NULL, 0, 0)
            if cmd == CMD_OPEN:
                self.on_open()
            elif cmd == CMD_QUIT:
                self.on_quit()
        finally:
            user32.DestroyMenu(menu)

    def _run(self):
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"{APP_NAME}TrayClass"

        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_TRAYICON:
                ev = lparam & 0xFFFF
                if ev in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                    self.on_open()
                elif ev == WM_RBUTTONUP:
                    self._show_menu(hwnd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc = WNDPROC(wnd_proc)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassW(ctypes.byref(wc))

        self.hwnd = user32.CreateWindowExW(
            0, cls_name, cls_name, 0, 0, 0, 0, 0, None, None, hinst, None
        )
        self.hicon = self._load_icon()

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self.hicon
        nid.szTip = self.tooltip[:127]
        self._nid = nid
        shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
        self._ready.set()

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._nid:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
            self._nid = None
        if self.custom_icon and self.hicon:
            user32.DestroyIcon(self.hicon)
            self.hicon = None

    def stop(self):
        if self._nid:
            try:
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
            except Exception:
                pass
        if self.hwnd:
            try:
                user32.PostMessageW(self.hwnd, 0x0010, 0, 0)  # WM_CLOSE -> DestroyWindow
            except Exception:
                pass


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_startup_command(exe_path: str | None = None) -> str:
    target = exe_path or (sys.executable if is_frozen() else os.path.abspath(__file__))
    if is_frozen() or target.lower().endswith(".exe"):
        return f'"{target}" --minimized'
    py_exe = sys.executable
    pyw = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
    if os.path.exists(pyw):
        py_exe = pyw
    return f'"{py_exe}" "{target}" --minimized'


def get_start_with_windows() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(val)
    except OSError:
        return False


def set_start_with_windows(enabled: bool, exe_path: str | None = None) -> None:
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
    ) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, get_startup_command(exe_path))
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


def shortcut_paths() -> list[str]:
    start_menu = os.path.join(
        os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"
    )
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    return [
        os.path.join(start_menu, f"{DISPLAY_NAME}.lnk"),
        os.path.join(desktop, f"{DISPLAY_NAME}.lnk"),
    ]


def create_shortcut(lnk_path: str, target_path: str, work_dir: str) -> None:
    os.makedirs(os.path.dirname(lnk_path), exist_ok=True)
    ps = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{lnk_path}'); "
        f"$s.TargetPath = '{target_path}'; "
        f"$s.WorkingDirectory = '{work_dir}'; "
        f"$s.IconLocation = '{target_path},0'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def is_installed() -> bool:
    return os.path.exists(INSTALLED_EXE)


class DriverApp:
    def __init__(self, minimized: bool = False):
        self.httpd = None
        self.server_err = None
        self.closing = False
        self.start_server()

        enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.title(DISPLAY_NAME)
        self.root.resizable(False, False)
        self.root.configure(bg="#0c0d0f")

        icon_path = os.path.join(server.BASE_DIR, "official", "Icon.ico")
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except Exception:
                pass

        self.var_startup = tk.BooleanVar(value=get_start_with_windows())
        self.build_ui()

        # Fit window cleanly for both 100% and 125% (or higher) DPI scaling
        self.root.update_idletasks()
        scale = self.root.winfo_fpixels("1i") / 96.0
        w = max(self.root.winfo_reqwidth(), int(430 * scale))
        h = self.root.winfo_reqheight()
        self.root.geometry(f"{w}x{h}")

        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

        self.tray = TrayIcon(
            DISPLAY_NAME,
            icon_path if os.path.exists(icon_path) else None,
            on_open=lambda: self.root.after(0, self.show_window),
            on_quit=lambda: self.root.after(0, self.on_quit),
        )

        if minimized:
            self.root.withdraw()

        self.refresh_status()

    def start_server(self):
        try:
            self.httpd = server.ThreadingHTTPServer(
                (server.HOST, server.PORT), server.Handler
            )
            t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
            t.start()
        except OSError as exc:
            self.server_err = str(exc)

    def build_ui(self):
        bg = "#0c0d0f"
        card = "#141618"
        line = "#23272c"
        txt = "#eef0f2"
        mut = "#9aa1aa"
        acc = "#00d0ff"
        on_acc = "#04151c"

        wrap = tk.Frame(self.root, bg=bg, padx=20, pady=18)
        wrap.pack(fill="both", expand=True)

        hdr = tk.Frame(wrap, bg=bg)
        hdr.pack(fill="x", pady=(0, 14))
        tk.Label(
            hdr,
            text="Attack Shark R1",
            font=("Segoe UI", 15, "bold"),
            fg=txt,
            bg=bg,
        ).pack(anchor="w")
        tk.Label(
            hdr,
            text="Local HID Bridge & OpenMouse Web Driver",
            font=("Segoe UI", 9),
            fg=mut,
            bg=bg,
        ).pack(anchor="w")

        # Status Card
        box = tk.Frame(
            wrap,
            bg=card,
            highlightbackground=line,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        box.pack(fill="x", pady=(0, 14))

        self.lbl_server = tk.Label(
            box,
            text="",
            font=("Consolas", 9),
            fg=acc if not self.server_err else "#ff6b6b",
            bg=card,
            anchor="w",
        )
        self.lbl_server.pack(fill="x", pady=(0, 6))

        self.lbl_mouse = tk.Label(
            box, text="Mouse: Checking...", font=("Segoe UI", 10), fg=txt, bg=card, anchor="w"
        )
        self.lbl_mouse.pack(fill="x", pady=(0, 4))

        self.lbl_battery = tk.Label(
            box, text="Battery: — %", font=("Consolas", 10), fg=mut, bg=card, anchor="w"
        )
        self.lbl_battery.pack(fill="x")

        # Primary CTA
        tk.Button(
            wrap,
            text="Open Web Driver",
            command=lambda: webbrowser.open(WEB_URL),
            font=("Segoe UI", 10, "bold"),
            bg=acc,
            fg=on_acc,
            activebackground="#38dcff",
            activeforeground=on_acc,
            relief="flat",
            bd=0,
            pady=9,
            cursor="hand2",
        ).pack(fill="x", pady=(0, 12))

        # Startup checkbox
        chk = tk.Checkbutton(
            wrap,
            text="Start with Windows (minimized to tray)",
            variable=self.var_startup,
            command=self.on_toggle_startup,
            font=("Segoe UI", 10),
            fg=txt,
            bg=bg,
            selectcolor=card,
            activebackground=bg,
            activeforeground=txt,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        chk.pack(anchor="w", pady=(0, 14))

        # Install / Uninstall + Quit row
        row = tk.Frame(wrap, bg=bg)
        row.pack(fill="x")

        self.btn_install = tk.Button(
            row,
            text="",
            command=self.on_install_toggle,
            font=("Segoe UI", 10, "bold"),
            bg="#1b1e21",
            fg=txt,
            activebackground="#252a2f",
            activeforeground=txt,
            relief="flat",
            bd=0,
            padx=12,
            pady=7,
            cursor="hand2",
        )
        self.btn_install.pack(side="left")

        tk.Button(
            row,
            text="Quit",
            command=self.on_quit,
            font=("Segoe UI", 10),
            bg="#1b1e21",
            fg=mut,
            activebackground="#252a2f",
            activeforeground=txt,
            relief="flat",
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
        ).pack(side="right")

        self.sync_install_button()

    def hide_to_tray(self):
        self.root.withdraw()

    def show_window(self):
        if self.closing:
            return
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.focus_force()

    def sync_install_button(self):
        if is_installed():
            self.btn_install.config(text="Uninstall from Windows")
        else:
            self.btn_install.config(text="Install to Windows")

    def refresh_status(self):
        if self.closing:
            return
        if self.server_err:
            self.lbl_server.config(text=f"Bridge: {self.server_err}")
        else:
            self.lbl_server.config(text=f"Bridge: http://{server.HOST}:{server.PORT}")

        st = server.bridge.status()
        if st.get("connected"):
            mode = "2.4G Wireless" if st.get("wireless") else "Wired USB"
            self.lbl_mouse.config(text=f"Mouse: Connected ({mode})")
        else:
            self.lbl_mouse.config(text="Mouse: Waiting for Web UI connect")

        batt = server.bridge.last_battery
        if batt and batt.get("ok") and batt.get("level") is not None:
            chg = " (Charging)" if batt.get("charging") else ""
            self.lbl_battery.config(text=f"Battery: {batt['level']} %{chg}")
        else:
            self.lbl_battery.config(text="Battery: — %")

        self.root.after(2000, self.refresh_status)

    def on_toggle_startup(self):
        try:
            exe_target = INSTALLED_EXE if is_installed() else None
            set_start_with_windows(self.var_startup.get(), exe_target)
        except Exception as exc:
            messagebox.showerror(DISPLAY_NAME, f"Failed to update Windows startup:\n{exc}")
            self.var_startup.set(get_start_with_windows())

    def on_install_toggle(self):
        if is_installed():
            self.uninstall_app()
        else:
            self.install_app()

    def install_app(self):
        if not is_frozen():
            messagebox.showinfo(
                DISPLAY_NAME,
                "Build the .exe with PyInstaller first, then run AttackSharkR1Driver.exe to install it.",
            )
            return
        try:
            os.makedirs(INSTALL_DIR, exist_ok=True)
            src = os.path.abspath(sys.executable)
            if os.path.normcase(src) != os.path.normcase(INSTALLED_EXE):
                shutil.copy2(src, INSTALLED_EXE)
            for lnk in shortcut_paths():
                create_shortcut(lnk, INSTALLED_EXE, INSTALL_DIR)
            set_start_with_windows(True, INSTALLED_EXE)
            self.var_startup.set(True)
            self.sync_install_button()
            messagebox.showinfo(
                DISPLAY_NAME,
                f"Installed to:\n{INSTALLED_EXE}\n\nShortcuts created on Desktop & Start Menu, and Start with Windows enabled.",
            )
        except Exception as exc:
            messagebox.showerror(DISPLAY_NAME, f"Install failed:\n{exc}")

    def uninstall_app(self):
        try:
            set_start_with_windows(False)
            self.var_startup.set(False)
            for lnk in shortcut_paths():
                if os.path.exists(lnk):
                    os.remove(lnk)
            running_from_install = is_frozen() and os.path.normcase(
                os.path.dirname(os.path.abspath(sys.executable))
            ) == os.path.normcase(INSTALL_DIR)
            if running_from_install:
                cmd = f'ping 127.0.0.1 -n 3 > nul & rmdir /s /q "{INSTALL_DIR}"'
                subprocess.Popen(
                    ["cmd", "/c", cmd],
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                messagebox.showinfo(
                    DISPLAY_NAME,
                    "Shortcuts and startup entry removed. The application will now exit to complete removal.",
                )
                self.on_quit()
                return
            if os.path.exists(INSTALL_DIR):
                shutil.rmtree(INSTALL_DIR, ignore_errors=True)
            self.sync_install_button()
            messagebox.showinfo(DISPLAY_NAME, "Uninstalled from Windows.")
        except Exception as exc:
            messagebox.showerror(DISPLAY_NAME, f"Uninstall failed:\n{exc}")

    def on_quit(self):
        if self.closing:
            return
        self.closing = True
        try:
            self.tray.stop()
        except Exception:
            pass
        try:
            server.bridge.close()
        except Exception:
            pass
        if self.httpd:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    DriverApp(minimized="--minimized" in sys.argv).run()
