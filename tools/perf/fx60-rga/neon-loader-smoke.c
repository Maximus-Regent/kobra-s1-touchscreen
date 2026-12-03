#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>

enum { width = 800, height = 480, stride = width * 4, bytes = height * stride };
static uint8_t before[bytes], after[bytes], output[bytes];
typedef void (*compose_fn)(uint8_t *, const uint8_t *, const uint8_t *, unsigned,
                           unsigned, unsigned, unsigned, unsigned);

int main(int argc, char **argv)
{
    if (argc != 2)
        return 1;
    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!library) {
        fprintf(stderr, "%s\n", dlerror());
        return 2;
    }
    compose_fn compose = (compose_fn)dlsym(library, "neon_compose");
    if (!compose)
        return 3;
    for (unsigned i = 0; i < bytes; ++i) {
        before[i] = (i * 3) % 251;
        after[i] = (i * 7 + 17) % 251;
    }
    const unsigned content = 696, shift = 348;
    compose(output, before, after, content, 0, shift, 0, 1);
    for (unsigned y = 0; y < height; ++y) {
        const unsigned row = y * stride;
        for (unsigned x = 0; x < stride; ++x) {
            uint8_t expected = x < shift * 4 ? after[row + (content - shift) * 4 + x]
                             : x < content * 4 ? before[row + x - shift * 4] : after[row + x];
            if (output[row + x] != expected)
                return 4;
        }
    }
    compose(output, before, after, width, 1, 128, 0, 0);
    for (unsigned i = 0; i < bytes; ++i) {
        if (output[i] != (before[i] + after[i] + 1) / 2)
            return 5;
    }
    dlclose(library);
    puts("ARM dynamic load, 696-wide slide and 800-wide fade passed against the cached printer sysroot");
    return 0;
}
