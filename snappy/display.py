"""What the window shows: file name, progress bar, times, buttons and a status line.

Drawn straight onto the window with Windows' own drawing calls; there are no
child controls, so the keyboard never lands on anything and speech is unaffected.
layout() and the other plain functions here know nothing about Windows and are
covered by the unit tests.
"""
import ctypes
import winreg
from collections import namedtuple
from ctypes import wintypes as wt

from .words import clock_time

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

THEMES = ("dark", "light", "contrast", "windows")
THEME_NAMES = {"dark": "Dark", "light": "Light", "contrast": "High contrast", "windows": "Follow Windows"}
TEXT_SIZES = (1.0, 1.4, 1.9)
TEXT_SIZE_NAMES = ("Normal text", "Large text", "Extra large text")

Colours = namedtuple("Colours", "background text dim accent trough mark bookmark loop")


def _rgb(text):
    """ "#rrggbb" as the 0x00bbggrr number Windows wants."""
    value = int(text.lstrip("#"), 16)
    return ((value & 0xFF) << 16) | (value & 0xFF00) | (value >> 16)


_PALETTES = {
    "dark": Colours(*map(_rgb, ("#14171c", "#f4f4f4", "#b9c1cc", "#ffc21a", "#3a414c", "#ffffff", "#5fd0ff", "#8a6a00"))),
    "light": Colours(*map(_rgb, ("#ffffff", "#111111", "#3d4450", "#0b57b0", "#c7ccd4", "#111111", "#b3261e", "#9cc2f0"))),
    "contrast": Colours(*map(_rgb, ("#000000", "#ffff00", "#ffff00", "#ffffff", "#000000", "#00ffff", "#ff66ff", "#808000"))),
}

# One state of everything on screen. The window repaints only when this changes.
View = namedtuple("View", "name place chapter position duration playing ended volume speed jump "
                          "loop chapters bookmarks message pressed", defaults=(None,))

# Sizes in pixels at normal text size on a standard-density screen.
WIDTH = 560
_MARGIN, _TITLE, _SUB, _BAR, _TIMES, _BUTTON_H, _BUTTON_W, _STATUS, _GAP = 16, 32, 24, 20, 26, 44, 64, 24, 8


