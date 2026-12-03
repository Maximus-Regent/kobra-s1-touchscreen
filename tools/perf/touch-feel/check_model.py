"""Assert gesture and page outcomes across modeled report intervals and noise."""
from math import hypot

from touch_gesture import Contact
from traces import traces


def page_after(page, delta):
    return max(0, min(1, page + delta))


def check_model():
    total = 0
    max_tap_drift = 0.0
    short_fling_speeds = []
    for period in (8, 10, 13):
        for seed in range(40):
            for trace in traces(seed, period):
                _, x, y = trace.samples[0]
                contact = Contact(x, y, 0, 'files')
                for ms, x, y in trace.samples[1:]:
                    contact.move(x, y, ms * 1000)
                    if trace.kind == 'tap':
                        max_tap_drift = max(max_tap_drift, hypot(x - contact.x0, y - contact.y0))
                kind, delta, _ = contact.release(trace.release_ms * 1000)
                assert (kind, page_after(trace.page, delta)) == (trace.kind, trace.target), (
                    period, seed, trace.name, kind, delta, contact.velocity(trace.release_ms * 1000))
                total += 1
                if trace.name.startswith('short ') and kind == 'fling':
                    short_fling_speeds.append(abs(contact.velocity(trace.release_ms * 1000)[0]))
    print(f'{total} modeled gesture and page outcomes passed')
    print(f'Modeled tap drift ≤{max_tap_drift:.2f} px. Short fling fits '
          f'{min(short_fling_speeds):.0f}–{max(short_fling_speeds):.0f} px/s.')


if __name__ == '__main__':
    check_model()
