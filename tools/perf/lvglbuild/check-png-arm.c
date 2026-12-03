#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int rss_kib(void)
{
    char line[128];
    int rss = 0;
    FILE *status = fopen("/proc/self/status", "r");
    assert(status);
    while (fgets(line, sizeof(line), status)) {
        if (sscanf(line, "VmRSS: %d kB", &rss) == 1) break;
    }
    fclose(status);
    return rss;
}

int main(int argc, char **argv)
{
    assert(argc == 4);
    unsigned cache_bytes = strtoul(argv[2], NULL, 10) * 1024;
    unsigned attempts = strtoul(argv[3], NULL, 10);
    lv_init();
    if (strcmp(argv[2], "default")) lv_image_cache_resize(cache_bytes, true);

    lv_image_header_t header;
    assert(lv_image_decoder_get_info(argv[1], &header) == LV_RESULT_OK);
    unsigned opened = 0, cached = 0, uncached = 0;
    int start = rss_kib(), first = start;
    for (unsigned attempt = 0; attempt < attempts; ++attempt) {
        lv_image_decoder_dsc_t dsc = {0};
        if (lv_image_decoder_open(&dsc, argv[1], NULL) == LV_RESULT_OK) {
            assert(dsc.decoded && dsc.decoded->header.w == header.w && dsc.decoded->header.h == header.h);
            if (dsc.cache_entry) ++cached;
            else ++uncached;
            lv_image_decoder_close(&dsc);
            ++opened;
        }
        if (attempt == 0) first = rss_kib();
    }
    printf("{\"cache_bytes\":%u,\"decoded_bytes\":%u,\"attempts\":%u,\"opened\":%u,"
           "\"cached\":%u,\"uncached\":%u,\"start_kib\":%d,\"first_kib\":%d,\"end_kib\":%d}\n",
           cache_bytes, (unsigned)header.w * header.h * 4, attempts, opened, cached, uncached,
           start, first, rss_kib());
    return 0;
}
