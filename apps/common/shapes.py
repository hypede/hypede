"""Индикатор загрузки HypeDE."""

import math

SHAPES = [(12, 0.055), (4, 0.22), (8, 0.09), (6, 0.13)]
PALETTES = {
    "light": [(11, 87, 208), (30, 142, 62), (249, 171, 0), (238, 103, 92)],
    "dark": [(124, 172, 248), (109, 213, 140), (253, 214, 99), (242, 139, 130)],
}
STEP = 900
TURN = 5000
POINTS = 96


def frame(size: float, ms: float, palette: str = "light", turn: float = TURN):
    """Точки контура и цвет (r, g, b 0–255) фигуры в момент ms."""
    colors = PALETTES[palette]
    phase = ms / STEP
    i = int(phase) % len(SHAPES)
    j = (i + 1) % len(SHAPES)
    x = min(1.0, max(0.0, (phase % 1 - 0.33) / 0.67))
    f = x * x * (3 - 2 * x)
    (n1, a1), (n2, a2) = SHAPES[i], SHAPES[j]
    rot = ms / turn * 2 * math.pi
    c = size / 2
    points = []
    for k in range(POINTS):
        t = k / POINTS * 2 * math.pi
        r = ((1 + a1 * math.cos(n1 * t)) / (1 + a1) * (1 - f) + (1 + a2 * math.cos(n2 * t)) / (1 + a2) * f) * c
        points.append((c + r * math.sin(t + rot), c - r * math.cos(t + rot)))
    color = tuple(round(a + (b - a) * f) for a, b in zip(colors[i], colors[j]))
    return points, color


try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gtk
    import cairo  # noqa: F401  — без него PyGObject не передаст cairo.Context в draw_func
except (ImportError, ValueError):
    Gtk = None

if Gtk:
    class ShapeLoader(Gtk.DrawingArea):
        """Замена Adw.Spinner."""

        def __init__(self, size: int = 48, **kwargs):
            super().__init__(content_width=size, content_height=size, **kwargs)
            self._tick = 0
            self._start = None
            self.set_draw_func(self._draw)
            self.connect("map", self._on_map)
            self.connect("unmap", self._on_unmap)

        def _on_map(self, *_args):
            if Gtk.Settings.get_default().props.gtk_enable_animations:
                self._tick = self.add_tick_callback(lambda *_: self.queue_draw() or True)

        def _on_unmap(self, *_args):
            if self._tick:
                self.remove_tick_callback(self._tick)
            self._tick = 0

        def _draw(self, _area, cr, width, height):
            clock = self.get_frame_clock()
            now = clock.get_frame_time() / 1000 if clock else 0
            self._start = now if self._start is None else self._start
            dark = Adw.StyleManager.get_default().get_dark()
            size = min(width, height)
            cr.translate((width - size) / 2, (height - size) / 2)
            points, (r, g, b) = frame(size, now - self._start, "dark" if dark else "light")
            cr.move_to(*points[0])
            for point in points[1:]:
                cr.line_to(*point)
            cr.close_path()
            cr.set_source_rgb(r / 255, g / 255, b / 255)
            cr.fill()
