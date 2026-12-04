"""Shared logo for the RSI Screener pages: a momentum gauge.

Used by dashboard.py (header logo, favicon) and lock_page.py (lock card logo, favicon),
so the browser tab keeps the same icon before and after unlocking.
"""

from __future__ import annotations

import base64

# Gauge mark drawn in currentColor, for inline use next to the title.
MARK_SVG = (
    '<svg class="logo-mark" viewBox="0 0 32 32" aria-hidden="true">'
    '<path d="M6 21.5 A10 10 0 0 1 26 21.5" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="16" y1="21.5" x2="22" y2="13.5" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>'
    '<circle cx="16" cy="21.5" r="2.4" fill="currentColor"/></svg>'
)

# Favicon: dark rounded tile with a light gauge, readable on light and dark browser tabs.
_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#1d1d1b"/>'
    '<path d="M6 21.5 A10 10 0 0 1 26 21.5" fill="none" stroke="#f7f7f5" stroke-width="3" stroke-linecap="round"/>'
    '<line x1="16" y1="21.5" x2="22" y2="13.5" stroke="#f7f7f5" stroke-width="3" stroke-linecap="round"/>'
    '<circle cx="16" cy="21.5" r="2.4" fill="#f7f7f5"/></svg>'
)

# 180x180 PNG of the same gauge with square corners (iPhone rounds them) for "Add to Home Screen".
_TOUCH_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAALQAAAC0CAYAAAA9zQYyAAAAAXNSR0IArs4c6QAAAERlWElmTU0AKgAAAAgAAYdpAAQAAAABAAAAGgAAAAAAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAtKADAAQAAAABAAAAtAAAAABW1ZZ5AAAPa0lEQVR4Ae1dfaxP9R9/c5HrOSQP97IpCs1T09ZlmU0lRlQkwl2emg2ryOL+wcQwu7UiZJRneagJZQqxi83UxVZIzHO0KE+JQnt9fr/b3Nu5937P+ZzzOZ/z/rzf23fuPd9zzufzenDu+3wey2RmNrhDEsIAEwbKMsEhMIQBxYAYWozAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAigExNCs5BYwYWjzAioFyrNDEBCY9PZ0aNGigPjVr1qQaNWqoD45XqFCBypcvr2r2119/0c2bN+n69ev0+++/q8/FixfpzJkz6oPjEnoMiKF98tekSRNq1aoVPfTQQ+qD32vVquXzLt6nX7hwgY4cOUKHDx9Wn/3796vfvc+Wo14MlMnMbHDH6ws59j8GHnjgAXriiScoKyuL2rRpQ9WqVTNKzeXLlyk/P5927dpFO3bsoKNHjxotP2mFiaE9FGvdujV169aNnnzySapfv77HGfEdOnv2LH311Ve0ceNG2rdvX3wVsbRkMfT/hUEO/MILL9Bzzz1H9erVs1SuwtWCuT/77DNas2aNysELf+vmb84bGulEdnY2tW/fnsqUKZNIF9y5c4d27txJH3/8sUpLEgkipEo7aei0tDR69tlnafDgwYSXOk6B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"

HEAD_ICONS = (
    '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,'
    + base64.b64encode(_FAVICON_SVG.encode()).decode() + '">\n'
    '<link rel="apple-touch-icon" href="data:image/png;base64,' + _TOUCH_PNG_B64 + '">\n'
    '<meta name="apple-mobile-web-app-title" content="RSI Screener">'
)

# Logo tile next to the title; the page supplies --fg / --bg colours.
LOGO_CSS = (
    ".logo{display:flex;align-items:center;gap:10px}"
    ".logo-tile{flex:none;display:grid;place-items:center;width:1.15em;height:1.15em;border-radius:.26em;"
    "background:var(--fg);color:var(--bg)}"
    ".logo-mark{width:72%;height:72%}"
)

LOGO_TILE = '<span class="logo-tile">' + MARK_SVG + '</span>'
