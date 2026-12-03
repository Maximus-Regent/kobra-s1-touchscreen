#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <zlib.h>

enum { PIXELS = 70 * 40, FRAMES = 144, RUNS = 16, MAX_REAL_PIXELS = 128 * 128, REAL_REPEATS = 64 };
extern void hero_display_gather(uint8_t *, const uint8_t *, const uint8_t *, const uint8_t *, unsigned);

static uint8_t gain[PIXELS], uv[PIXELS * 2], face[200 * 120 * 3];
static uint8_t gain_z[PIXELS + 128], uv_z[PIXELS * 2 + 128];
static uint8_t dst[PIXELS * 4], tile[PIXELS * 4], cache[FRAMES][PIXELS * 4];
static uLongf gain_size = sizeof gain_z, uv_size = sizeof uv_z;
static volatile uint8_t observed;

static double ms(void)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return now.tv_sec * 1000. + now.tv_nsec / 1000000.;
}

static int warp(uint8_t *output)
{
    uLongf a = sizeof gain, b = sizeof uv;
    if (uncompress(gain, &a, gain_z, gain_size) != Z_OK || uncompress(uv, &b, uv_z, uv_size) != Z_OK)
        return 0;
    hero_display_gather(output, gain, uv, face, PIXELS);
    return 1;
}

/* Saturating RGB additions in the opaque LVGL ADDITIVE branch. This estimates
 * the blend kernel, without LVGL object and flush overhead under QEMU. */
__attribute__((noinline)) static void opaque_add(uint8_t *base, const uint8_t *src, unsigned pixels)
{
    memset(base, 24, pixels * 4);
    for (unsigned i = 0; i < pixels * 4; i += 4) {
        for (unsigned c = 0; c < 3; c++) {
            unsigned value = base[i + c] + src[i + c];
            base[i + c] = (uint8_t)(value < 255 ? value : 255);
        }
    }
    observed ^= base[pixels];
}

static int compare_double(const void *a, const void *b)
{
    double left = *(const double *)a, right = *(const double *)b;
    return (left > right) - (left < right);
}

/* The little-endian test bundle contains the packed gain and UV from every
 * visible angle and lamp, plus the real 42% BGR face. Read before timing. */
static int bench_real(FILE *file)
{
    static uint8_t gz[MAX_REAL_PIXELS + 4096], uz[MAX_REAL_PIXELS * 2 + 4096];
    static uint8_t g[MAX_REAL_PIXELS], u[MAX_REAL_PIXELS * 2];
    static uint8_t delta[MAX_REAL_PIXELS * 4], base[MAX_REAL_PIXELS * 4];
    double samples[FRAMES], slowest = 0;
    uint32_t largest = 0, slow_frame = 0, slow_variant = 0, count;
    if (fread(&count, sizeof count, 1, file) != 1 || !count || count > FRAMES ||
        fread(face, 1, sizeof face, file) != sizeof face)
        return 1;
    for (uint32_t i = 0; i < count; i++) {
        uint32_t header[5];
        if (fread(header, sizeof header[0], 5, file) != 5)
            return 1;
        uint32_t n = header[2], glen = header[3], ulen = header[4];
        if (!n || n > MAX_REAL_PIXELS || !glen || glen > sizeof gz || !ulen || ulen > sizeof uz ||
            fread(gz, 1, glen, file) != glen || fread(uz, 1, ulen, file) != ulen)
            return 1;
        double start = ms();
        for (unsigned repeat = 0; repeat < REAL_REPEATS; repeat++) {
            uLongf ga = n, ua = n * 2;
            if (uncompress(g, &ga, gz, glen) != Z_OK || ga != n ||
                uncompress(u, &ua, uz, ulen) != Z_OK || ua != n * 2)
                return 1;
            hero_display_gather(delta, g, u, face, n);
            opaque_add(base, delta, n);
        }
        samples[i] = (ms() - start) / REAL_REPEATS;
        if (samples[i] > slowest) {
            slowest = samples[i];
            slow_frame = header[0];
            slow_variant = header[1];
        }
        if (n > largest)
            largest = n;
    }
    if (fgetc(file) != EOF || ferror(file))
        return 1;
    qsort(samples, count, sizeof samples[0], compare_double);
    double median = (samples[count / 2] + samples[(count - 1) / 2]) / 2;
    printf("{\"variants\":%u,\"repeats\":%d,\"max_pixels\":%u,\"median_ms\":%.6f,"
           "\"p95_ms\":%.6f,\"max_ms\":%.6f,\"slowest_frame\":%u,\"slowest_light_on\":%u}\n",
           count, REAL_REPEATS, largest, median, samples[(count * 95 + 99) / 100 - 1],
           slowest, slow_frame, slow_variant);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 3 && !strcmp(argv[1], "--real")) {
        FILE *input = fopen(argv[2], "rb");
        if (!input)
            return 1;
        int result = bench_real(input);
        fclose(input);
        return result;
    }
    unsigned frames = FRAMES;
    if (argc == 2) {
        char *end;
        unsigned long count = strtoul(argv[1], &end, 10);
        if (*end || !count || count > FRAMES)
            return 1;
        frames = (unsigned)count;
    }
    for (unsigned i = 0; i < PIXELS; i++) {
        gain[i] = (uint8_t)(200 - i % 19);
        uv[i * 2] = (uint8_t)((i % 70) * 255 / 69);
        uv[i * 2 + 1] = (uint8_t)((i / 70) * 255 / 39);
    }
    for (unsigned i = 0; i < sizeof face; i++)
        face[i] = (uint8_t)(i % 253);
    if (compress(gain_z, &gain_size, gain, sizeof gain) != Z_OK ||
        compress(uv_z, &uv_size, uv, sizeof uv) != Z_OK)
        return 1;

    double start = ms();
    for (unsigned run = 0; run < RUNS; run++)
        for (unsigned i = 0; i < frames; i++) {
            if (!warp(tile))
                return 1;
            opaque_add(dst, tile, PIXELS);
        }
    double live = (ms() - start) / (RUNS * frames);
    start = ms();
    for (unsigned run = 0; run < RUNS; run++)
        for (unsigned i = 0; i < frames; i++)
            if (!warp(cache[i]))
                return 1;
    double prewarp = (ms() - start) / RUNS;
    start = ms();
    for (unsigned run = 0; run < RUNS; run++)
        for (unsigned i = 0; i < frames; i++)
            opaque_add(dst, cache[i], PIXELS);
    double cached = (ms() - start) / (RUNS * frames);
    printf("{\"pixels\":%d,\"prewarp_tiles\":%u,\"live_ms\":%.6f,\"prewarp_ms\":%.6f,"
           "\"cached_blend_ms\":%.6f,\"tile_cache_bytes\":%zu}\n",
           PIXELS, frames, live, prewarp, cached, frames * sizeof cache[0]);
    return 0;
}
