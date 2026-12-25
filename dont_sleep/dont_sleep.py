#!/usr/bin/env python3
"""每隔 30 秒自动移动一次鼠标，防止 macOS 进入睡眠。

仅使用系统自带的 CoreGraphics（通过 ctypes 调用），无需安装第三方库。
鼠标每次向左/右偏移 1 像素再移回原位，因此光标基本不会漂移。
按 Ctrl+C 退出。
"""

import ctypes
import ctypes.util
import time
from datetime import datetime

INTERVAL_SECONDS = 30

kCGHIDEventTap = 0
kCGEventMouseMoved = 5
kCGMouseButtonLeft = 0


class CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


_app_services = ctypes.CDLL(ctypes.util.find_library("ApplicationServices"))

_app_services.CGEventCreate.restype = ctypes.c_void_p
_app_services.CGEventCreate.argtypes = [ctypes.c_void_p]

_app_services.CGEventGetLocation.restype = CGPoint
_app_services.CGEventGetLocation.argtypes = [ctypes.c_void_p]

_app_services.CGEventCreateMouseEvent.restype = ctypes.c_void_p
_app_services.CGEventCreateMouseEvent.argtypes = [
    ctypes.c_void_p, ctypes.c_uint32, CGPoint, ctypes.c_uint32,
]

_app_services.CGEventPost.restype = None
_app_services.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]

_core_foundation = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
_core_foundation.CFRelease.restype = None
_core_foundation.CFRelease.argtypes = [ctypes.c_void_p]


def get_mouse_position():
    event = _app_services.CGEventCreate(None)
    point = _app_services.CGEventGetLocation(event)
    _core_foundation.CFRelease(event)
    return point.x, point.y


def move_mouse_to(x, y):
    point = CGPoint(x, y)
    event = _app_services.CGEventCreateMouseEvent(
        None, kCGEventMouseMoved, point, kCGMouseButtonLeft
    )
    _app_services.CGEventPost(kCGHIDEventTap, event)
    _core_foundation.CFRelease(event)


def jiggle_mouse():
    """向右移动 1 像素再移回，产生一次真实的鼠标活动。"""
    x, y = get_mouse_position()
    move_mouse_to(x + 1, y)
    time.sleep(0.05)
    move_mouse_to(x, y)


def main():
    print(f"防休眠已启动：每 {INTERVAL_SECONDS} 秒移动一次鼠标。按 Ctrl+C 退出。", flush=True)
    try:
        while True:
            time.sleep(INTERVAL_SECONDS)
            jiggle_mouse()
            print(f"[{datetime.now():%H:%M:%S}] 已移动鼠标", flush=True)
    except KeyboardInterrupt:
        print("\n已退出。", flush=True)


if __name__ == "__main__":
    main()
