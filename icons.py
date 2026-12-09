"""Line icons drawn with Kivy canvas instructions (font-independent).

Call these inside a ``with widget.canvas:`` block after setting a Color.
"""

from kivy.graphics import Ellipse, Line
from kivy.metrics import dp


def draw_nav_icon(icon, cx, cy, size):
    """Bottom navigation glyphs: today, tasks, calendar, progress, planning, notes."""
    if icon == "today":
        # Refined home silhouette
        Line(
            points=(
                cx - size * 1.05, cy + size * 0.05,
                cx, cy + size * 0.95,
                cx + size * 1.05, cy + size * 0.05,
            ),
            width=dp(1.7),
            cap="round",
            joint="round",
        )
        Line(
            points=(
                cx - size * 0.76, cy + size * 0.12,
                cx - size * 0.76, cy - size * 0.85,
                cx + size * 0.76, cy - size * 0.85,
                cx + size * 0.76, cy + size * 0.12,
            ),
            width=dp(1.6),
            cap="round",
            joint="round",
        )
        Line(
            points=(
                cx - size * 0.22, cy - size * 0.85,
                cx - size * 0.22, cy - size * 0.22,
                cx + size * 0.22, cy - size * 0.22,
                cx + size * 0.22, cy - size * 0.85,
            ),
            width=dp(1.4),
            cap="round",
            joint="round",
        )
    elif icon == "tasks":
        for offset in (-size * 0.60, 0, size * 0.60):
            y = cy + offset
            Line(
                points=(
                    cx - size * 0.92, y + size * 0.02,
                    cx - size * 0.70, y - size * 0.20,
                    cx - size * 0.36, y + size * 0.24,
                ),
                width=dp(1.6),
                cap="round",
                joint="round",
            )
            Line(
                points=(cx - size * 0.08, y, cx + size * 0.92, y),
                width=dp(1.7),
                cap="round",
            )
    elif icon == "calendar":
        Line(
            rounded_rectangle=(
                cx - size * 0.92,
                cy - size * 0.84,
                size * 1.84,
                size * 1.60,
                dp(3.5),
            ),
            width=dp(1.6),
        )
        Line(
            points=(
                cx - size * 0.92, cy + size * 0.26,
                cx + size * 0.92, cy + size * 0.26,
            ),
            width=dp(1.5),
        )
        for offset in (-size * 0.46, size * 0.46):
            Line(
                points=(
                    cx + offset, cy + size * 0.98,
                    cx + offset, cy + size * 0.56,
                ),
                width=dp(1.7),
                cap="round",
            )
        for x_offset in (-size * 0.44, 0, size * 0.44):
            for y_offset in (-size * 0.14, -size * 0.50):
                Ellipse(
                    pos=(cx + x_offset - dp(1.3), cy + y_offset - dp(1.3)),
                    size=(dp(2.6), dp(2.6)),
                )
    elif icon == "progress":
        Line(
            points=(
                cx - size * 0.92, cy + size * 0.86,
                cx - size * 0.92, cy - size * 0.84,
                cx + size * 0.96, cy - size * 0.84,
            ),
            width=dp(1.6),
            cap="round",
            joint="round",
        )
        for x_offset, bar_height in (
            (-size * 0.42, size * 0.68),
            (size * 0.08, size * 1.28),
            (size * 0.58, size * 0.96),
        ):
            Line(
                points=(
                    cx + x_offset, cy - size * 0.64,
                    cx + x_offset, cy - size * 0.64 + bar_height,
                ),
                width=dp(2.6),
                cap="round",
            )
    elif icon == "planning":
        Line(
            rounded_rectangle=(
                cx - size * 0.86,
                cy - size * 0.82,
                size * 1.72,
                size * 1.64,
                dp(4),
            ),
            width=dp(1.6),
        )
        Line(
            points=(
                cx - size * 0.42, cy + size * 0.02,
                cx - size * 0.08, cy - size * 0.34,
                cx + size * 0.48, cy + size * 0.34,
            ),
            width=dp(1.8),
            cap="round",
            joint="round",
        )
    elif icon == "notes":
        Line(
            points=(
                cx - size * 0.72, cy - size * 0.92,
                cx + size * 0.28, cy - size * 0.92,
                cx + size * 0.74, cy - size * 0.46,
                cx + size * 0.74, cy + size * 0.92,
                cx - size * 0.72, cy + size * 0.92,
            ),
            width=dp(1.6),
            close=True,
            joint="round",
        )
        Line(
            points=(
                cx + size * 0.28, cy - size * 0.92,
                cx + size * 0.28, cy - size * 0.46,
                cx + size * 0.74, cy - size * 0.46,
            ),
            width=dp(1.4),
            joint="round",
        )
        for y_offset in (size * 0.40, size * 0.02, -size * 0.36):
            Line(
                points=(
                    cx - size * 0.38, cy + y_offset,
                    cx + (size * 0.14 if y_offset < 0 else size * 0.38), cy + y_offset,
                ),
                width=dp(1.3),
                cap="round",
            )


