#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { HEIGHT = 480, STRIDE = 800 * 4, CONTENT = 696 * 4, SIZE = STRIDE * HEIGHT };
static uint8_t old[SIZE], incoming[SIZE], page[3][SIZE], dirty[HEIGHT];
typedef unsigned (*dirty_fn)(const uint8_t *, const uint8_t *, unsigned, uint8_t *);
typedef void (*paint_fn)(uint8_t *, const uint8_t *, const uint8_t *, unsigned,
                         unsigned, unsigned, unsigned, unsigned, const uint8_t *);

static int fade_matches(const uint8_t *pixels, unsigned width, unsigned alpha)
{
    for (unsigned i = 0; i < SIZE; ++i) {
        const unsigned x = i % STRIDE;
        unsigned expected = incoming[i];
        if (x < width * 4)
            expected = (old[i] * (256 - alpha) + incoming[i] * alpha + 128) >> 8;
        if (pixels[i] != expected)
            return 0;
    }
    return 1;
}

static int slide_matches(const uint8_t *pixels, unsigned width, unsigned shift, unsigned reverse)
{
    const unsigned moved = shift * 4;
    const unsigned bytes = width * 4;
    const unsigned rest = bytes - moved;
    for (unsigned i = 0; i < SIZE; ++i) {
        const unsigned x = i % STRIDE;
        unsigned expected = incoming[i];
        if (x < bytes) {
            if (reverse)
                expected = x < rest ? old[i + moved] : incoming[i - rest];
            else
                expected = x < moved ? incoming[i + rest] : old[i - moved];
        }
        if (pixels[i] != expected)
            return 0;
    }
    return 1;
}

int main(int argc, char **argv)
{
    if (argc != 2)
        return 1;
    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!library) {
        fprintf(stderr, "%s\n", dlerror());
        return 2;
    }
    dirty_fn classify = (dirty_fn)dlsym(library, "fx_dirty_rows");
    paint_fn paint = (paint_fn)dlsym(library, "fx_paint");
    if (!classify || !paint)
        return 3;
    for (unsigned i = 0; i < SIZE; ++i) {
        old[i] = (i * 3) % 251;
        incoming[i] = (i / STRIDE % 3 == 0 || i % STRIDE >= CONTENT) ? old[i] ^ 0xff : old[i];
    }
    for (unsigned width = 696; width <= 800; width += 104) {
        if (classify(old, incoming, width, dirty) != (width == 696 ? 160 : HEIGHT))
            return 4;
        memset(page, 0x55, sizeof(page));
        for (unsigned i = 0; i < 17; ++i) {
            const unsigned alpha = 16 * i;
            paint(page[i % 3], old, incoming, width, 1, alpha, 0, i < 3, dirty);
            if (!fade_matches(page[i % 3], width, alpha))
                return 5;
        }
#ifdef CHECK_PRIME
        paint(page[0], old, incoming, width, 1, 32, 0, 1, NULL);
        if (!fade_matches(page[0], width, 32))
            return 7;
#endif
        for (unsigned reverse = 0; reverse < 2; ++reverse) {
            for (unsigned i = 0; i <= 4; ++i) {
                unsigned shift = width * i / 4;
                paint(page[i % 3], old, incoming, width, 0, shift, reverse, i < 3, NULL);
                if (!slide_matches(page[i % 3], width, shift, reverse))
                    return 6;
            }
        }
    }
    dlclose(library);
    puts("ARM NEON passed both widths, both slide directions, three-page reuse and sparse-row fade");
    return 0;
}
