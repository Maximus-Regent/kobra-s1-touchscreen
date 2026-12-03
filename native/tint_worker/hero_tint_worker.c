/* Read the validated frame plan from hero_tint.worker_plan() on stdin. */
#define _XOPEN_SOURCE 700
#define _DEFAULT_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <zlib.h>
#include "lz4.h"
#include "lz4hc.h"

#ifndef HERO_TINT_MEMINFO
#define HERO_TINT_MEMINFO "/proc/meminfo"
#endif

enum { RUN_MEMORY_KIB = 63 * 1024, MAX_WIDTH = 800, MAX_HEIGHT = 480, MAX_FRAMES = 360 };
static int run_memory_kib = RUN_MEMORY_KIB;
static int grow_memory_kib = 0;

struct asset {
    unsigned bytes, x, y, w, h;
    char path[PATH_MAX];
};

static void fail(const char *what, const char *path)
{
    fprintf(stderr, "hero_tint: %s: %s\n", what, path);
    exit(1);
}

static int hex(const char *text, size_t length)
{
    return strlen(text) == length && strspn(text, "0123456789abcdef") == length;
}

static unsigned number(const char *text, unsigned max)
{
    char *end;
    unsigned long n = strtoul(text, &end, 10);
    if (end == text || *end || !n || n > max)
        fail("invalid argument", text);
    return (unsigned)n;
}

static int available_kib(void)
{
    FILE *status = fopen(HERO_TINT_MEMINFO, "r");
    if (!status)
        return 0;
    int available = 0;
    char line[128];
    while (fgets(line, sizeof line, status)) {
        if (sscanf(line, "MemAvailable: %d", &available) == 1)
            break;
    }
    fclose(status);
    return available;
}

static void check_budget(pid_t parent)
{
    if (getppid() != parent)
        fail("parent app exited", "");
    int floor = grow_memory_kib ? grow_memory_kib : run_memory_kib;
    if (available_kib() < floor)
        fail("insufficient available memory", "");
}

static uint8_t *allocate_frame(size_t size, size_t remaining)
{
    /* Reserve the unfaulted banks and zlib workspace before each allocation. */
    if (grow_memory_kib && available_kib() < grow_memory_kib + (int)((remaining + 1023) / 1024))
        fail("insufficient frame headroom", "");
    uint8_t *frame = malloc(size);
    if (!frame)
        fail("out of memory", "");
    if (grow_memory_kib) {
        /* Charge RSS now, so later checks count only the remaining banks. */
        volatile uint8_t *resident = frame;
        for (size_t offset = 0; offset < size; offset += 4096)
            resident[offset] = 0;
    }
    return frame;
}

static unsigned read_u32(void)
{
    uint8_t bytes[4];
    if (fread(bytes, 1, sizeof bytes, stdin) != sizeof bytes)
        fail("truncated frame plan", "");
    return bytes[0] | (unsigned)bytes[1] << 8 | (unsigned)bytes[2] << 16 | (unsigned)bytes[3] << 24;
}

static size_t encoded_limit(unsigned bytes, int lz4)
{
    return lz4 ? (size_t)LZ4_compressBound((int)bytes) : bytes + 4096u;
}

static void read_asset(struct asset *asset, unsigned width, unsigned height, unsigned bpp, int lz4)
{
    unsigned length = read_u32();
    asset->bytes = 0;
    if (!length)
        return;
    asset->bytes = read_u32();
    asset->x = read_u32();
    asset->y = read_u32();
    asset->w = read_u32();
    asset->h = read_u32();
    if (length >= sizeof asset->path || fread(asset->path, 1, length, stdin) != length)
        fail("invalid path in frame plan", "");
    asset->path[length] = '\0';
    if (strlen(asset->path) != length || asset->x >= width || asset->y >= height ||
        !asset->w || !asset->h || asset->w > width - asset->x || asset->h > height - asset->y ||
        !asset->bytes || asset->bytes > encoded_limit(asset->w * asset->h * bpp, lz4))
        fail("invalid asset bounds or size", asset->path);
}

static void decode(const struct asset *asset, unsigned bpp, uint8_t *encoded, uint8_t *pixels, int lz4, uint32_t checksum)
{
    FILE *file = fopen(asset->path, "rb");
    if (!file)
        fail("cannot open asset", asset->path);
    size_t size = fread(encoded, 1, asset->bytes, file);
    int extra = fgetc(file), error = ferror(file);
    fclose(file);
    if (size != asset->bytes || extra != EOF || error)
        fail("asset length changed", asset->path);
    uLong input = size, output = asset->w * asset->h * bpp;
    if (lz4) {
        if (crc32(0, encoded, (uInt)input) != checksum)
            fail("LZ4 asset CRC mismatch", asset->path);
        if (LZ4_decompress_safe((const char *)encoded, (char *)pixels, (int)input, (int)output) != (int)output)
            fail("invalid LZ4 asset", asset->path);
        return;
    }
    if (uncompress2(pixels, &output, encoded, &input) != Z_OK ||
        input != size || output != asset->w * asset->h * bpp)
        fail("invalid zlib asset", asset->path);
}

