"""A tiny SVG drawing kit: boxes, arrows and text in the colours of the documentation site.

Colours are CSS variables, so one drawing works in the light and in the dark theme. Every text is measured
roughly while drawing; a text that would leave its box raises an error instead of producing an ugly figure.
"""

from __future__ import annotations

import html
import itertools
import math
import re
from pathlib import Path

PERSIAN = re.compile(r"[\u0600-\u06ff]")
# Inside Persian text, a Latin name such as run() or a formula such as 5 × 105 = 525 keeps its own direction.
LATIN = re.compile(
    r"[A-Za-z_][\w./*-]*(?:\(\)|\[[^]]*\])?|\(?\d[\d.]*\)?(?: [+×=−] \(?[\d.]+(?: [+×=−] [\d.]+)*\)?)+"
)
TONES = {  # name -> (fill, stroke)
    "a": ("var(--note-a)", "var(--arch-a)"),
    "b": ("var(--note-b)", "var(--arch-b)"),
    "c": ("var(--note-c)", "var(--arch-c)"),
    "d": ("var(--note-d)", "var(--arch-d)"),
    "warn": ("var(--warn-bg)", "var(--slot-4)"),
    "good": ("var(--good-bg)", "var(--good)"),
    "bad": ("var(--bad-bg)", "var(--bad)"),
    "grey": ("var(--raised)", "var(--control)"),
    "plain": ("var(--surface)", "var(--control)"),
}


class Canvas:
    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self._shapes: list[str] = []

    # --- shapes ---------------------------------------------------------------------------------------

    def band(self, x: float, y: float, w: float, h: float, tone: str = "grey", radius: int = 14) -> None:
        """A wide background area without text."""
        fill, _ = TONES[tone]
        self._shapes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"/>')

    def box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        *lines: str,
        tone: str = "a",
        size: float = 17,
        dashed: bool = False,
        italic: bool = False,
    ) -> None:
        """A rounded box with a bold title and smaller lines, all centred."""
        fill, stroke = TONES[tone]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self._shapes.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.6"{dash}/>'
        )
        small = size - 2.5
        total = size * 1.3 + len(lines) * small * 1.5
        baseline = y + (h - total) / 2 + size * 0.88
        self._fit(title, size, w - 12, bold=True)
        self.text(x + w / 2, baseline, title, size=size, bold=True, italic=italic)
        for i, line in enumerate(lines):
            self._fit(line, small, w - 10)
            self.text(x + w / 2, baseline + size * 0.3 + (i + 1) * small * 1.5, line, size=small, muted=True)

    def text(
        self,
        x: float,
        y: float,
        value: str,
        size: float = 15,
        bold: bool = False,
        muted: bool = False,
        italic: bool = False,
        anchor: str = "middle",
        color: str | None = None,
    ) -> None:
        """``anchor`` is start, middle or end, always seen from the left, also for Persian text."""
        rtl = bool(PERSIAN.search(value))
        if rtl and anchor != "middle":
            anchor = "end" if anchor == "start" else "start"  # SVG anchors follow the text direction
        fill = color or ("var(--muted)" if muted else "var(--ink)")
        style = (' font-weight="700"' if bold else "") + (' font-style="italic"' if italic else "")
        direction = ' direction="rtl"' if rtl else ""
        if rtl:
            value = LATIN.sub(lambda m: f"\u2066{m[0]}\u2069", value)
        self._shapes.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{style}{direction}>'
            f"{html.escape(value)}</text>"
        )

    def arrow(
        self,
        *points: tuple[float, float],
        label: str = "",
        tone: str = "grey",
        dashed: bool = False,
        head: str = "arrow",
        at: float = 0.5,
        shift: tuple[float, float] = (0, -7),
        size: float = 14.5,
        both: bool = False,
    ) -> None:
        """A line through ``points`` with rounded corners. ``head`` is arrow, triangle (inherits) or none."""
        color = "var(--muted)" if tone == "grey" else TONES[tone][1]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        path = _rounded(points, stop=9 if head != "none" else 0, start=9 if both else 0)
        self._shapes.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.8"{dash}/>')
        if head != "none":
            self._head(points[-2], points[-1], color, hollow=head == "triangle")
        if both:
            self._head(points[1], points[0], color, hollow=False)
        if label:
            x, y = _along(points, at)
            self.text(x + shift[0], y + shift[1], label, size=size, muted=True)

    def _head(self, before: tuple[float, float], tip: tuple[float, float], color: str, hollow: bool) -> None:
        angle = math.atan2(tip[1] - before[1], tip[0] - before[0])
        length, spread = (13, 0.5) if hollow else (10, 0.42)
        corners = [
            (tip[0] - length * math.cos(angle + side), tip[1] - length * math.sin(angle + side))
            for side in (spread, -spread)
        ]
        points = " ".join(f"{x:.1f},{y:.1f}" for x, y in [tip, *corners])
        fill = "var(--surface)" if hollow else color
        self._shapes.append(f'<polygon points="{points}" fill="{fill}" stroke="{color}" stroke-width="1.6"/>')

    def raw(self, shape: str) -> None:
        self._shapes.append(shape)

    # --- output ---------------------------------------------------------------------------------------

    def save(self, path: Path, title: str) -> None:
        body = "\n".join(self._shapes)
        path.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" role="img" '
            f'aria-label="{html.escape(title)}" font-family="Vazirmatn, sans-serif">\n{body}\n</svg>\n',
            encoding="utf-8",
            newline="\n",
        )

    @staticmethod
    def _fit(value: str, size: float, room: float, bold: bool = False) -> None:
        width = sum(0.3 if c in " .,:،؛()'|il" else 0.53 for c in value) * size * (1.06 if bold else 1)
        if width > room:
            raise ValueError(f"text too wide ({width:.0f} > {room:.0f}): {value}")


def _rounded(points: tuple[tuple[float, float], ...], stop: float, start: float, radius: float = 10) -> str:
    """SVG path through the points; the ends are shortened so that the line stops inside the arrow head."""
    pts = list(points)
    pts[-1] = _towards(pts[-1], pts[-2], stop)
    pts[0] = _towards(pts[0], pts[1], start)
    path = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for before, corner, after in zip(pts, pts[1:], pts[2:], strict=False):
        r = min(radius, math.dist(before, corner) / 2, math.dist(corner, after) / 2)
        enter, leave = _towards(corner, before, r), _towards(corner, after, r)
        path += (
            f" L{enter[0]:.1f},{enter[1]:.1f} Q{corner[0]:.1f},{corner[1]:.1f} {leave[0]:.1f},{leave[1]:.1f}"
        )
    return path + f" L{pts[-1][0]:.1f},{pts[-1][1]:.1f}"


def _towards(
    origin: tuple[float, float], target: tuple[float, float], distance: float
) -> tuple[float, float]:
    length = math.dist(origin, target) or 1
    t = distance / length
    return origin[0] + (target[0] - origin[0]) * t, origin[1] + (target[1] - origin[1]) * t


def _along(points: tuple[tuple[float, float], ...], fraction: float) -> tuple[float, float]:
    """The point at ``fraction`` of the total length of the line."""
    lengths = [math.dist(a, b) for a, b in itertools.pairwise(points)]
    rest = fraction * sum(lengths)
    for (a, b), length in zip(itertools.pairwise(points), lengths, strict=True):
        if rest <= length:
            return _towards(a, b, rest)
        rest -= length
    return points[-1]
