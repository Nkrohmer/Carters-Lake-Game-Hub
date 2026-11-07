"""Soft water-glass backdrop and matching expand/shrink navigation."""

from math import cos, sin, pi, copysign
from kivy.clock import Clock
from kivy.graphics import Color, Mesh, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.screenmanager import ShaderTransition
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout


def bubble_outline(x, y, width, height, phase, count=128, energy=0):
    """A rounded, inflated outline; only its edge moves, never the content."""
    inset = dp(28)
    rx = max(1, width / 2 - inset)
    ry = max(1, height / 2 - inset)
    cx, cy = x + width / 2, y + height / 2
    amplitude = min(dp(20 + 6 * energy), rx * .065, ry * .065)
    points = []
    for index in range(count):
        angle = 2 * pi * index / count
        c, s = cos(angle), sin(angle)
        # The superellipse keeps broad readable space, with generous curved corners.
        px = copysign(abs(c) ** (1 / 3), c)
        py = copysign(abs(s) ** (1 / 3), s)
        wave = amplitude * (.65 * sin(3 * angle + phase) + .35 * sin(5 * angle - phase * .7))
        points.append((cx + rx * px + c * wave, cy + ry * py + s * wave))
    return points


class BubbleBackdrop(Widget):
    """One unified translucent bubble behind the stationary game interface."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.phase = 0
        self.energy = 0
        self._event = None
        with self.canvas:
            self.glow_color = Color(.35, .75, .78, .055)
            self.glow = Mesh(mode='triangle_fan')
            self.fill_color = Color(.035, .13, .18, .52)
            self.fill = Mesh(mode='triangle_fan')
            self.edge_color = Color(.66, .91, .92, .26)
            self.edge = Line(width=dp(1.2), close=True)
            self.inner_color = Color(.85, 1, 1, .07)
            self.inner_edge = Line(width=dp(.8), close=True)
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *args):
        points = bubble_outline(self.x, self.y, self.width, self.height, self.phase, energy=self.energy)
        cx, cy = self.center

        def mesh_values(scale):
            vertices = [cx, cy, .5, .5]
            for px, py in points + points[:1]:
                vertices.extend((cx + (px - cx) * scale, cy + (py - cy) * scale, 0, 0))
            return vertices

        indices = list(range(len(points) + 2))
        self.glow.vertices = mesh_values(1.012)
        self.glow.indices = indices
        self.fill.vertices = mesh_values(1)
        self.fill.indices = indices
        self.edge.points = [value for point in points for value in point]
        self.inner_edge.points = [value for px, py in points
                                 for value in (cx + (px - cx) * .991, cy + (py - cy) * .991)]

    def advance(self, dt):
        self.phase = (self.phase + dt * 1.4) % (20 * pi)
        self.energy = max(0, self.energy - dt * .8)
        self.redraw()

    def kick(self):
        self.energy = 1

    def start(self):
        if self._event is None:
            self._event = Clock.schedule_interval(self.advance, 1 / 60)

    def stop(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None


def bubble_content_padding(width, height):
    """Keep the entire content rectangle inside the curved edge, even at a wobble peak."""
    rx = max(1, width / 2 - dp(28))
    ry = max(1, height / 2 - dp(28))
    movement = min(dp(26), rx * .065, ry * .065)
    safe_x = max(1, .88 * (rx - movement - dp(4)))
    safe_y = max(1, .88 * (ry - movement - dp(4)))
    return (width / 2 - safe_x, height / 2 - safe_y)


class BubblePanel(BoxLayout):
    """A moving glass edge attached to a layout whose children stay still."""

    def __init__(self, phase=0, **kwargs):
        super().__init__(**kwargs)
        self.bubble = BubbleBackdrop()
        self.bubble.phase = phase
        # Draw behind this panel, rather than behind the entire screen.
        # The decorative Widget is not a child and never takes space or touches.
        self.canvas.before.add(self.bubble.canvas)
        self.bind(pos=self.align_bubble, size=self.align_bubble)
        self.align_bubble()

    def align_bubble(self, *args):
        self.bubble.pos = self.pos
        self.bubble.size = self.size
        self.padding = bubble_content_padding(self.width, self.height)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.bubble.kick()
        # Let Play, Back, scrolling, and every other child still receive the touch.
        return super().on_touch_down(touch)

    def start(self):
        self.bubble.start()

    def stop(self):
        self.bubble.stop()


class WaterHeader(BoxLayout):
    """Animated water and floating bubbles behind Home's stationary heading."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.phase = 0
        self.float_phase = 0
        self._event = None
        self.pulse_age = 2
        self.pulse_origin = (0, 0)
        with self.canvas.before:
            Color(.025, .18, .24, .90)
            self.base = RoundedRectangle(radius=[dp(30)])
            Color(.12, .62, .69, .18)
            self.wave = Mesh(mode='triangle_fan')
            self.floating = []
            for index in range(8):
                Color(.65, .94, .96, .24)
                self.floating.append(Line(circle=(0, 0, 0), width=dp(1.2)))
            self.pulse_color = Color(.75, 1, 1, 0)
            self.pulse = Line(circle=(0, 0, 0), width=dp(2))
        self.bind(pos=self.draw_water, size=self.draw_water)
        self.draw_water()

    def draw_water(self, *args):
        self.base.pos = self.pos
        self.base.size = self.size
        # A low wave leaves the heading clear and avoids moving its text.
        vertices = [self.x + dp(22), self.y + dp(12), 0, 0]
        for index in range(33):
            fraction = index / 32
            x = self.x + dp(22) + (self.width - dp(44)) * fraction
            y = self.y + self.height * (.18 + .035 * sin(fraction * 2 * pi + self.phase))
            vertices.extend((x, y, 0, 0))
        vertices.extend((self.right - dp(22), self.y + dp(12), 0, 0))
        self.wave.vertices = vertices
        self.wave.indices = list(range(len(vertices) // 4))
        for index, circle in enumerate(self.floating):
            fraction = (self.float_phase + index / 8) % 1
            # Keep most decorative bubbles near the sides, away from the title.
            side = .08 + .025 * sin(self.phase + index) if index % 2 else .92 + .025 * sin(self.phase + index)
            x = self.x + self.width * side
            y = self.y + dp(16) + fraction * max(0, self.height - dp(32))
            circle.circle = (x, y, dp(3 + index % 4))
        self.pulse_color.a = max(0, 1 - self.pulse_age) * .5
        self.pulse.circle = (*self.pulse_origin, min(1, max(0, self.pulse_age)) * dp(36))

    def tick(self, dt):
        self.phase = (self.phase + dt * .9) % (2 * pi)
        self.float_phase = (self.float_phase + dt * .9 * .045) % 1
        self.pulse_age += dt
        self.draw_water()

    def on_touch_down(self, touch):
        return super().on_touch_down(touch)

    def start(self):
        if self._event is None:
            self._event = Clock.schedule_interval(self.tick, 1 / 60)

    def stop(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None


class BubbleZoomTransition(ShaderTransition):
    """The same scale-and-fade effect played forward or backward."""

    def __init__(self, reverse=False, **kwargs):
        kwargs.setdefault('duration', .48)
        # Both paths have exact endpoints to avoid a final-frame jump.
        if reverse:
            scale = 'mix(1.0, 0.84, progress)'
            front = 'texture2D(tex_out, clamp(sample_point, 0.0, 1.0))'
            back = 'texture2D(tex_in, tex_coord0.st)'
            alpha = '(1.0 - progress) * inside'
        else:
            scale = 'mix(0.84, 1.0, progress)'
            front = 'texture2D(tex_in, clamp(sample_point, 0.0, 1.0))'
            back = 'texture2D(tex_out, tex_coord0.st)'
            alpha = 'progress * inside'
        shader = '''$HEADER$
uniform float t;
uniform sampler2D tex_in;
uniform sampler2D tex_out;
void main(void) {
    float progress = smoothstep(0.0, 1.0, t);
    float scale = SCALE;
    vec2 sample_point = (tex_coord0.st - vec2(0.5)) / scale + vec2(0.5);
    float inside = step(0.0, sample_point.x) * step(sample_point.x, 1.0)
                 * step(0.0, sample_point.y) * step(sample_point.y, 1.0);
    gl_FragColor = mix(BACK, FRONT, ALPHA);
}
'''
        kwargs['fs'] = shader.replace('SCALE', scale).replace('BACK', back).replace('FRONT', front).replace('ALPHA', alpha)
        super().__init__(**kwargs)

...