/* Host round-trip harness for the pixel-avatar art pipeline.
 *
 * Includes the renderer under test as "renderer.c" (a copy of either the
 * unmodified muse_pixel.c or the patched one) so the static internals are
 * reachable, then draws fixed, deterministic frames: rest pose (centre 64,
 * soles 112, unit scale, IDLE rest arms), zero gaze, one state per row of
 * the table below. The face section mirrors muse_pixel_render()'s own
 * calls with the animation terms (blink easing, breathing, speech) pinned.
 *
 * Output: <outdir>/<state>.ppm at 640x640 (5x the 128 grid), RGB565 palette.
 */
#include <math.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include "muse_pixel.h"

#include "renderer.c"

#define S 5
#define N (MUSE_PX_W * S)
static uint16_t buf[N * N];

typedef struct {
    const char *name;
    muse_mode_t scheme;      /* palette scheme to settle on */
    eye_style_t style;
    float open;              /* eye openness fed to draw_eye */
    mouth_t mouth;
    float mouth_open;
    float blush;
    int brow_raise, brow_ldy, brow_rdy;
} state_t;

static const state_t STATES[] = {
    /* name            scheme             style        open   mouth        mopen  blush  raise ldy rdy */
    { "idle_open",     MUSE_MODE_IDLE,     EYES_NORMAL, 1.0f,  MOUTH_TINY,  0.0f,  0.45f, 0,    0,  0  },
    { "thinking",      MUSE_MODE_THINKING, EYES_NORMAL, 0.85f, MOUTH_HMM,   0.0f,  0.45f, 0,    1, -2  },
    { "mid_blink",     MUSE_MODE_IDLE,     EYES_NORMAL, 0.5f,  MOUTH_TINY,  0.0f,  0.45f, 0,    0,  0  },
    { "sleepy_shut",   MUSE_MODE_IDLE,     EYES_NORMAL, 0.15f, MOUTH_TINY,  0.0f,  0.45f, 0,    0,  0  },
    { "speaking_talk", MUSE_MODE_SPEAKING, EYES_NORMAL, 1.0f,  MOUTH_TALK,  0.3f,  0.60f, 0,    0,  0  },
    { "speaking_o",    MUSE_MODE_SPEAKING, EYES_NORMAL, 1.0f,  MOUTH_O,     0.0f,  0.60f, 0,    0,  0  },
    { "happy",         MUSE_MODE_IDLE,     EYES_HAPPY,  1.0f,  MOUTH_GRIN,  0.0f,  0.90f, 0,    0,  0  },
    { "wide_listening", MUSE_MODE_LISTENING, EYES_WIDE, 1.0f,  MOUTH_O,     0.0f,  0.45f, -2,   0,  0  },
};

static void save_ppm(const char *path)
{
    FILE *f = fopen(path, "wb");
    fprintf(f, "P6 %d %d 255\n", N, N);
    for (int i = 0; i < N * N; i++) {
        uint16_t c = buf[i];
        uint8_t rgb[3] = { (uint8_t)(((c >> 11) & 31) * 255 / 31),
                           (uint8_t)(((c >> 5) & 63) * 255 / 63),
                           (uint8_t)((c & 31) * 255 / 31) };
        fwrite(rgb, 1, 3, f);
    }
    fclose(f);
}

static void render_state(const state_t *st, const char *path)
{
    s_scheme_init = false;   /* settle the palette on this scheme at once */
    update_palette(&SCHEMES[st->scheme], 1.0f);
    memset(s_fb, C_BG, sizeof(s_fb));

    avatar_t j = { .cx = 64.0f, .foot = 112.0f, .sx = 1.0f, .sy = 1.0f,
                   .lean = 0, .bob = 0, .hop = 0,
                   .top = 14.0f, .cy = 54.0f, .a = FIG_HAIR_A };
    limb_t arms[2] = { { 64.0f - 12.2f, 92.0f, -0.06f },
                       { 64.0f + 12.2f, 92.0f,  0.06f } };
    draw_avatar(&j, arms);

    float elx, ely, erx, ery;
    avatar_xf(&j, -EYE_DX, EYE_DY, &elx, &ely);
    avatar_xf(&j, EYE_DX, EYE_DY, &erx, &ery);
    draw_eye(elx, ely, st->open, st->style, 0, 0, -1);
    draw_eye(erx, ery, st->open, st->style, 0, 0, 1);

    /* Brows, as in muse_pixel_render(). */
    float blx, bly, brx, bry;
    avatar_xf(&j, -EYE_DX - 1.0f, BROW_DY, &blx, &bly);
    avatar_xf(&j, EYE_DX + 1.0f, BROW_DY, &brx, &bry);
    for (int k = -5; k <= 5; k++) {
        int lo = k >= 3 ? 1 : 0, ro = k <= -3 ? 1 : 0;
        px(iround(blx) + k, iround(bly) + st->brow_raise + st->brow_ldy + lo, C_BROW);
        px(iround(brx) + k, iround(bry) + st->brow_raise + st->brow_rdy + ro, C_BROW);
    }

    float bx, by;
    avatar_xf(&j, -BLUSH_DX, BLUSH_DY, &bx, &by);
    draw_blush(iround(bx), iround(by) - 2, st->blush);
    avatar_xf(&j, BLUSH_DX, BLUSH_DY, &bx, &by);
    draw_blush(iround(bx), iround(by) - 2, st->blush);

    float mx, my;
    avatar_xf(&j, MOUTH_DX, MOUTH_DY, &mx, &my);
    draw_mouth(iround(mx), iround(my), st->mouth, st->mouth_open);

    muse_pixel_set_size(N);
    muse_pixel_scale(buf, N, 0, N - 1, 0, N - 1);
    save_ppm(path);
}

int main(int argc, char **argv)
{
    const char *dir = argc > 1 ? argv[1] : ".";
    mkdir(dir, 0755);
    init_luts();
    for (size_t i = 0; i < sizeof(STATES) / sizeof(STATES[0]); i++) {
        char path[512];
        snprintf(path, sizeof(path), "%s/%s.ppm", dir, STATES[i].name);
        render_state(&STATES[i], path);
    }
    return 0;
}
