#define _GNU_SOURCE
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/fb.h>
#include <net/if.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "boot-layout.h"

enum {
    WIDTH = 800, HEIGHT = 480, STRIDE = WIDTH * 4, SCREEN_BYTES = STRIDE * HEIGHT,
    HERO_BYTES = HERO_WIDTH * HERO_HEIGHT * 4,
    STATUS_WIDTH = 344, STATUS_HEIGHT = 128, STATUS_BYTES = STATUS_WIDTH * STATUS_HEIGHT * 4,
    ICON_SIZE = 24, ICON_BYTES = ICON_SIZE * ICON_SIZE * 4, PHASES = 16,
    GLYPH_SIZE = 24, GLYPH_BYTES = 1 + GLYPH_SIZE * GLYPH_SIZE * 4, GLYPHS = 96,
    SSID_WIDTH = 280, SSID_MAX = 32, MAX_FRAMES = 360, DIGEST = 64
};
enum stage {STARTING, CONNECTING, CONNECTED, OFFLINE, LOADING, STAGE_COUNT, HANDOFF = STAGE_COUNT};

static const char *const stage_names[] = {
    "starting", "connecting", "connected", "offline", "loading", "handoff",
};
static const uint64_t frame_ns = BOOT_FRAME_NS;
static const uint64_t poll_ns = 62500000;
static volatile sig_atomic_t stopping;

struct request {
    enum stage stage;
    char ssid[SSID_MAX + 1];
};

struct rectangle { unsigned x, y, width, height; };

struct assets {
    unsigned count, full;
    struct rectangle damage;
    char pack[DIGEST + 1];
    char digest[MAX_FRAMES][DIGEST + 1];
    uint8_t *hero, *status, *pulse, *font, *splash;
};

static void stop(int signal_number)
{
    (void)signal_number;
    stopping = 1;
}