static unsigned mix(unsigned dst, unsigned src, unsigned alpha)
{
    if (alpha >= 253)
        return src;
    if (!alpha)
        return dst;
    return (src * alpha + dst * (255 - alpha)) >> 8;
}

static void composite(uint8_t *pixels, unsigned width, const struct asset *asset,
                      const uint8_t *layer, unsigned colour, unsigned bpp)
{
    for (unsigned y = 0; y < asset->h; ++y) {
        uint8_t *base = pixels + ((asset->y + y) * width + asset->x) * 4;
        for (unsigned x = 0; x < asset->w; ++x, base += 4, layer += bpp) {
            /* LVGL normal patch, then recoloured additive mask in BGR order. */
            unsigned alpha = bpp == 4 ? layer[3] : (*layer * 255u) >> 8;
            if (!alpha)
                continue;
            for (unsigned channel = 0; channel < 3; ++channel) {
                unsigned src = bpp == 4 ? layer[channel] : base[channel] + ((colour >> (8 * channel)) & 255);
                base[channel] = (uint8_t)mix(base[channel], src > 255 ? 255 : src, alpha);
            }
        }
    }
}

static void make_dir(const char *path)
{
    char parent[PATH_MAX];
    if (mkdir(path, 0777) == 0 || errno == EEXIST)
        return;
    const char *slash = strrchr(path, '/');
    if (errno != ENOENT || !slash || slash == path || (size_t)(slash - path) >= sizeof parent)
        fail("cannot create cache directory", path);
    memcpy(parent, path, (size_t)(slash - path));
    parent[slash - path] = '\0';
    make_dir(parent);
    if (mkdir(path, 0777) != 0 && errno != EEXIST)
        fail("cannot create cache directory", path);
}

static void joined(char *result, const char *dir, const char *entry)
{
    int n = snprintf(result, PATH_MAX, "%s/%s", dir, entry);
    if (n < 0 || n >= PATH_MAX)
        fail("cache path too long", dir);
}

static void atomic_write(const char *path, const void *data, size_t size)
{
    char staging[PATH_MAX];
    int n = snprintf(staging, sizeof staging, "%s.tmp", path);
    if (n < 0 || (size_t)n >= sizeof staging)
        fail("cache path too long", path);
    int fd = open(staging, O_WRONLY | O_CREAT | O_TRUNC | O_NOFOLLOW, 0666);
    FILE *out = fd < 0 ? NULL : fdopen(fd, "wb");
    if (!out || fwrite(data, 1, size, out) != size || fclose(out) != 0 || rename(staging, path) != 0)
        fail("cannot write cache file", path);
}

static int remove_entry(const char *path, const struct stat *st, int type, struct FTW *level)
{
    (void)st;
    (void)type;
    (void)level;
    return remove(path);
}

static void remove_tree(const char *path)
{
    if (nftw(path, remove_entry, 8, FTW_DEPTH | FTW_PHYS) != 0 && errno != ENOENT)
        fail("cannot remove old cache entry", path);
}

static int matches_source(const char *path, const char *identity)
{
    FILE *file = fopen(path, "rb");
    if (!file)
        return 0;
    char source[66];
    size_t size = fread(source, 1, sizeof source, file);
    fclose(file);
    return (size == 64 || (size == 65 && source[64] == '\n')) && !memcmp(source, identity, 64);
}

static int regular_file(const char *path)
{
    struct stat st;
    return stat(path, &st) == 0 && S_ISREG(st.st_mode);
}

