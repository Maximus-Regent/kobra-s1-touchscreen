#ifndef FX60_H
#define FX60_H

#include <stdint.h>

#define FX_WIDTH 800
#define FX_HEIGHT 480
#define FX_STRIDE (FX_WIDTH * 4)
#define FX_BYTES (FX_STRIDE * FX_HEIGHT)
#define FX_MAX_FRAMES 32
enum { FX_SLIDE, FX_FADE };
enum { FX_CANCELED = 2, FX_EXPIRED = 4 };

typedef struct fx60 fx60;

typedef struct {
    uint64_t due, wake, vblank, start, end, cpu;
    uint32_t slot, target_sequence, sequence, value, flags, fb_id;
} fx_frame;

typedef struct {
    uint64_t start, end, cpu;
    uint32_t count, slots, front, error, origin_sequence, dirty_rows;
    fx_frame frame[FX_MAX_FRAMES];
} fx_trace;

typedef struct {
    const uint8_t *old, *next;
    uint8_t *page[2];
    uint32_t id[2], crtc, back, period_ns, dirty_only;
    int fd;
} fx_scanout;

fx60 *fx_create(void);
void fx_close(fx60 *fx);
void fx_reset(fx60 *fx);
void fx_cancel(fx60 *fx);
void fx_run(fx60 *fx, const fx_scanout *display, unsigned effect, unsigned content, unsigned reverse,
            unsigned bursts, fx_trace *trace);
void fx_bandwidth(uint8_t *dst, const uint8_t *src, unsigned bursts, unsigned repeats,
                  uint64_t *wall, uint64_t *cpu);
void fx_slide_row(uint8_t *out, const uint8_t *a, const uint8_t *b,
                  unsigned width, unsigned shift, unsigned reverse, unsigned bursts);
void fx_fade_row(uint8_t *out, const uint8_t *a, const uint8_t *b, unsigned bytes, unsigned alpha);

#endif
