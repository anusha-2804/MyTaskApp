"""Visual design tokens, design switching and canvas drawing helpers.

The app has two designs:

- ``iris``: "Midnight Iris", violet accents on bordered jewel-toned cards.
- ``cadence``: "Cadence", the calm editorial design produced with Stitch:
  indigo-ink surfaces, coral primary actions, borderless tonal cards.

Every token below is a module attribute that :func:`set_design` replaces.
Read tokens as ``theme.NAME`` (``import theme as T``) at the moment a widget
is built, never with ``from theme import NAME``: that copies the value of
the design active at import time. After switching, the app rebuilds its
widgets so they pick up the new values.
"""

import os

from kivy.core.text import LabelBase
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp

from storage import atomic_write_json, load_json


def with_alpha(color, alpha):
    return (color[0], color[1], color[2], alpha)


def mix(base, target, amount):
    return (
        base[0] + (target[0] - base[0]) * amount,
        base[1] + (target[1] - base[1]) * amount,
        base[2] + (target[2] - base[2]) * amount,
        base[3] + (target[3] - base[3]) * amount,
    )


def hex_color(value, alpha=1.0):
    value = value.lstrip("#")
    return (
        int(value[0:2], 16) / 255,
        int(value[2:4], 16) / 255,
        int(value[4:6], 16) / 255,
        alpha,
    )


PRIORITY_ORDER = (
    "Urgent + Important",
    "Urgent + Not Important",
    "Not Urgent + Important",
    "Not Urgent + Not Important",
)

# Short accessible labels for priorities
PRIORITY_SHORT_LABELS = {
    "Urgent + Important": "Urgent · Important",
    "Urgent + Not Important": "Urgent",
    "Not Urgent + Important": "Important",
    "Not Urgent + Not Important": "Low priority",
}


# ---------------------------------------------------------------------------
# Midnight Iris
# ---------------------------------------------------------------------------

_IRIS_ACCENT = (0.569, 0.431, 0.961, 1)            # #916EF5 iris violet
_IRIS_ACCENT_LIGHT = (0.765, 0.678, 1.000, 1)      # #C3ADFF luminous lavender