int main(int argc, char **argv)
{
    if ((argc != 8 && !(argc == 9 && !strcmp(argv[8], "lz4"))) || !hex(argv[2], 6) || !hex(argv[3], 64))
        fail("expected CACHE RGB PACK_ID WIDTH HEIGHT FRAMES PARENT [lz4]", "");
    int lz4 = argc == 9;
    const char *cache = argv[1], *sig = argv[2], *identity = argv[3];
    unsigned width = number(argv[4], MAX_WIDTH), height = number(argv[5], MAX_HEIGHT), count = number(argv[6], MAX_FRAMES);
    pid_t parent = (pid_t)number(argv[7], INT_MAX);
    const char *adaptive = getenv("KOBRA_TINT_MIN_KIB");
    if (adaptive && !strcmp(adaptive, "45056")) {
        run_memory_kib = 44 * 1024;
        const char *grow = getenv("KOBRA_TINT_GROW_KIB");
        if (grow && !strcmp(grow, "50176"))
            grow_memory_kib = 49 * 1024 + 512; /* Include bounded zlib workspace per frame. */
    }
    check_budget(parent);

    size_t size = width * height * 4, capacity = encoded_limit((unsigned)size, 0);
    size_t base_limit = encoded_limit((unsigned)size, lz4) + (lz4 ? 4 : 0);
    if (base_limit > capacity)
        capacity = base_limit;
    uint8_t *base = allocate_frame(size, 2 * size + capacity);
    uint8_t *layer = allocate_frame(size, size + capacity);
    uint8_t *encoded = allocate_frame(capacity, capacity);

    make_dir(cache);
    char dest[PATH_MAX], path[PATH_MAX], variants[2][PATH_MAX], marker[66];
    joined(path, cache, ".lock");
    int lock = open(path, O_WRONLY | O_CREAT | O_NOFOLLOW, 0666);
    if (lock < 0 || flock(lock, LOCK_EX | LOCK_NB) != 0)
        fail("cannot lock tint cache", path);
    joined(dest, cache, sig);
    joined(path, dest, "source");
    if (!matches_source(path, identity)) {
        remove_tree(dest);
        make_dir(dest);
        snprintf(marker, sizeof marker, "%s\n", identity);
        atomic_write(path, marker, 65);
    }
    for (unsigned light = 0; light < 2; ++light) {
        joined(variants[light], dest, light ? "light_on" : "light_off");
        make_dir(variants[light]);
    }

    unsigned colour = (unsigned)strtoul(sig, NULL, 16);
    uint8_t seen[MAX_FRAMES][2] = {{0}};
    for (unsigned i = 0; i < 2 * count; ++i) {
        check_budget(parent);
        unsigned index = read_u32(), light = read_u32();
        uint32_t checksum = lz4 ? read_u32() : 0;
        if (index >= count || light >= 2 || seen[index][light]++)
            fail("invalid frame plan index", "");
        struct asset assets[3];
        for (unsigned j = 0; j < 3; ++j)
            read_asset(&assets[j], width, height, j == 2 ? 1 : 4, j == 0 && lz4);
        if (!assets[0].bytes || assets[0].w != width || assets[0].h != height)
            fail("missing full base frame", "");
        char name[16];
        snprintf(name, sizeof name, "f%03u.%s", index, lz4 ? "lz4" : "z");
        joined(path, variants[light], name);
        if (regular_file(path))
            continue;
        decode(&assets[0], 4, encoded, base, lz4, checksum);
        for (unsigned j = 1; j < 3; ++j) {
            if (!assets[j].bytes)
                continue;
            unsigned bpp = j == 2 ? 1 : 4;
            decode(&assets[j], bpp, encoded, layer, 0, 0);
            composite(base, width, &assets[j], layer, colour, bpp);
        }
        uLong length = capacity;
        if (grow_memory_kib)
            check_budget(parent);
        if (lz4) {
            length = LZ4_compress_HC((const char *)base, (char *)encoded, (int)size, (int)capacity - 4,
                                     LZ4HC_CLEVEL_DEFAULT);
            if (!length)
                fail("cannot compress LZ4 tint frame", path);
            uint32_t crc = crc32(0, encoded, (uInt)length);
            for (unsigned shift = 0; shift < 32; shift += 8)
                encoded[length++] = (uint8_t)(crc >> shift);
        } else if (compress2(encoded, &length, base, size, 3) != Z_OK) {
            fail("cannot compress zlib tint frame", path);
        }
        atomic_write(path, encoded, length);
    }
    if (fgetc(stdin) != EOF || ferror(stdin))
        fail("unexpected trailing frame plan data", "");
    check_budget(parent);
    joined(path, dest, "complete");
    snprintf(marker, sizeof marker, "%s\n", identity);
    atomic_write(path, marker, 65);

    DIR *dir = opendir(cache);
    if (!dir)
        fail("cannot read tint cache", cache);
    struct dirent *entry;
    while ((entry = readdir(dir))) {
        if (strcmp(entry->d_name, sig) && hex(entry->d_name, 6)) {
            joined(path, cache, entry->d_name);
            remove_tree(path);
        }
    }
    closedir(dir);
    close(lock);
    free(base);
    free(layer);
    free(encoded);
    return 0;
}
