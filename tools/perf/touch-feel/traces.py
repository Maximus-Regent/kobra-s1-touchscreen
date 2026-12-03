"""Seeded, modeled single-finger contacts. No samples were recorded from a person."""
from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class Trace:
    name: str
    page: int
    kind: str
    target: int
    samples: list
    release_ms: int


def traces(seed=0, period_ms=10):
    rng = Random(seed)

    def make(name, page, kind, target, dx, dy, moving_ms, dwell_ms=20, curve=lambda t: t):
        samples = [(0, 208, 196)]
        t = 0
        # Add correlated drift, quantization, and irregular reporting to each contact.
        nx = ny = 0.0
        while t < moving_ms:
            t = min(moving_ms, t + period_ms + rng.randint(-2, 2))
            nx = .55 * nx + rng.gauss(0, .85)
            ny = .55 * ny + rng.gauss(0, .85)
            p = curve(t / moving_ms)
            samples.append((t, 208 + round(dx * p + nx), 196 + round(dy * p + ny)))
        return Trace(name, page, kind, target, samples, moving_ms + dwell_ms)

    return [
        make('stationary tap', 0, 'tap', 0, 0, 0, 96),
        make('short drag in tile', 0, 'drag', 0, 17, 0, 125),
        make('drag returns into tap slop', 0, 'drag', 0, 27, 3, 156,
             curve=lambda t: 1 - abs(2 * t - 1)),
        make('short diagonal drag', 0, 'drag', 0, -45, 33, 100),
        make('slow forward page', 0, 'drag', 1, -65, 3, 260),
        make('slow backward page', 1, 'drag', 0, 65, 2, 260),
        make('short forward fling', 0, 'fling', 1, -44, 1, 54, dwell_ms=8,
             curve=lambda t: t ** 1.5),
        make('short backward fling', 1, 'fling', 0, 44, 1, 54, dwell_ms=8,
             curve=lambda t: t ** 1.5),
        make('flick then pause', 0, 'drag', 0, -43, 1, 55, dwell_ms=90),
        make('first edge pull', 0, 'fling', 0, 82, 1, 56),
        make('last edge pull', 1, 'fling', 1, -82, 1, 56),
    ]