IRIS = {
    # Core dark-mode surfaces
    "BG": (0.067, 0.055, 0.106, 1),                # #110E1B canvas
    "SURFACE": (0.114, 0.098, 0.169, 1),           # #1D192B cards
    "SURFACE_ELEVATED": (0.145, 0.125, 0.212, 1),  # #252036 interactive / modal cards
    "SURFACE_RAISED": (0.192, 0.169, 0.275, 1),    # #312B46 controls, tracks, pills
    "SURFACE_HIGHEST": (0.235, 0.208, 0.333, 1),   # #3C3555 strongest control tone
    "SURFACE_LOW": (0.090, 0.075, 0.137, 1),       # #171323 recessed areas
    "INPUT_BG": (0.165, 0.141, 0.239, 1),          # #2A243D text inputs
    "NAV_BG": (0.090, 0.075, 0.137, 1),            # #171323 bottom nav bar
    # Borders & hairlines
    "BORDER": (0.286, 0.251, 0.396, 0.55),
    "BORDER_STRONG": (0.396, 0.349, 0.545, 0.78),
    "DIVIDER": (0.255, 0.224, 0.353, 0.45),
    "OUTLINE": (0.545, 0.506, 0.647, 1),           # icon strokes, unchecked boxes
    # Accents & semantic colors
    "ACCENT": _IRIS_ACCENT,
    "ACCENT_LIGHT": _IRIS_ACCENT_LIGHT,
    "ACCENT_SOFT": (0.569, 0.431, 0.961, 0.20),
    "SECONDARY": _IRIS_ACCENT_LIGHT,
    "TEAL": (0.200, 0.800, 0.741, 1),              # #33CCBD mint teal
    "TEAL_SOFT": (0.200, 0.800, 0.741, 0.20),
    "GOLD": (1.000, 0.792, 0.220, 1),              # #FFCA38 radiant star gold
    "SUCCESS": (0.239, 0.761, 0.561, 1),           # #3DC28F emerald
    "WARNING": (0.933, 0.600, 0.282, 1),           # #EE9948 warm amber
    "DANGER": (0.878, 0.333, 0.408, 1),            # #E05568 coral crimson
    "DANGER_SOFT": (0.878, 0.333, 0.408, 0.22),
    "ERROR_CONTAINER": (0.878, 0.333, 0.408, 1),
    "ON_ERROR_CONTAINER": (1.0, 1.0, 1.0, 1),
    # Typography colors
    "TEXT": (0.961, 0.949, 0.992, 1),              # #F5F2FD primary text
    "TEXT_SECONDARY": (0.745, 0.714, 0.827, 1),    # #BEB6D3 secondary text
    "TEXT_MUTED": (0.545, 0.506, 0.647, 1),        # #8B81A5 muted captions / hints
    "TEXT_ON_ACCENT": (1.0, 1.0, 1.0, 1),
    "TEXT_ON_SUCCESS": (1.0, 1.0, 1.0, 1),
    "TEXT_DARK": (0.090, 0.075, 0.145, 1),
    "OVERLAY": (0.02, 0.015, 0.05, 0.78),
    # Priority colors (Eisenhower quadrants)
    "PRIORITY_COLORS": {
        "Urgent + Important": (0.949, 0.388, 0.490, 1),
        "Urgent + Not Important": (0.957, 0.671, 0.290, 1),
        "Not Urgent + Important": (0.380, 0.671, 0.961, 1),
        "Not Urgent + Not Important": (0.361, 0.788, 0.671, 1),
    },
    # Category spinner option colors
    "CATEGORY_COLORS": {
        "Cleaning Chores": (0.18, 0.42, 0.50, 1),
        "Finances": (0.40, 0.27, 0.56, 1),
        "Shopping": (0.16, 0.44, 0.39, 1),
        "Self-Wellness": (0.50, 0.26, 0.34, 1),
        "Miscellaneous Chores": (0.46, 0.37, 0.22, 1),
    },
    # Category card theme: (card_bg, accent_color)
    "CATEGORY_THEMES": {
        "Cleaning Chores": ((0.118, 0.204, 0.263, 1), (0.310, 0.788, 0.863, 1)),
        "Finances": ((0.196, 0.137, 0.286, 1), (0.722, 0.545, 0.988, 1)),
        "Shopping": ((0.110, 0.227, 0.208, 1), (0.278, 0.824, 0.667, 1)),
        "Self-Wellness": ((0.255, 0.141, 0.192, 1), (0.953, 0.498, 0.620, 1)),
        "Miscellaneous Chores": ((0.231, 0.192, 0.125, 1), (0.949, 0.722, 0.341, 1)),
    },
    "DEFAULT_CATEGORY_THEME": ((0.165, 0.141, 0.239, 1), _IRIS_ACCENT_LIGHT),
    # Note card themes: (card_bg, accent_strip)
    "NOTE_THEMES": (
        ((0.165, 0.141, 0.251, 1), (0.635, 0.506, 0.969, 1)),  # Iris
        ((0.118, 0.196, 0.239, 1), (0.302, 0.776, 0.847, 1)),  # Ocean
        ((0.235, 0.141, 0.192, 1), (0.933, 0.486, 0.620, 1)),  # Berry
        ((0.129, 0.212, 0.180, 1), (0.329, 0.808, 0.624, 1)),  # Sage
        ((0.235, 0.184, 0.129, 1), (0.945, 0.690, 0.329, 1)),  # Amber
        ((0.145, 0.169, 0.259, 1), (0.451, 0.678, 0.969, 1)),  # Cobalt
    ),
    # Heatmap ramp (0% / 0 tasks -> 100% / 4+ tasks)
    "HEAT_COLORS": (
        (0.180, 0.157, 0.259, 1),  # 0% — subtle slate
        (0.145, 0.310, 0.345, 1),  # 1-25% — deep sea
        (0.145, 0.482, 0.490, 1),  # 26-50% — ocean teal
        (0.173, 0.659, 0.627, 1),  # 51-75% — bright teal
        (0.255, 0.835, 0.757, 1),  # 76-100% — luminous mint
    ),
    # Shape
    "RADIUS_CARD": dp(18),
    "RADIUS_CONTROL": dp(12),
}


