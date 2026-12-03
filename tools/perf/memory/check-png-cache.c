#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static int rss_kib(void)
{
    int rss = 0;
    char line[128];
    FILE *rollup = fopen("/proc/self/smaps_rollup", "r");
    assert(rollup);
    while (fgets(line, sizeof(line), rollup)) {
        if (sscanf(line, "Rss: %d kB", &rss) == 1) break;
    }
    fclose(rollup);
    assert(rss > 0);
    return rss;
}

int main(int argc, char **argv)
{
    assert(argc == 3);
    const bool cached = strcmp(argv[2], "cached") == 0;
    const bool fail = strcmp(argv[2], "reject") == 0;
    lv_init();
    lv_image_cache_resize((cached ? 2048 : 512) * 1024, true);

    lv_image_header_t header;
    assert(lv_image_decoder_get_info(argv[1], &header) == LV_RESULT_OK);
    assert((unsigned)header.w * header.h * 4 > 512 * 1024);
    const int initial = rss_kib();
    int opened = 0;
    for (int attempt = 0; attempt < 32; ++attempt) {
        lv_image_decoder_dsc_t descriptor;
        if (lv_image_decoder_open(&descriptor, argv[1], NULL) == LV_RESULT_OK) {
            assert(descriptor.decoded);
            assert(descriptor.decoded->header.w == header.w);
            assert(descriptor.decoded->header.h == header.h);
            assert(descriptor.args.no_cache != cached);
            assert((descriptor.cache_entry != NULL) == cached);
            opened++;
            lv_image_decoder_close(&descriptor);
        }
    }
    const int end = rss_kib();
    assert(opened == (fail ? 0 : 32));
    printf("{\"opened\":%d,\"attempts\":32,\"initial_rss_kib\":%d,"
           "\"end_rss_kib\":%d,\"delta_kib\":%d}\n", opened, initial, end, end - initial);
}