def layout(width, scale):
    """Return the rectangles (left, top, right, bottom) of each part, and the height needed."""
    s = lambda n: int(round(n * scale))
    left, right = s(_MARGIN), max(s(_MARGIN) + 1, width - s(_MARGIN))
    y = s(_MARGIN - 4)
    parts = {}

    def row(name, height, gap=0):
        nonlocal y
        parts[name] = (left, y, right, y + s(height))
        y += s(height) + s(gap)

    row("title", _TITLE)
    row("sub", _SUB, _GAP + 4)      # room above the bar for chapter marks
    row("bar", _BAR, 6)             # room below it for bookmark marks
    row("times", _TIMES, _GAP)
    row("buttons", _BUTTON_H, _GAP)
    row("status", _STATUS)
    centre, bw, gap = (left + right) // 2, s(_BUTTON_W), s(12)
    top, bottom = parts["buttons"][1], parts["buttons"][3]
    parts["previous"] = (centre - bw // 2 - gap - bw, top, centre - bw // 2 - gap, bottom)
    parts["play"] = (centre - bw // 2, top, centre - bw // 2 + bw, bottom)
    parts["next"] = (centre - bw // 2 + bw + gap, top, centre - bw // 2 + 2 * bw + gap, bottom)
    parts["height"] = y + s(_MARGIN - 4)
    return parts


def bar_x(bar, seconds, duration):
    """The x position on the bar for a time."""
    if not duration or duration <= 0:
        return bar[0]
    fraction = min(1.0, max(0.0, seconds / duration))
    return bar[0] + int(round(fraction * (bar[2] - bar[0])))


def bar_seconds(bar, x, duration):
    """The time for an x position on the bar."""
    if not duration or bar[2] <= bar[0]:
        return 0.0
    return min(1.0, max(0.0, (x - bar[0]) / (bar[2] - bar[0]))) * duration


def hit(parts, x, y, scale):
    """What is at a point: "bar", "previous", "play", "next" or None.

    The bar is easier to hit than it looks: a little above and below counts.
    """
    for name in ("previous", "play", "next"):
        l, t, r, b = parts[name]
        if l <= x < r and t <= y < b:
            return name
    l, t, r, b = parts["bar"]
    slack = int(round(8 * scale))
    if l - slack <= x < r + slack and t - slack <= y < b + slack:
        return "bar"
    return None


def status_text(view):
    if view.message:
        return view.message
    speed = f"{view.speed:.2f}".rstrip("0").rstrip(".")
    parts = ["End of file" if view.ended else "Playing" if view.playing else "Paused",
             f"Volume {view.volume}%", f"Speed {speed}x", f"Jump {clock_time(view.jump)}"]
    if view.loop:
        parts.append(f"Loop {clock_time(view.loop[0])} to {clock_time(view.loop[1])}")
    return "   ·   ".join(parts)


def times_text(view):
    """(left text, right text) under the bar."""
    if view.duration is None or view.position is None:
        return "", ""
    # Work in whole seconds as shown, so elapsed plus remaining always equals the total.
    whole = lambda seconds: int(seconds + 0.05)
    left = max(0, whole(view.duration) - whole(view.position))
    return clock_time(view.position), f"-{clock_time(left)}   /   {clock_time(view.duration)}"


# ----- Windows drawing -----

class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [("hdc", wt.HDC), ("fErase", wt.BOOL), ("rcPaint", wt.RECT), ("fRestore", wt.BOOL),
                ("fIncUpdate", wt.BOOL), ("rgbReserved", ctypes.c_byte * 32)]


class HIGHCONTRASTW(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwFlags", wt.DWORD), ("lpszDefaultScheme", wt.LPWSTR)]


H = wt.HANDLE
user32.BeginPaint.restype = wt.HDC
user32.BeginPaint.argtypes = [wt.HWND, ctypes.POINTER(PAINTSTRUCT)]
user32.EndPaint.argtypes = [wt.HWND, ctypes.POINTER(PAINTSTRUCT)]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.FillRect.argtypes = [wt.HDC, ctypes.POINTER(wt.RECT), H]
user32.DrawTextW.argtypes = [wt.HDC, wt.LPCWSTR, ctypes.c_int, ctypes.POINTER(wt.RECT), wt.UINT]
user32.GetSysColor.restype = wt.DWORD
user32.GetSysColor.argtypes = [ctypes.c_int]
user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleBitmap.restype = H
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.SelectObject.restype = H
gdi32.SelectObject.argtypes = [wt.HDC, H]
gdi32.DeleteObject.argtypes = [H]
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.BitBlt.argtypes = [wt.HDC] + [ctypes.c_int] * 4 + [wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.GetStockObject.restype = H
gdi32.GetStockObject.argtypes = [ctypes.c_int]
gdi32.SetDCBrushColor.argtypes = [wt.HDC, wt.DWORD]
gdi32.SetDCPenColor.argtypes = [wt.HDC, wt.DWORD]
gdi32.SetTextColor.argtypes = [wt.HDC, wt.DWORD]
gdi32.SetBkMode.argtypes = [wt.HDC, ctypes.c_int]
gdi32.Polygon.argtypes = [wt.HDC, ctypes.POINTER(wt.POINT), ctypes.c_int]
gdi32.CreateFontW.restype = H
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]

DC_BRUSH, DC_PEN, TRANSPARENT, SRCCOPY = 18, 19, 1, 0x00CC0020
DT_LEFT, DT_CENTER, DT_RIGHT = 0x0, 0x1, 0x2
DT_LINE = 0x4 | 0x20 | 0x800 | 0x8000   # vertically centred, single line, no "&" prefixes, "..." if too long
SPI_GETHIGHCONTRAST, HCF_HIGHCONTRASTON = 0x0042, 0x1
COLOR_WINDOW, COLOR_WINDOWTEXT, COLOR_HIGHLIGHT, COLOR_GRAYTEXT, COLOR_HOTLIGHT = 5, 8, 13, 17, 26


def windows_high_contrast():
    hc = HIGHCONTRASTW()
    hc.cbSize = ctypes.sizeof(hc)
    return bool(user32.SystemParametersInfoW(SPI_GETHIGHCONTRAST, hc.cbSize, ctypes.byref(hc), 0)
                and hc.dwFlags & HCF_HIGHCONTRASTON)


def _windows_uses_light_apps():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return bool(winreg.QueryValueEx(key, "AppsUseLightTheme")[0])
    except OSError:
        return True


def colours(theme):
    """The colours for a theme name. Windows' own high-contrast mode always wins."""
    if windows_high_contrast():
        c = user32.GetSysColor
        return Colours(c(COLOR_WINDOW), c(COLOR_WINDOWTEXT), c(COLOR_WINDOWTEXT), c(COLOR_HIGHLIGHT),
                       c(COLOR_WINDOW), c(COLOR_WINDOWTEXT), c(COLOR_HOTLIGHT), c(COLOR_GRAYTEXT))
    if theme == "windows":
        theme = "light" if _windows_uses_light_apps() else "dark"
    return _PALETTES.get(theme, _PALETTES["dark"])


class Painter:
    """Draws a View. Keeps its fonts between paints."""

    def __init__(self):
        self._fonts = {}
        self._font_scale = None

    def _font(self, name, scale):
        if scale != self._font_scale:
            for handle in self._fonts.values():
                gdi32.DeleteObject(handle)
            self._fonts, self._font_scale = {}, scale
        if name not in self._fonts:
            pixels, weight = {"title": (22, 700), "sub": (15, 400), "times": (19, 600), "status": (15, 400)}[name]
            self._fonts[name] = gdi32.CreateFontW(-int(round(pixels * scale)), 0, 0, 0, weight,
                                                  0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        return self._fonts[name]

    def paint(self, hwnd, view, theme, scale):
        ps = PAINTSTRUCT()
        target = user32.BeginPaint(hwnd, ctypes.byref(ps))
        client = wt.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(client))
        width, height = max(1, client.right), max(1, client.bottom)
        dc = gdi32.CreateCompatibleDC(target)
        bitmap = gdi32.CreateCompatibleBitmap(target, width, height)
        old = gdi32.SelectObject(dc, bitmap)
        try:
            self._draw(dc, width, height, view, colours(theme), scale)
            gdi32.BitBlt(target, 0, 0, width, height, dc, 0, 0, SRCCOPY)
        finally:
            gdi32.SelectObject(dc, old)
            gdi32.DeleteObject(bitmap)
            gdi32.DeleteDC(dc)
            user32.EndPaint(hwnd, ctypes.byref(ps))

    def _draw(self, dc, width, height, view, c, scale):
        brush = gdi32.GetStockObject(DC_BRUSH)
        gdi32.SelectObject(dc, brush)
        gdi32.SelectObject(dc, gdi32.GetStockObject(DC_PEN))
        gdi32.SetBkMode(dc, TRANSPARENT)

        def fill(rect, colour):
            gdi32.SetDCBrushColor(dc, colour)
            user32.FillRect(dc, ctypes.byref(wt.RECT(*rect)), brush)

        def frame(rect, colour, t):
            l, top, r, b = rect
            for part in ((l, top, r, top + t), (l, b - t, r, b), (l, top, l + t, b), (r - t, top, r, b)):
                fill(part, colour)

        def text(rect, string, font, colour, align=DT_LEFT):
            if string:
                gdi32.SelectObject(dc, self._font(font, scale))
                gdi32.SetTextColor(dc, colour)
                user32.DrawTextW(dc, string, -1, ctypes.byref(wt.RECT(*rect)), DT_LINE | align)

        def shape(points, colour):
            gdi32.SetDCBrushColor(dc, colour)
            gdi32.SetDCPenColor(dc, colour)
            gdi32.Polygon(dc, (wt.POINT * len(points))(*[wt.POINT(int(x), int(y)) for x, y in points]), len(points))

        line = max(1, int(round(scale)))
        fill((0, 0, width, height), c.background)
        p = layout(width, scale)

        text(p["title"], view.name, "title", c.text)
        text(p["sub"], "   ·   ".join(x for x in (view.place, view.chapter) if x), "sub", c.dim)

        # Progress bar: trough, loop section, played part, outline, then the marks.
        bar = p["bar"]
        fill(bar, c.trough)
        if view.duration:
            if view.loop:
                fill((bar_x(bar, view.loop[0], view.duration), bar[1],
                      max(bar_x(bar, view.loop[1], view.duration), bar_x(bar, view.loop[0], view.duration) + line),
                      bar[3]), c.loop)
            x = bar_x(bar, view.position or 0, view.duration)
            inset = 3 * line if view.loop else 0   # keep the loop shading visible around the played part
            fill((bar[0], bar[1] + inset, x, bar[3] - inset), c.accent)
            for start in view.chapters:
                if start > 0.5:
                    mx = bar_x(bar, start, view.duration)
                    fill((mx - line, bar[1] - 5 * line, mx + line, bar[3]), c.mark)
            for mark in view.bookmarks:
                mx = bar_x(bar, mark, view.duration)
                shape(((mx, bar[3] - line), (mx - 5 * line, bar[3] + 6 * line), (mx + 5 * line, bar[3] + 6 * line)),
                      c.bookmark)
            fill((x - 2 * line, bar[1] - 3 * line, x + 2 * line, bar[3] + 3 * line), c.text)   # the playhead
        frame(bar, c.text, line)

        left, right = times_text(view)
        text(p["times"], left, "times", c.text)
        text(p["times"], right, "times", c.text, DT_RIGHT)

        for name in ("previous", "play", "next"):
            l, top, r, b = p[name]
            ink = c.text
            if view.pressed == name:   # a button being clicked is shown filled, its symbol in the background colour
                fill(p[name], c.text)
                ink = c.background
            frame(p[name], c.text, line)
            cx, cy, u = (l + r) / 2, (top + b) / 2, (b - top) / 4
            if name == "play" and view.playing:
                fill((int(cx - u), int(cy - u), int(cx - u / 4), int(cy + u)), ink)
                fill((int(cx + u / 4), int(cy - u), int(cx + u), int(cy + u)), ink)
            elif name == "play":
                shape(((cx - u * 0.8, cy - u), (cx - u * 0.8, cy + u), (cx + u, cy)), ink)
            else:
                d = 1 if name == "next" else -1   # a triangle against a bar: skip to the next or previous file
                shape(((cx - d * u, cy - u), (cx - d * u, cy + u), (cx + d * u * 0.5, cy)), ink)
                fill((int(min(cx + d * u * 0.6, cx + d * u)), int(cy - u), int(max(cx + d * u * 0.6, cx + d * u)),
                      int(cy + u)), ink)

        text(p["status"], status_text(view), "status", c.dim, DT_CENTER)