# ---------------------------------------------------------------------------
# Cadence (Stitch)
# ---------------------------------------------------------------------------

_C_SURFACE = hex_color("#11131D")
_C_CONTAINER = hex_color("#1D1F2A")
_C_CONTAINER_HIGH = hex_color("#282934")
_C_PRIMARY = hex_color("#FFB3AF")
_C_PRIMARY_CONTAINER = hex_color("#F46060")
_C_SECONDARY = hex_color("#CEBDFF")
_C_TERTIARY = hex_color("#5CDCAC")
_C_AMBER = hex_color("#F59E0B")


def _over_container(color, amount):
    return mix(_C_CONTAINER_HIGH, color, amount)


CADENCE = {
    "BG": _C_SURFACE,                                   # surface
    "SURFACE": _C_CONTAINER,                            # surface-container (cards)
    "SURFACE_ELEVATED": _C_CONTAINER,                   # dialogs sit on the same tone
    "SURFACE_RAISED": _C_CONTAINER_HIGH,                # surface-container-high (chips, tracks)
    "SURFACE_HIGHEST": hex_color("#32343F"),            # surface-container-highest
    "SURFACE_LOW": hex_color("#191B25"),                # surface-container-low
    "INPUT_BG": _C_CONTAINER,
    "NAV_BG": hex_color("#191B25"),
    # Borderless: tonal layers replace borders, hairlines only as dividers
    "BORDER": hex_color("#2E303B", 0.0),
    "BORDER_STRONG": hex_color("#2E303B", 0.0),
    "DIVIDER": hex_color("#2E303B"),                    # outline-variant
    "OUTLINE": hex_color("#757683"),
    # Accents & semantic colors
    "ACCENT": _C_PRIMARY_CONTAINER,                     # prominent action buttons
    "ACCENT_LIGHT": _C_PRIMARY,                         # high-emphasis text / active nav
    "ACCENT_SOFT": with_alpha(_C_PRIMARY, 0.14),
    "SECONDARY": _C_SECONDARY,
    "TEAL": _C_TERTIARY,
    "TEAL_SOFT": with_alpha(_C_TERTIARY, 0.18),
    "GOLD": hex_color("#FBBF24"),
    "SUCCESS": _C_TERTIARY,
    "WARNING": _C_AMBER,
    "DANGER": hex_color("#FFB4AB"),                     # error (text)
    "DANGER_SOFT": hex_color("#93000A", 0.35),
    "ERROR_CONTAINER": hex_color("#93000A"),
    "ON_ERROR_CONTAINER": hex_color("#FFDAD6"),
    # Typography colors
    "TEXT": hex_color("#E1E1F0"),                       # on-surface
    "TEXT_SECONDARY": hex_color("#AAAAB8"),             # on-surface-variant
    "TEXT_MUTED": hex_color("#80818E"),                 # between variant and outline
    "TEXT_ON_ACCENT": hex_color("#2B0004"),             # on-primary-container
    "TEXT_ON_SUCCESS": hex_color("#003827"),            # on-tertiary
    "TEXT_DARK": _C_SURFACE,
    "OVERLAY": hex_color("#05060B", 0.72),
    "PRIORITY_COLORS": {
        "Urgent + Important": hex_color("#F46060"),
        "Urgent + Not Important": _C_AMBER,
        "Not Urgent + Important": hex_color("#A78BFA"),
        "Not Urgent + Not Important": _C_TERTIARY,
    },
    "CATEGORY_COLORS": {
        "Cleaning Chores": _over_container(_C_TERTIARY, 0.30),
        "Finances": _over_container(_C_SECONDARY, 0.30),
        "Shopping": _over_container(_C_TERTIARY, 0.30),
        "Self-Wellness": _over_container(_C_PRIMARY, 0.30),
        "Miscellaneous Chores": _over_container(_C_AMBER, 0.30),
    },
    "CATEGORY_THEMES": {
        "Cleaning Chores": (_C_CONTAINER, _C_TERTIARY),
        "Finances": (_C_CONTAINER, _C_SECONDARY),
        "Shopping": (_C_CONTAINER, _C_TERTIARY),
        "Self-Wellness": (_C_CONTAINER, _C_PRIMARY),
        "Miscellaneous Chores": (_C_CONTAINER, _C_AMBER),
    },
    "DEFAULT_CATEGORY_THEME": (_C_CONTAINER, _C_SECONDARY),
    "NOTE_THEMES": ((_C_CONTAINER, _C_SECONDARY),),
    "HEAT_COLORS": (
        _C_CONTAINER_HIGH,
        _over_container(_C_TERTIARY, 0.22),
        _over_container(_C_TERTIARY, 0.45),
        _over_container(_C_TERTIARY, 0.70),
        _C_TERTIARY,
    ),
    "RADIUS_CARD": dp(24),
    "RADIUS_CONTROL": dp(16),
}

