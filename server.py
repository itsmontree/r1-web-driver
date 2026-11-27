import ctypes
from ctypes import wintypes
import json
import os
import struct
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_PATH = os.path.join(BASE_DIR, "index.html")
HOST = "127.0.0.1"
PORT = 8080

VID_ATTACK_SHARK = 0x1D57
PIDS_R1 = {0xFA60, 0xFA61}

DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_size_t),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", ctypes.c_uint32),
        ("VendorID", ctypes.c_uint16),
        ("ProductID", ctypes.c_uint16),
        ("VersionNumber", ctypes.c_uint16),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", ctypes.c_uint16),
        ("UsagePage", ctypes.c_uint16),
        ("InputReportByteLength", ctypes.c_uint16),
        ("OutputReportByteLength", ctypes.c_uint16),
        ("FeatureReportByteLength", ctypes.c_uint16),
        ("Reserved", ctypes.c_uint16 * 17),
        ("NumberLinkCollectionNodes", ctypes.c_uint16),
        ("NumberInputButtonCaps", ctypes.c_uint16),
        ("NumberInputValueCaps", ctypes.c_uint16),
        ("NumberInputDataIndices", ctypes.c_uint16),
        ("NumberOutputButtonCaps", ctypes.c_uint16),
        ("NumberOutputValueCaps", ctypes.c_uint16),
        ("NumberOutputDataIndices", ctypes.c_uint16),
        ("NumberFeatureButtonCaps", ctypes.c_uint16),
        ("NumberFeatureValueCaps", ctypes.c_uint16),
        ("NumberFeatureDataIndices", ctypes.c_uint16),
    ]


hid = ctypes.WinDLL("hid", use_last_error=True)
setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetHidGuid.restype = None

hid.HidD_GetAttributes.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetAttributes.restype = wintypes.BOOL

hid.HidD_GetPreparsedData.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_GetPreparsedData.restype = wintypes.BOOL

hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidD_FreePreparsedData.restype = wintypes.BOOL

hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidP_GetCaps.restype = ctypes.c_long

hid.HidD_SetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
hid.HidD_SetFeature.restype = wintypes.BOOL

setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD
]
setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p

setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID),
    wintypes.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL

setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL

setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p
]
kernel32.CreateFileW.restype = ctypes.c_void_p

kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.CloseHandle.restype = wintypes.BOOL


class R1HidBridge:
    def __init__(self):
        self.handle = None
        self.info = None

    def close(self):
        if self.handle and self.handle != INVALID_HANDLE_VALUE:
            kernel32.CloseHandle(self.handle)
        self.handle = None
        self.info = None

    def status(self):
        if not self.handle or not self.info:
            return {"connected": False}
        return {"connected": True, **self.info}

    def connect(self):
        self.close()
        hid_guid = GUID()
        hid.HidD_GetHidGuid(ctypes.byref(hid_guid))

        dev_info = setupapi.SetupDiGetClassDevsW(
            ctypes.byref(hid_guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
        )
        if not dev_info or dev_info == INVALID_HANDLE_VALUE:
            return {
                "connected": False,
                "error": f"SetupDiGetClassDevsW failed (err {ctypes.get_last_error()})",
            }

        cb_detail = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
        try:
            idx = 0
            while True:
                iface = SP_DEVICE_INTERFACE_DATA()
                iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
                if not setupapi.SetupDiEnumDeviceInterfaces(
                    dev_info, None, ctypes.byref(hid_guid), idx, ctypes.byref(iface)
                ):
                    break
                idx += 1

                req_size = wintypes.DWORD(0)
                setupapi.SetupDiGetDeviceInterfaceDetailW(
                    dev_info, ctypes.byref(iface), None, 0, ctypes.byref(req_size), None
                )
                if req_size.value < 6:
                    continue

                buf = ctypes.create_string_buffer(req_size.value)
                struct.pack_into("<I", buf, 0, cb_detail)
                if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                    dev_info, ctypes.byref(iface), buf, req_size.value, None, None
                ):
                    continue

                path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
                h = kernel32.CreateFileW(
                    path,
                    GENERIC_READ | GENERIC_WRITE,
                    FILE_SHARE_READ | FILE_SHARE_WRITE,
                    None,
                    OPEN_EXISTING,
                    0,
                    None,
                )
                if not h or h == INVALID_HANDLE_VALUE:
                    continue

                attrs = HIDD_ATTRIBUTES()
                attrs.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
                if not hid.HidD_GetAttributes(h, ctypes.byref(attrs)):
                    kernel32.CloseHandle(h)
                    continue

                if attrs.VendorID != VID_ATTACK_SHARK or attrs.ProductID not in PIDS_R1:
                    kernel32.CloseHandle(h)
                    continue

                pp_data = ctypes.c_void_p()
                if not hid.HidD_GetPreparsedData(h, ctypes.byref(pp_data)):
                    kernel32.CloseHandle(h)
                    continue

                caps = HIDP_CAPS()
                status_caps = hid.HidP_GetCaps(pp_data, ctypes.byref(caps))
                hid.HidD_FreePreparsedData(pp_data)

                if status_caps < 0 or caps.UsagePage != 0x000B or caps.Usage != 0x0000:
                    kernel32.CloseHandle(h)
                    continue

                self.handle = h
                self.info = {
                    "vid": attrs.VendorID,
                    "pid": attrs.ProductID,
                    "wireless": attrs.ProductID == 0xFA60,
                    "path": path,
                    "usagePage": caps.UsagePage,
                    "usage": caps.Usage,
                    "featureReportByteLength": caps.FeatureReportByteLength,
                }
                return self.status()
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(dev_info)

        return {
            "connected": False,
            "error": "Attack Shark R1 (VID 0x1D57, usagePage 0x000B) not found. Make sure the mouse/receiver is plugged in and official software is closed.",
        }

    def send_feature(self, report_id, data_bytes):
        if not self.handle or self.handle == INVALID_HANDLE_VALUE:
            return False, "Device not connected"
        raw = bytes([report_id & 0xFF]) + bytes(b & 0xFF for b in data_bytes)
        buf = ctypes.create_string_buffer(raw, len(raw))
        ok = bool(hid.HidD_SetFeature(self.handle, buf, len(raw)))
        if ok:
            return True, 0

        err = ctypes.get_last_error()
        feat_len = self.info.get("featureReportByteLength", 0) if self.info else 0
        if feat_len > len(raw):
            padded = raw + b"\x00" * (feat_len - len(raw))
            buf2 = ctypes.create_string_buffer(padded, len(padded))
            ok2 = bool(hid.HidD_SetFeature(self.handle, buf2, len(padded)))
            if ok2:
                return True, 0
            err = ctypes.get_last_error()
        return False, err


bridge = R1HidBridge()


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(INDEX_PATH, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/status":
            self._send_json(200, bridge.status())
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            body = {}

        if self.path == "/api/connect":
            self._send_json(200, bridge.connect())
        elif self.path == "/api/send":
            packets = body.get("packets", [])
            results = []
            all_ok = True
            for p in packets:
                rid = int(p.get("reportId", 0))
                data = p.get("data", [])
                delay_ms = int(p.get("delay", 50) or 50)
                ok, err = bridge.send_feature(rid, data)
                if not ok:
                    all_ok = False
                results.append({"reportId": rid, "ok": ok, "error": err})
                time.sleep(delay_ms / 1000.0)
            self._send_json(200, {"ok": all_ok, "results": results})
        else:
            self.send_error(404)

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"Attack Shark R1 Web Driver running at http://{HOST}:{PORT}")
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.close()
        srv.server_close()