def draw_category_glyph(illustration, cx, cy, size):
    """Category glyphs: sparkle, finance, bag, wellness, list (default)."""
    if illustration == "sparkle":
        # Clean four-point sparkle stars
        for ox, oy, r in (
            (-size * 0.15, size * 0.05, size * 0.88),
            (size * 0.65, size * 0.65, size * 0.34),
            (size * 0.62, -size * 0.58, size * 0.28),
        ):
            px, py = cx + ox, cy + oy
            Line(
                points=(px, py - r, px, py + r),
                width=dp(1.8),
                cap="round",
            )
            Line(
                points=(px - r, py, px + r, py),
                width=dp(1.8),
                cap="round",
            )
            d = r * 0.42
            Line(
                points=(px - d, py - d, px + d, py + d),
                width=dp(1.3),
                cap="round",
            )
            Line(
                points=(px - d, py + d, px + d, py - d),
                width=dp(1.3),
                cap="round",
            )
    elif illustration == "finance":
        Line(
            rounded_rectangle=(
                cx - size * 0.92, cy - size * 0.58,
                size * 1.84, size * 1.16, dp(3.5),
            ),
            width=dp(1.7),
        )
        Line(circle=(cx, cy, size * 0.28), width=dp(1.5))
        for side in (-1, 1):
            Line(
                points=(
                    cx + side * size * 0.62, cy - size * 0.22,
                    cx + side * size * 0.62, cy + size * 0.22,
                ),
                width=dp(1.4),
                cap="round",
            )
    elif illustration == "bag":
        Line(
            points=(
                cx - size * 0.84, cy + size * 0.48,
                cx + size * 0.84, cy + size * 0.48,
                cx + size * 0.72, cy - size * 0.82,
                cx - size * 0.72, cy - size * 0.82,
            ),
            width=dp(1.7),
            close=True,
            joint="round",
        )
        Line(
            points=(
                cx - size * 0.40, cy + size * 0.48,
                cx - size * 0.30, cy + size * 0.96,
                cx + size * 0.30, cy + size * 0.96,
                cx + size * 0.40, cy + size * 0.48,
            ),
            width=dp(1.7),
            cap="round",
            joint="round",
        )
    elif illustration == "wellness":
        Line(circle=(cx, cy, size * 0.86), width=dp(1.7))
        for eye_x in (-size * 0.30, size * 0.30):
            Ellipse(
                pos=(cx + eye_x - dp(1.8), cy + size * 0.14 - dp(1.8)),
                size=(dp(3.6), dp(3.6)),
            )
        smile_points = []
        for step in range(9):
            t = -1 + step / 4
            smile_points.extend((
                cx + t * size * 0.38,
                cy - size * 0.14 - (1 - t * t) * size * 0.22,
            ))
        Line(points=smile_points, width=dp(1.7), cap="round")
    else:
        for offset in (-size * 0.56, 0, size * 0.56):
            y = cy + offset
            Ellipse(
                pos=(cx - size * 0.86, y - dp(2.2)),
                size=(dp(4.4), dp(4.4)),
            )
            Line(
                points=(cx - size * 0.34, y, cx + size * 0.86, y),
                width=dp(1.8),
                cap="round",
            )