DESIGNS = {"iris": IRIS, "cadence": CADENCE}
DESIGN_LABELS = {"iris": "Midnight Iris", "cadence": "Cadence"}
DESIGN_DESCRIPTIONS = {
    "iris": "Violet accents on jewel-toned, bordered cards.",
    "cadence": "Calm indigo ink, coral actions, borderless cards.",
}
DEFAULT_DESIGN = "iris"


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------

# Kivy's own Roboto, so the default font can be put back after Cadence.
_KIVY_ROBOTO = tuple(LabelBase._fonts.get("Roboto", ()))
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _font_file(name):
    path = os.path.join(FONT_DIR, name)
    return path if os.path.isfile(path) else None


def _kivy_font(name):
    from kivy import kivy_data_dir

    return os.path.join(kivy_data_dir, "fonts", name)


def _register_fonts(design):
    """Point the default font and the design's named fonts at their files.

    Cadence uses Manrope (headlines), Instrument Sans (body) and Red Hat Mono
    (dates and numbers) when their static TTFs are in ``fonts/``; otherwise it
    falls back to Kivy's bundled Roboto and Roboto Mono.
    """
    roboto_regular = _KIVY_ROBOTO[0] if _KIVY_ROBOTO else _kivy_font("Roboto-Regular.ttf")
    roboto_bold = (
        _KIVY_ROBOTO[2] if len(_KIVY_ROBOTO) > 2 else _kivy_font("Roboto-Bold.ttf")
    )
    mono = _font_file("RedHatMono-Medium.ttf") or _kivy_font("RobotoMono-Regular.ttf")
    LabelBase.register("CadenceMono", fn_regular=mono, fn_bold=mono)

    if design == "cadence":
        body = _font_file("InstrumentSans-Regular.ttf")
        body_bold = _font_file("InstrumentSans-SemiBold.ttf") or _font_file(
            "InstrumentSans-Bold.ttf"
        )
        display = _font_file("Manrope-Bold.ttf")
        display_medium = _font_file("Manrope-SemiBold.ttf") or display
    else:
        body = body_bold = display = display_medium = None

    LabelBase.register(
        "Roboto",
        fn_regular=body or roboto_regular,
        fn_bold=body_bold or roboto_bold,
    )
    # Regular weight = Manrope SemiBold for titles; bold = Manrope Bold for
    # headlines. Without Manrope, titles use Roboto Regular, which is closer
    # to a 600 weight than Roboto Bold is.
    LabelBase.register(
        "CadenceDisplay",
        fn_regular=display_medium or roboto_regular,
        fn_bold=display or roboto_bold,
    )


FONT_BODY = "Roboto"
FONT_DISPLAY = "CadenceDisplay"
FONT_MONO = "CadenceMono"


# ---------------------------------------------------------------------------
# Switching and persistence
# ---------------------------------------------------------------------------

DESIGN = DEFAULT_DESIGN
IS_CADENCE = False
SETTINGS_FILE = "settings.json"

