/* Template extractor: runs the UNMODIFIED renderer's draw_avatar() once at
 * the rest pose with the arms parked off-canvas, then dumps the indexed
 * frame buffer (the base composition: polygons + fur/outfit shading + belt +
 * strand lines + outline, all baked) and the part mask.
 *
 * Output: base_idx.bin (128*128 palette indices), part.bin (128*128 part
 * ids, the renderer's own M_* values). tools/extract_templates.py turns
 * these into the starter PNGs in art/.
 */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "muse_pixel.h"

#include "renderer.c"

int main(int argc, char **argv)
{
    const char *dir = argc > 1 ? argv[1] : ".";
    init_luts();

    avatar_t j = { .cx = 64.0f, .foot = 112.0f, .sx = 1.0f, .sy = 1.0f,
                   .lean = 0, .bob = 0, .hop = 0,
                   .top = 14.0f, .cy = 54.0f, .a = FIG_HAIR_A };
    limb_t arms[2] = { { -200.0f, -200.0f, 0 }, { -200.0f, -200.0f, 0 } };

    memset(s_fb, C_BG, sizeof(s_fb));
    memset(s_mask, 0, sizeof(s_mask));
    draw_avatar(&j, arms);

    char path[512];
    snprintf(path, sizeof(path), "%s/base_idx.bin", dir);
    FILE *f = fopen(path, "wb");
    fwrite(s_fb, 1, sizeof(s_fb), f);
    fclose(f);
    snprintf(path, sizeof(path), "%s/part.bin", dir);
    f = fopen(path, "wb");
    fwrite(s_mask, 1, sizeof(s_mask), f);
    fclose(f);
    return 0;
}
