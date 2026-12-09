"""Shared visual design tokens and canvas drawing helpers for SelfOrgApp."""

from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp


def with_alpha(color, alpha):
    return (color[0], color[1], color[2], alpha)


def mix(base, target, amount):
    return (
        base[0] + (target[0] - base[0]) * amount,
        base[1] + (target[1] - base[1]) * amount,
        base[2] + (target[2] - base[2]) * amount,
        base[3] + (target[3] - base[3]) * amount,
    )


# Core dark-mode surfaces ("Midnight Iris")
BG = (0.067, 0.055, 0.106, 1)                # #110E1B canvas
SURFACE = (0.114, 0.098, 0.169, 1)           # #1D192B cards
SURFACE_ELEVATED = (0.145, 0.125, 0.212, 1)  # #252036 interactive / modal cards
SURFACE_RAISED = (0.192, 0.169, 0.275, 1)    # #312B46 controls, tracks, pills
INPUT_BG = (0.165, 0.141, 0.239, 1)          # #2A243D text inputs
NAV_BG = (0.090, 0.075, 0.137, 1)            # #171323 bottom nav bar

# Borders & hairlines
BORDER = (0.286, 0.251, 0.396, 0.55)
BORDER_STRONG = (0.396, 0.349, 0.545, 0.78)
DIVIDER = (0.255, 0.224, 0.353, 0.45)

# Accents & semantic colors
ACCENT = (0.569, 0.431, 0.961, 1)            # #916EF5 iris violet
ACCENT_LIGHT = (0.765, 0.678, 1.000, 1)      # #C3ADFF luminous lavender
ACCENT_SOFT = (0.569, 0.431, 0.961, 0.20)
TEAL = (0.200, 0.800, 0.741, 1)              # #33CCBD mint teal
TEAL_SOFT = (0.200, 0.800, 0.741, 0.20)
GOLD = (1.000, 0.792, 0.220, 1)              # #FFCA38 radiant star gold
SUCCESS = (0.239, 0.761, 0.561, 1)           # #3DC28F emerald
WARNING = (0.933, 0.600, 0.282, 1)           # #EE9948 warm amber
DANGER = (0.878, 0.333, 0.408, 1)            # #E05568 coral crimson
DANGER_SOFT = (0.878, 0.333, 0.408, 0.22)

# Typography
TEXT = (0.961, 0.949, 0.992, 1)              # #F5F2FD primary text
TEXT_SECONDARY = (0.745, 0.714, 0.827, 1)    # #BEB6D3 secondary text
TEXT_MUTED = (0.545, 0.506, 0.647, 1)        # #8B81A5 muted captions / hints
TEXT_ON_ACCENT = (1.0, 1.0, 1.0, 1)
TEXT_DARK = (0.090, 0.075, 0.145, 1)

# Category card theme: (card_bg, accent_color)
CATEGORY_THEMES = {
    "Cleaning Chores": ((0.118, 0.204, 0.263, 1), (0.310, 0.788, 0.863, 1)),
    "Finances": ((0.196, 0.137, 0.286, 1), (0.722, 0.545, 0.988, 1)),
    "Shopping": ((0.110, 0.227, 0.208, 1), (0.278, 0.824, 0.667, 1)),
    "Self-Wellness": ((0.255, 0.141, 0.192, 1), (0.953, 0.498, 0.620, 1)),
    "Miscellaneous Chores": ((0.231, 0.192, 0.125, 1), (0.949, 0.722, 0.341, 1)),
}
DEFAULT_CATEGORY_THEME = ((0.165, 0.141, 0.239, 1), ACCENT_LIGHT)

# Note card themes: (card_bg, accent_strip)
NOTE_THEMES = (
    ((0.165, 0.141, 0.251, 1), (0.635, 0.506, 0.969, 1)),  # Iris
    ((0.118, 0.196, 0.239, 1), (0.302, 0.776, 0.847, 1)),  # Ocean
    ((0.235, 0.141, 0.192, 1), (0.933, 0.486, 0.620, 1)),  # Berry
    ((0.129, 0.212, 0.180, 1), (0.329, 0.808, 0.624, 1)),  # Sage
    ((0.235, 0.184, 0.129, 1), (0.945, 0.690, 0.329, 1)),  # Amber
    ((0.145, 0.169, 0.259, 1), (0.451, 0.678, 0.969, 1)),  # Cobalt
)

# Dark-mode heatmap ramp (0% / 0 tasks -> 100% / 4+ tasks)
HEAT_COLORS = (
    (0.180, 0.157, 0.259, 1),  # 0% — subtle slate
    (0.145, 0.310, 0.345, 1),  # 1-25% — deep sea
    (0.145, 0.482, 0.490, 1),  # 26-50% — ocean teal
    (0.173, 0.659, 0.627, 1),  # 51-75% — bright teal
    (0.255, 0.835, 0.757, 1),  # 76-100% — luminous mint
)

# Short accessible labels for priorities
PRIORITY_SHORT_LABELS = {
    "Urgent + Important": "Urgent · Important",
    "Urgent + Not Important": "Urgent",
    "Not Urgent + Important": "Important",
    "Not Urgent + Not Important": "Low priority",
}


def category_theme(category):
    return CATEGORY_THEMES.get(category, DEFAULT_CATEGORY_THEME)


def apply_solid_bg(widget, color=BG):
    """Paint a solid background on widget.canvas.before and keep it synced."""
    with widget.canvas.before:
        bg_color = Color(*color)
        rect = Rectangle(pos=widget.pos, size=widget.size)

    def _update(*_):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=_update, size=_update)
    return bg_color, rect


def apply_card(
    widget,
    bg=SURFACE,
    border=BORDER,
    radius=None,
    border_width=None,
):
    """Paint a crisp rounded card using nested RoundedRectangles (zero Line corner artifacts)."""
    r = dp(18) if radius is None else radius
    bw = dp(1) if border_width is None else border_width
    fill_rgba = (
        mix(SURFACE, (bg[0], bg[1], bg[2], 1), bg[3])
        if bg[3] < 0.99 and border is not None
        else bg
    )
    with widget.canvas.before:
        border_color_instr = Color(*(border if border is not None else (0, 0, 0, 0)))
        border_rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[r])
        bg_color = Color(*fill_rgba)
        rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[max(0, r - bw)])

    def _update(*_):
        border_rect.pos = widget.pos
        border_rect.size = widget.size
        if border is not None and widget.width > bw * 2 and widget.height > bw * 2:
            rect.pos = (widget.x + bw, widget.y + bw)
            rect.size = (widget.width - bw * 2, widget.height - bw * 2)
            rect.radius = [max(0, r - bw)]
        else:
            rect.pos = widget.pos
            rect.size = widget.size
            rect.radius = [r]

    widget.bind(pos=_update, size=_update)
    _update()
    return bg_color, rect, border_color_instr, border_rect