# The tokens this module's own helpers read; set_design() assigns them (and
# every other key of IRIS / CADENCE) below.
BG = SURFACE = BORDER = ACCENT_LIGHT = RADIUS_CARD = None
PRIORITY_COLORS = CATEGORY_THEMES = DEFAULT_CATEGORY_THEME = None


def set_design(name):
    """Make ``name`` the active design: replace every token in this module.

    Also updates the colour tables in ``task_data`` in place, because other
    modules hold references to those dictionaries.
    """
    global DESIGN, IS_CADENCE
    if name not in DESIGNS:
        name = DEFAULT_DESIGN
    tokens = DESIGNS[name]
    globals().update(tokens)
    DESIGN = name
    IS_CADENCE = name == "cadence"

    import task_data

    task_data.PRIORITY_COLORS.clear()
    task_data.PRIORITY_COLORS.update(
        (priority, tokens["PRIORITY_COLORS"][priority]) for priority in PRIORITY_ORDER
    )
    task_data.CATEGORY_COLORS.clear()
    task_data.CATEGORY_COLORS.update(tokens["CATEGORY_COLORS"])
    _register_fonts(name)
    return name


def load_saved_design(storage_dir):
    result = load_json(os.path.join(storage_dir, SETTINGS_FILE), {}, dict)
    name = result.data.get("design") if isinstance(result.data, dict) else None
    return name if name in DESIGNS else DEFAULT_DESIGN


def save_design(storage_dir, name):
    path = os.path.join(storage_dir, SETTINGS_FILE)
    result = load_json(path, {}, dict)
    settings = dict(result.data) if isinstance(result.data, dict) else {}
    settings["design"] = name
    try:
        atomic_write_json(path, settings)
    except OSError:
        return False
    return True


set_design(DEFAULT_DESIGN)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------


def category_theme(category):
    return CATEGORY_THEMES.get(category, DEFAULT_CATEGORY_THEME)


def priority_color(priority, fallback=None):
    return PRIORITY_COLORS.get(priority, fallback or ACCENT_LIGHT)


def apply_solid_bg(widget, color=None):
    """Paint a solid background on widget.canvas.before and keep it synced."""
    color = BG if color is None else color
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
    bg=None,
    border=None,
    radius=None,
    border_width=None,
    no_border=False,
):
    """Paint a crisp rounded card using nested RoundedRectangles (zero Line corner artifacts).

    ``bg`` and ``border`` default to the active design's SURFACE and BORDER;
    pass ``no_border=True`` for a card without a border. ``radius`` may be a
    number or a 4-item list (top-left, top-right, bottom-right, bottom-left).
    """
    bg = SURFACE if bg is None else bg
    if no_border:
        border = None
    elif border is None:
        border = BORDER
    if border is not None and border[3] <= 0.001:
        border = None
    radii = list(radius) if isinstance(radius, (list, tuple)) else [
        RADIUS_CARD if radius is None else radius
    ] * 4
    bw = dp(1) if border_width is None else border_width
    fill_rgba = (
        mix(SURFACE, (bg[0], bg[1], bg[2], 1), bg[3])
        if bg[3] < 0.99 and border is not None
        else bg
    )
    with widget.canvas.before:
        border_color_instr = Color(*(border if border is not None else (0, 0, 0, 0)))
        border_rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=radii)
        bg_color = Color(*fill_rgba)
        rect = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[max(0, r - bw) for r in radii]
        )

    def _update(*_):
        border_rect.pos = widget.pos
        border_rect.size = widget.size
        if border is not None and widget.width > bw * 2 and widget.height > bw * 2:
            rect.pos = (widget.x + bw, widget.y + bw)
            rect.size = (widget.width - bw * 2, widget.height - bw * 2)
            rect.radius = [max(0, r - bw) for r in radii]
        else:
            rect.pos = widget.pos
            rect.size = widget.size
            rect.radius = radii

    widget.bind(pos=_update, size=_update)
    _update()
    return bg_color, rect, border_color_instr, border_rect