static uint64_t clock_ns(clockid_t clock)
{
    struct timespec t;
    if (clock_gettime(clock, &t) != 0)
        return 0;
    return (uint64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

static bool hex_digest(const char *digest)
{
    return strlen(digest) == DIGEST && strspn(digest, "0123456789abcdef") == DIGEST;
}

static uint8_t *map_asset(const char *directory, const char *name, size_t size)
{
    char path[PATH_MAX];
    if (snprintf(path, sizeof path, "%s/%s", directory, name) >= (int)sizeof path)
        return NULL;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return NULL;
    struct stat st;
    void *result = MAP_FAILED;
    if (fstat(fd, &st) == 0 && S_ISREG(st.st_mode) && st.st_size == (off_t)size)
        result = mmap(NULL, size, PROT_READ, MAP_PRIVATE, fd, 0);
    close(fd);
    return result == MAP_FAILED ? NULL : result;
}

static bool load_assets(struct assets *a, const char *directory)
{
    char path[PATH_MAX];
    if (snprintf(path, sizeof path, "%s/hero.index", directory) >= (int)sizeof path)
        return false;
    FILE *file = fopen(path, "r");
    if (!file)
        return false;
    bool valid = fscanf(file, "v1 %u %u %64s", &a->count, &a->full, a->pack) == 3
        && a->count >= 2 && a->count <= MAX_FRAMES && a->full <= 1
        && (strcmp(a->pack, "-") == 0 || hex_digest(a->pack));
    for (unsigned i = 0; valid && i < a->count; ++i)
        valid = fscanf(file, "%64s", a->digest[i]) == 1 && hex_digest(a->digest[i]);
    fclose(file);
    if (!valid)
        return false;
    // Loose development bundles can fall back to the complete hero rectangle.
    a->damage = (struct rectangle){0, 0, HERO_WIDTH, HERO_HEIGHT};
    if (snprintf(path, sizeof path, "%s/hero.damage", directory) >= (int)sizeof path)
        return false;
    file = fopen(path, "r");
    if (file) {
        struct rectangle *r = &a->damage;
        valid = fscanf(file, "v1 %u %u %u %u", &r->x, &r->y, &r->width, &r->height) == 4
            && r->x < HERO_WIDTH && r->y < HERO_HEIGHT && r->width && r->height
            && r->width <= HERO_WIDTH - r->x && r->height <= HERO_HEIGHT - r->y;
        fclose(file);
        if (!valid)
            return false;
    }
    a->hero = map_asset(directory, "hero.raw", a->count * HERO_BYTES);
    a->status = map_asset(directory, "status.raw", STAGE_COUNT * STATUS_BYTES);
    a->pulse = map_asset(directory, "pulse.raw", PHASES * ICON_BYTES);
    a->font = map_asset(directory, "ssid.raw", GLYPHS * GLYPH_BYTES);
    a->splash = map_asset(directory, "startup.raw", SCREEN_BYTES);
    if (!a->hero || !a->status || !a->pulse || !a->font || !a->splash)
        return false;
    for (unsigned i = 0; i < GLYPHS; ++i)
        if (a->font[i * GLYPH_BYTES] > GLYPH_SIZE)
            return false;
    return true;
}

struct framebuffer {
    int fd, clock_fd;
    uint8_t *pixels;
    size_t length;
    struct fb_var_screeninfo mode;
    unsigned pages, front;
    bool test;
};

static bool map_fb(struct framebuffer *fb)
{
    const char *path = "/dev/fb0";
#ifdef BOOT_TEST
    const char *fixture = getenv("BOOT_TEST_FB");
    if (fixture) {
        path = fixture;
        fb->test = true;
    }
#endif
    fb->fd = open(path, O_RDWR | O_CLOEXEC);
    if (fb->fd < 0)
        return false;
    struct fb_fix_screeninfo fix;
    struct fb_var_screeninfo *var = &fb->mode;
    bool valid = ioctl(fb->fd, FBIOGET_FSCREENINFO, &fix) == 0
        && ioctl(fb->fd, FBIOGET_VSCREENINFO, var) == 0
        && fix.type == FB_TYPE_PACKED_PIXELS && fix.visual == FB_VISUAL_TRUECOLOR
        && fix.line_length == STRIDE && fix.smem_len >= SCREEN_BYTES
        && var->xres == WIDTH && var->yres == HEIGHT
        && var->xres_virtual == WIDTH && var->yres_virtual >= HEIGHT
        && !var->xoffset && !var->yoffset && !var->nonstd && !var->grayscale
        && var->bits_per_pixel == 32
        && var->red.offset == 16 && var->green.offset == 8 && var->blue.offset == 0
        && var->red.length == 8 && var->green.length == 8 && var->blue.length == 8
        && !var->red.msb_right && !var->green.msb_right && !var->blue.msb_right;
    fb->pages = valid && var->yres_virtual >= 2 * HEIGHT && fix.smem_len >= 2 * SCREEN_BYTES
        && fix.ypanstep && HEIGHT % fix.ypanstep == 0 ? 2 : 1;
#ifdef BOOT_TEST
    if (fb->test) {
        struct stat st;
        valid = fstat(fb->fd, &st) == 0 && S_ISREG(st.st_mode)
            && (st.st_size == SCREEN_BYTES || st.st_size == 2 * SCREEN_BYTES);
        if (valid)
            fb->pages = (unsigned)(st.st_size / SCREEN_BYTES);
    }
#endif
    fb->length = fb->pages * SCREEN_BYTES;
    fb->pixels = valid ? mmap(NULL, fb->length, PROT_READ | PROT_WRITE, MAP_SHARED, fb->fd, 0)
                       : MAP_FAILED;
    if (fb->pixels != MAP_FAILED) {
        if (fb->pages == 1 && !fb->test) {
            // Timestamp query only, under stage.lock. This never changes DRM state.
            fb->clock_fd = open("/dev/dri/card0", O_RDONLY | O_CLOEXEC);
        }
        return true;
    }
    close(fb->fd);
    return false;
}

static bool vsync(const struct framebuffer *fb)
{
#ifdef BOOT_TEST
    if (fb->test)
        return getenv("BOOT_TEST_NO_VSYNC") == NULL;
#endif
    uint32_t crtc = 0;
    return ioctl(fb->fd, FBIO_WAITFORVSYNC, &crtc) == 0;
}

static bool pan(struct framebuffer *fb, unsigned page)
{
    struct fb_var_screeninfo mode = fb->mode;
    mode.yoffset = page * HEIGHT;
    mode.activate = FB_ACTIVATE_VBL;
#ifdef BOOT_TEST
    if (!fb->test)
#endif
    {
        if (ioctl(fb->fd, FBIOPAN_DISPLAY, &mode) != 0)
            return false;
    }
    fb->front = page;
    return true;
}

static void blit(uint8_t *fb, unsigned x, unsigned y, unsigned width, unsigned height,
                 const uint8_t *pixels, unsigned source_width)
{
    // Coordinates are logical. The source and each row are in panel scanout order.
    uint8_t *row = fb + (HEIGHT - y - height) * STRIDE + (WIDTH - x - width) * 4;
    for (unsigned i = 0; i < height; ++i)
        memcpy(row + i * STRIDE, pixels + i * source_width * 4, width * 4);
}

static void discard(const uint8_t *address, size_t size, size_t page)
{
    uintptr_t first = (uintptr_t)address & ~(page - 1);
    madvise((void *)first, (uintptr_t)address + size - first, MADV_DONTNEED);
}

static struct request read_request(const char *path, struct request previous)
{
    char text[96];
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0)
        return previous;
    ssize_t n = read(fd, text, sizeof text - 1);
    close(fd);
    if (n <= 0)
        return previous;
    text[n] = 0;
    char *ssid = strchr(text, '\n');
    if (ssid)
        *ssid++ = 0;
    for (unsigned i = 0; i <= HANDOFF; ++i) {
        if (strcmp(text, stage_names[i]) != 0)
            continue;
        struct request request = {.stage = i};
        if (i == CONNECTING && ssid) {
            size_t length = strcspn(ssid, "\n");
            if (length <= SSID_MAX && strspn(ssid,
                " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~")
                == length)
                memcpy(request.ssid, ssid, length);
        }
        return request;
    }
    return previous;
}

static void draw_ssid(uint8_t *fb, const uint8_t *font, const char *ssid)
{
    unsigned width = 0;
    for (const char *p = ssid; *p; ++p)
        width += font[(*p - ' ') * GLYPH_BYTES];
    unsigned x = 488;
    const uint8_t *ellipsis = font + (GLYPHS - 1) * GLYPH_BYTES;
    const unsigned limit = 488 + SSID_WIDTH - (width > SSID_WIDTH ? *ellipsis : 0);
    for (; *ssid; ++ssid) {
        const uint8_t *glyph = font + (*ssid - ' ') * GLYPH_BYTES;
        if (x + *glyph > limit) {
            blit(fb, x, 232, *ellipsis, GLYPH_SIZE,
                 ellipsis + 1 + (GLYPH_SIZE - *ellipsis) * 4, GLYPH_SIZE);
            break;
        }
        blit(fb, x, 232, *glyph, GLYPH_SIZE,
             glyph + 1 + (GLYPH_SIZE - *glyph) * 4, GLYPH_SIZE);
        x += *glyph;
    }
}

static void publish_handoff(const char *path, const struct assets *a, unsigned frame, uint64_t at)
{
    char next[PATH_MAX];
    if (snprintf(next, sizeof next, "%s.next", path) >= (int)sizeof next)
        return;
    int fd = open(next, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0)
        return;
    bool written = dprintf(fd, "v1 %u %" PRIu64 " %s %s\n", frame, at,
                           a->pack, a->digest[frame]) > 0;
    if (close(fd) == 0 && written && rename(next, path) == 0)
        return;
    unlink(next);
}

static bool save_status(const char *handoff, const uint8_t *fb)
{
    char path[PATH_MAX], next[PATH_MAX];
    if (snprintf(path, sizeof path, "%s.status", handoff) >= (int)sizeof path ||
        snprintf(next, sizeof next, "%s.next", path) >= (int)sizeof next)
        return false;
    FILE *file = fopen(next, "wb");
    if (!file)
        return false;
    uint32_t row[STATUS_WIDTH];
    bool complete = true;
    for (unsigned y = 0; y < STATUS_HEIGHT && complete; ++y) {
        const uint32_t *source = (const uint32_t *)(fb + (HEIGHT - 1 - 176 - y) * STRIDE);
        for (unsigned x = 0; x < STATUS_WIDTH; ++x)
            row[x] = source[WIDTH - 1 - 440 - x];
        complete = fwrite(row, sizeof row, 1, file) == 1;
    }
    if (fclose(file) == 0 && complete && rename(next, path) == 0)
        return true;
    unlink(next);
    return false;
}

static void log_first_frame(void)
{
    char uptime[32];
    FILE *source = fopen("/proc/uptime", "r");
    if (!source)
        return;
    const bool read_uptime = fscanf(source, "%31s", uptime) == 1;
    fclose(source);
    if (read_uptime) {
        printf("[startup uptime=%s] boot player first frame written\n", uptime);
        fflush(stdout);
    }
}

static void warm(const uint8_t *data, size_t size, size_t page)
{
    const volatile uint8_t *source = data;
    for (size_t offset = 0; offset < size; offset += page)
        (void)source[offset];
    (void)source[size - 1];
}

struct scene {
    enum stage stage;
    unsigned frame, pulse;
    char ssid[SSID_MAX + 1];
    bool initialized;
};

enum { TRACE_ROWS = 8 };
struct timings {
    uint64_t vsync, done;
    unsigned count;
    uint64_t rows[(HERO_HEIGHT + TRACE_ROWS - 1) / TRACE_ROWS];
};

static void hero_blit(uint8_t *fb, const struct assets *a, unsigned frame, struct timings *timings)
{
    struct rectangle r = a->damage;
    // Row zero in this mapping is the first line sent by the CRTC. The
    // mechanical rotation is already baked into the source and destination.
    uint8_t *dest = fb + (HEIGHT - HERO_Y - HERO_HEIGHT + r.y) * STRIDE
        + (WIDTH - HERO_X - HERO_WIDTH + r.x) * 4;
    const uint8_t *source = a->hero + frame * HERO_BYTES + (r.y * HERO_WIDTH + r.x) * 4;
    for (unsigned row = 0; row < r.height; ++row) {
        memcpy(dest + row * STRIDE, source + row * HERO_WIDTH * 4, r.width * 4);
        if ((row + 1) % TRACE_ROWS == 0 || row + 1 == r.height) {
#if defined(__arm__)
            // Drain write-combined stores before the scan head reaches this band.
            __asm__ volatile("dsb st" ::: "memory");
#endif
            if (timings)
                timings->rows[timings->count++] = clock_ns(CLOCK_MONOTONIC);
        }
    }
}

static void paint(uint8_t *pixels, const struct assets *a, struct scene *back,
                  const struct scene *want, struct timings *timings)
{
    if (!back->initialized)
        memcpy(pixels, a->splash, SCREEN_BYTES);
    if (back->frame != want->frame)
        hero_blit(pixels, a, want->frame, timings);
    if (back->stage != want->stage || strcmp(back->ssid, want->ssid) != 0) {
        blit(pixels, 440, 176, STATUS_WIDTH, STATUS_HEIGHT,
             a->status + want->stage * STATUS_BYTES, STATUS_WIDTH);
        draw_ssid(pixels, a->font, want->ssid);
    }
    if ((want->stage == CONNECTING || want->stage == OFFLINE) &&
        (back->stage != want->stage || back->pulse != want->pulse ||
         strcmp(back->ssid, want->ssid) != 0))
        blit(pixels, 456, 200, ICON_SIZE, ICON_SIZE, a->pulse + want->pulse * ICON_BYTES, ICON_SIZE);
    *back = *want;
}

static uint64_t scan_timestamp(const struct framebuffer *fb)
{
#ifdef BOOT_TEST
    if (fb->test)
        return clock_ns(CLOCK_MONOTONIC);
#endif
    // DRM_IOCTL_WAIT_VBLANK, RELATIVE 0, returns the last vblank timestamp.
    // FBIO_WAITFORVSYNC above is the actual wait. This query never submits a flip.
    union {
        struct { uint32_t type, sequence; unsigned long signal; } request;
        struct { uint32_t type, sequence; long seconds, microseconds; } reply;
    } query = {.request = {1, 0, 0}};
    if (fb->clock_fd < 0 || ioctl(fb->clock_fd, _IOWR('d', 0x3a, query), &query) != 0)
        return 0;
    return (uint64_t)query.reply.seconds * 1000000000
        + (uint64_t)query.reply.microseconds * 1000;
}

static bool present(struct framebuffer *fb, const struct assets *a, struct scene states[2],
                    const struct scene *want, size_t page_size, struct timings *timings)
{
    unsigned index = fb->pages == 2 ? 1 - fb->front : 0;
    uint8_t *target = fb->pixels + index * SCREEN_BYTES;
    struct scene *back = &states[index];
    if (!back->initialized)
        warm(a->splash, SCREEN_BYTES, page_size);
    if (back->frame != want->frame)
        warm(a->hero + want->frame * HERO_BYTES, HERO_BYTES, page_size);
    if (back->stage != want->stage || strcmp(back->ssid, want->ssid) != 0)
        warm(a->status + want->stage * STATUS_BYTES, STATUS_BYTES, page_size);
    if (fb->pages == 2)
        paint(target, a, back, want, NULL);
    if (!vsync(fb))
        return false;
    if (fb->pages == 2)
        return pan(fb, index) && vsync(fb);
    uint64_t stamp = scan_timestamp(fb);
    if (timings)
        timings->vsync = stamp;
    if (back->initialized) {
        uint64_t now = clock_ns(CLOCK_MONOTONIC);
        // The Kobra's 820-clock row takes 26.24 us. Reserve margin for
        // the first stores, using an active-row-zero origin conservatively.
        uint64_t window = (uint64_t)(HEIGHT - HERO_Y - HERO_HEIGHT + a->damage.y) * 26240;
        if (!stamp || stamp > now || window < 85000 || now - stamp > window - 85000)
            return false;
    }
    paint(target, a, back, want, timings);
    return true;
}

static void trace_frame(FILE *trace, const struct scene *view, struct timings *timings)
{
    if (!trace)
        return;
    fprintf(trace, "%u %" PRIu64 " %" PRIu64, view->frame, timings->vsync, timings->done);
    for (unsigned i = 0; i < timings->count; ++i)
        fprintf(trace, " %" PRIu64, timings->rows[i]);
    fputc('\n', trace);
    fflush(trace);
}

static bool has_wifi_address(int socket_fd)
{
#ifdef BOOT_TEST
    (void)socket_fd;
    const char *ready = getenv("BOOT_TEST_IPV4");
    return ready && access(ready, F_OK) == 0;
#else
    struct ifreq request = {.ifr_name = "wlan0"};
    return socket_fd >= 0 && ioctl(socket_fd, SIOCGIFADDR, &request) == 0 &&
           request.ifr_addr.sa_family == AF_INET;
#endif
}

static void play(struct framebuffer *fb, const struct assets *a, const char *stage_path, const char *handoff)
{
    struct request request = {.stage = STARTING};
    struct scene states[2] = {0};
    struct scene visible = {.stage = STARTING, .initialized = true};
    const char *trace_path = getenv("KOBRA_BOOT_TRACE");
    FILE *trace = trace_path ? fopen(trace_path, "w") : NULL;
    unsigned cycle = 0;
    uint64_t interval = frame_ns;
    const size_t page = (size_t)sysconf(_SC_PAGESIZE);
    const unsigned span = a->full ? a->count : 2 * a->count;
    bool synchronized = present(fb, a, states, &visible, page, NULL);
    if (!synchronized) {
        // A device without usable vsync can still show the static fallback.
        if (fb->front == 0)
            memcpy(fb->pixels, a->splash, SCREEN_BYTES);
        fprintf(stderr, "boot-player: vsync unavailable; using a static opening frame\n");
    }
    if (fb->pages == 1)
        discard(a->splash, SCREEN_BYTES, page);
    uint64_t displayed_at = clock_ns(CLOCK_MONOTONIC), next_frame = displayed_at + frame_ns;
    uint64_t pace_wall = displayed_at, pace_cpu = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
    uint64_t connecting_since = 0, connected_since = 0, next_address_check = 0;
    int wifi = -1;
    bool wifi_ready = false;
    unsigned missed = 0;
    fprintf(stderr, "boot-player: %u framebuffer page%s\n", fb->pages, fb->pages == 1 ? "" : "s");
    log_first_frame();

    while (!stopping) {
        request = read_request(stage_path, request);
        const uint64_t now = clock_ns(CLOCK_MONOTONIC);
        if (request.stage == HANDOFF)
            break;
        if (now - pace_wall >= UINT64_C(2000000000)) {
            uint64_t cpu = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
            if (cpu >= pace_cpu && (cpu - pace_cpu) * 40 > now - pace_wall && interval < 4 * poll_ns)
                interval += poll_ns;
            pace_wall = now;
            pace_cpu = cpu;
        }
        struct scene next = visible;
        next.stage = request.stage;
        if (request.stage == CONNECTING && now >= next_address_check) {
            if (wifi < 0)
                wifi = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
            wifi_ready = has_wifi_address(wifi);
            next_address_check = now + UINT64_C(500000000);
        }
        if (next.stage == CONNECTING && wifi_ready)
            next.stage = CONNECTED;
        if (next.stage == CONNECTING) {
            if (!connecting_since)
                connecting_since = now;
            if (now - connecting_since >= UINT64_C(20000000000))
                next.stage = OFFLINE;
        } else {
            connecting_since = 0;
        }
        if (next.stage == CONNECTED) {
            if (!connected_since)
                connected_since = now;
            if (now - connected_since >= UINT64_C(500000000))
                next.stage = LOADING;
        } else {
            connected_since = 0;
        }
        strcpy(next.ssid, next.stage == CONNECTING ? request.ssid : "");
        if (next.stage != visible.stage)
            next.pulse = 0;
        unsigned position = cycle;
        if (now >= next_frame) {
            position = (cycle + 1) % span;
            next.frame = position < a->count ? position : span - 1 - position;
            if (next.stage == CONNECTING || next.stage == OFFLINE)
                next.pulse = (next.pulse + 1) % PHASES;
            next_frame = now + interval;
        }
        if (synchronized && (next.stage != visible.stage || next.frame != visible.frame ||
                             next.pulse != visible.pulse || strcmp(next.ssid, visible.ssid) != 0)) {
            struct timings timings = {0};
            if (present(fb, a, states, &next, page, trace ? &timings : NULL)) {
                missed = 0;
                if (next.frame != visible.frame) {
                    timings.done = displayed_at = clock_ns(CLOCK_MONOTONIC);
                    trace_frame(trace, &next, &timings);
                    discard(a->hero + visible.frame * HERO_BYTES, HERO_BYTES, page);
                }
                visible = next;
                cycle = position;
            } else if (++missed >= 32) {
                synchronized = false;
            }
        } else if (synchronized) {
            cycle = position; // The partial build holds both sweep endpoints.
        }
        struct timespec wait = {.tv_nsec = (long)poll_ns};
        nanosleep(&wait, NULL);
    }
    bool console_ready = fb->front == 0;
    if (!console_ready) {
        // The app's console snapshot always starts at yoffset zero.
        memcpy(fb->pixels, fb->pixels + SCREEN_BYTES, SCREEN_BYTES);
        console_ready = vsync(fb) && pan(fb, 0) && vsync(fb);
    }
    if (console_ready && request.stage == HANDOFF &&
        save_status(handoff, fb->pixels))
        publish_handoff(handoff, a, visible.frame, displayed_at);
    if (trace)
        fclose(trace);
    if (wifi >= 0)
        close(wifi);
}

int main(int argc, char **argv)
{
    const char *stage_path = NULL, *handoff = NULL, *directory = "boot-assets";
    for (int i = 1; i + 1 < argc; i += 2) {
        if (strcmp(argv[i], "--stage") == 0 && !stage_path)
            stage_path = argv[i + 1];
        else if (strcmp(argv[i], "--handoff") == 0 && !handoff)
            handoff = argv[i + 1];
        else if (strcmp(argv[i], "--assets") == 0)
            directory = argv[i + 1];
        else
            return 2;
    }
    if (argc % 2 != 1 || !stage_path || !handoff) {
        fputs("usage: boot-player --stage PATH --handoff PATH [--assets DIR]\n", stderr);
        return 2;
    }
    struct sigaction handler = {.sa_handler = stop};
    sigemptyset(&handler.sa_mask);
    sigaction(SIGTERM, &handler, NULL);
    sigaction(SIGINT, &handler, NULL);
    const char *parent = getenv("KOBRA_BOOT_PARENT");
    if (parent && (prctl(PR_SET_PDEATHSIG, SIGTERM) != 0 || getppid() != strtol(parent, NULL, 10)))
        return 1;
    if (setpriority(PRIO_PROCESS, 0, 19) != 0)
        return 1;

    char lock_path[PATH_MAX];
    if (snprintf(lock_path, sizeof lock_path, "%s.lock", stage_path) >= (int)sizeof lock_path)
        return 2;
    int lock = open(lock_path, O_WRONLY | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (lock < 0 || flock(lock, LOCK_EX | LOCK_NB) != 0)
        return 1;
    struct request initial = {.stage = STARTING};
    if (read_request(stage_path, initial).stage == HANDOFF || stopping)
        return 0;

    struct assets assets = {0};
    if (!load_assets(&assets, directory)) {
        fputs("boot-player: missing or invalid assets\n", stderr);
        return 1;
    }
    if (read_request(stage_path, initial).stage == HANDOFF || stopping)
        return 0;
    struct framebuffer fb = {.clock_fd = -1};
    if (!map_fb(&fb)) {
        fputs("boot-player: fb0 does not match the 800x480 XRGB8888 boot assets\n", stderr);
        return 1;
    }
    if (!stopping)
        play(&fb, &assets, stage_path, handoff);
    munmap(fb.pixels, fb.length);
    close(fb.fd);
    if (fb.clock_fd >= 0)
        close(fb.clock_fd);
    // The kernel closes the lock fd on exit. No writes can follow the unlock.
    return 0;
}
