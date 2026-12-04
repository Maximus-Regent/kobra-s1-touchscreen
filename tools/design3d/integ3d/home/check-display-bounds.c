#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void hero_display_project(uint8_t *, const uint8_t *, const uint8_t *, const uint8_t *,
                          unsigned, unsigned, unsigned);

enum { UV_PAIRS = 256 * 256 };
static uint8_t gain[UV_PAIRS], uv[UV_PAIRS * 2], tile[UV_PAIRS * 4];

static void check_size(unsigned width, unsigned height)
{
    size_t bytes = (size_t)width * height * 3;
    uint8_t *face = malloc(bytes);  /* Exact allocation so the sanitizer sees out-of-bounds reads. */
    assert(face != NULL);
    memset(face, 255, bytes);
    hero_display_project(tile, gain, uv, face, UV_PAIRS, width, height);
    for (size_t i = 0; i < sizeof tile; i++)
        assert(tile[i] == 255);

    memset(face, 0, bytes);
    face[0] = 255;
    face[(width - 1) * 3 + 1] = 255;
    face[(height - 1) * width * 3 + 2] = 255;
    memset(face + bytes - 3, 255, 3);
    hero_display_project(tile, gain, uv, face, UV_PAIRS, width, height);
    const uint8_t corners[][4] = {{255, 0, 0, 255}, {0, 255, 0, 255},
                                  {0, 0, 255, 255}, {255, 255, 255, 255}};
    const unsigned indices[] = {0, 255, UV_PAIRS - 256, UV_PAIRS - 1};
    for (unsigned i = 0; i < 4; i++)
        assert(memcmp(tile + indices[i] * 4, corners[i], 4) == 0);
    free(face);
}

int main(int argc, char **argv)
{
    memset(gain, 255, sizeof gain);
    for (unsigned i = 0; i < UV_PAIRS; i++) {
        uv[2 * i] = (uint8_t)(i & 255u);
        uv[2 * i + 1] = (uint8_t)(i >> 8);
    }
    assert(argc > 1);
    for (int i = 1; i < argc; i++) {
        unsigned width, height;
        assert(sscanf(argv[i], "%ux%u", &width, &height) == 2);
        check_size(width, height);
    }
    printf("PASS %d footprints × %u UV pairs with ASan/UBSan\n", argc - 1, UV_PAIRS);
}
