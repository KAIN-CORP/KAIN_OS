/*
 * kain_splash.c — KAIN_OS Cinematic Obsidian Neon Framebuffer Splash Daemon
 * Sequence:
 *   Stage 1: KAIN diamond perimeter stroke draws itself (clockwise cyan-to-violet)
 *   Stage 2: Obsidian Neon radial gradient bloom + inner facet stroke reveal
 *   Stage 3: Left-to-right KAIN_OS wordmark reveal with luminous scanline sweep
 *   Stage 4: Completion bloom tied to /run/kain-boot-stage (1..4)
 *   Stage 5 ("fade"): Smooth alpha dissolve into #070A12 void before compositor handoff
 *   Fallback: --reduced-motion / KAIN_REDUCED_MOTION=1 / /etc/kain/reduced_motion
 * SPDX-License-Identifier: MIT
 */
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#define FBIOGET_VSCREENINFO 0x4600
#define FBIOGET_FSCREENINFO 0x4602

struct fb_bitfield { uint32_t offset, length, msb_right; };
struct fb_var_screeninfo {
    uint32_t xres, yres, xres_virtual, yres_virtual, xoffset, yoffset, bits_per_pixel, grayscale;
    struct fb_bitfield red, green, blue, transp;
    uint32_t nonstd, activate, height, width, accel_flags;
    uint32_t pixclock, left_margin, right_margin, upper_margin, lower_margin, hsync_len, vsync_len, sync, vmode, rotate, colorspace, reserved[4];
};
struct fb_fix_screeninfo {
    char id[16]; unsigned long smem_start; uint32_t smem_len, type, type_aux, visual;
    uint16_t xpanstep, ypanstep, ywrapstep; uint32_t line_length; unsigned long mmio_start;
    uint32_t mmio_len, accel; uint16_t capabilities, reserved[2];
};

static const uint8_t FONT5X7[][5] = {
    {0x00,0x00,0x00,0x00,0x00}, /* ' ' */
    {0x7E,0x11,0x11,0x11,0x7E}, /* A */ {0x7F,0x49,0x49,0x49,0x36}, /* B */
    {0x3E,0x41,0x41,0x41,0x22}, /* C */ {0x7F,0x41,0x41,0x22,0x1C}, /* D */
    {0x7F,0x49,0x49,0x49,0x41}, /* E */ {0x7F,0x09,0x09,0x09,0x01}, /* F */
    {0x3E,0x41,0x49,0x49,0x7A}, /* G */ {0x7F,0x08,0x08,0x08,0x7F}, /* H */
    {0x00,0x41,0x7F,0x41,0x00}, /* I */ {0x20,0x40,0x41,0x3F,0x01}, /* J */
    {0x7F,0x08,0x14,0x22,0x41}, /* K */ {0x7F,0x40,0x40,0x40,0x40}, /* L */
    {0x7F,0x02,0x0C,0x02,0x7F}, /* M */ {0x7F,0x04,0x08,0x10,0x7F}, /* N */
    {0x3E,0x41,0x41,0x41,0x3E}, /* O */ {0x7F,0x09,0x09,0x09,0x06}, /* P */
    {0x3E,0x41,0x51,0x21,0x5E}, /* Q */ {0x7F,0x09,0x19,0x29,0x46}, /* R */
    {0x46,0x49,0x49,0x49,0x31}, /* S */ {0x01,0x01,0x7F,0x01,0x01}, /* T */
    {0x3F,0x40,0x40,0x40,0x3F}, /* U */ {0x1F,0x20,0x40,0x20,0x1F}, /* V */
    {0x3F,0x40,0x38,0x40,0x3F}, /* W */ {0x63,0x14,0x08,0x14,0x63}, /* X */
    {0x07,0x08,0x70,0x08,0x07}, /* Y */ {0x61,0x51,0x49,0x45,0x43}, /* Z */
    {0x3E,0x51,0x49,0x45,0x3E}, /* 0 */ {0x00,0x42,0x7F,0x40,0x00}, /* 1 */
    {0x42,0x61,0x51,0x49,0x46}, /* 2 */ {0x21,0x41,0x45,0x4B,0x31}, /* 3 */
    {0x18,0x14,0x12,0x7F,0x10}, /* 4 */ {0x27,0x45,0x45,0x45,0x39}, /* 5 */
    {0x3C,0x4A,0x49,0x49,0x30}, /* 6 */ {0x01,0x71,0x09,0x05,0x03}, /* 7 */
    {0x36,0x49,0x49,0x49,0x36}, /* 8 */ {0x06,0x49,0x49,0x29,0x1E}, /* 9 */
    {0x60,0x18,0x06,0x01,0x00}, /* / */ {0x08,0x08,0x08,0x08,0x08}, /* - */
    {0x00,0x36,0x36,0x00,0x00}, /* : */ {0x40,0x40,0x40,0x40,0x40}, /* _ */
    {0x08,0x14,0x2A,0x55,0x2A}, /* & */ {0x00,0x60,0x60,0x00,0x00}, /* . */
    {0x00,0x1C,0x22,0x41,0x00}, /* ( */ {0x00,0x41,0x22,0x1C,0x00}, /* ) */
    {0x08,0x08,0x3E,0x08,0x08}, /* + */
};

static int glyph_idx(char ch) {
    if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 'a' + 'A');
    if (ch >= 'A' && ch <= 'Z') return 1 + (ch - 'A');
    if (ch >= '0' && ch <= '9') return 27 + (ch - '0');
    switch (ch) {
        case '/': return 37; case '-': return 38; case ':': return 39;
        case '_': return 40; case '&': return 41; case '.': return 42;
        case '(': return 43; case ')': return 44; case '+': return 45;
        default: return 0;
    }
}

static uint32_t lerp_col(uint32_t a, uint32_t b, int num, int den) {
    if (num <= 0) return a;
    if (num >= den) return b;
    uint32_t ar = (a >> 16) & 0xFF, ag = (a >> 8) & 0xFF, ab = a & 0xFF;
    uint32_t br = (b >> 16) & 0xFF, bg = (b >> 8) & 0xFF, bb = b & 0xFF;
    uint32_t rr = ar + (br - ar) * (uint32_t)num / (uint32_t)den;
    uint32_t rg = ag + (bg - ag) * (uint32_t)num / (uint32_t)den;
    uint32_t rb = ab + (bb - ab) * (uint32_t)num / (uint32_t)den;
    return 0xFF000000U | (rr << 16) | (rg << 8) | rb;
}

static uint32_t blend_pixel(uint32_t dst, uint32_t src, int alpha_255) {
    if (alpha_255 <= 0) return dst;
    if (alpha_255 >= 255) return src;
    return lerp_col(dst, src, alpha_255, 255);
}

static void draw_glow_disk(uint32_t *buf, int w, int h, int px, int py, int radius, uint32_t col, int alpha) {
    int r2 = radius * radius;
    int y0 = py - radius < 0 ? 0 : py - radius;
    int y1 = py + radius >= h ? h - 1 : py + radius;
    int x0 = px - radius < 0 ? 0 : px - radius;
    int x1 = px + radius >= w ? w - 1 : px + radius;
    for (int y = y0; y <= y1; y++) {
        int dy = y - py;
        for (int x = x0; x <= x1; x++) {
            int dx = x - px;
            int d2 = dx * dx + dy * dy;
            if (d2 <= r2) {
                int falloff = (r2 - d2) * alpha / (r2 + 1);
                buf[y * w + x] = blend_pixel(buf[y * w + x], col, falloff);
            }
        }
    }
}

/* Draw glowing segment from (x0,y0) to (x1,y1) clipped at fraction pct_1000 (0..1000) */
static void draw_neon_seg(uint32_t *buf, int w, int h, int x0, int y0, int x1, int y1,
                          int pct_1000, int core_r, uint32_t core_col, uint32_t glow_col, int alpha_scale) {
    if (pct_1000 <= 0) return;
    if (pct_1000 > 1000) pct_1000 = 1000;
    int steps = abs(x1 - x0);
    if (abs(y1 - y0) > steps) steps = abs(y1 - y0);
    if (steps < 1) steps = 1;
    int max_step = steps * pct_1000 / 1000;
    for (int s = 0; s <= max_step; s++) {
        int px = x0 + (x1 - x0) * s / steps;
        int py = y0 + (y1 - y0) * s / steps;
        if ((s & 1) == 0) draw_glow_disk(buf, w, h, px, py, core_r + 5, glow_col, 42 * alpha_scale / 255);
        draw_glow_disk(buf, w, h, px, py, core_r, core_col, alpha_scale);
    }
    if (pct_1000 > 5 && pct_1000 < 1000) {
        int hx = x0 + (x1 - x0) * max_step / steps;
        int hy = y0 + (y1 - y0) * max_step / steps;
        draw_glow_disk(buf, w, h, hx, hy, core_r + 8, 0xFFFFFFFFU, alpha_scale);
    }
}

static void draw_str_clip(uint32_t *buf, int w, int h, int x, int y, int scale,
                          uint32_t c_left, uint32_t c_right, const char *s, int clip_x_max, int alpha) {
    int cx = x;
    int total_chars = (int)strlen(s);
    int total_w = total_chars > 0 ? total_chars * 6 * scale : 1;
    while (*s) {
        const uint8_t *g = FONT5X7[glyph_idx(*s++)];
        for (int c = 0; c < 5; c++) {
            for (int r = 0; r < 7; r++) {
                if (g[c] & (1 << r)) {
                    for (int sy = 0; sy < scale; sy++) {
                        int py = y + r * scale + sy;
                        if (py < 0 || py >= h) continue;
                        for (int sx = 0; sx < scale; sx++) {
                            int px = cx + c * scale + sx;
                            if (px >= 0 && px < w && px <= clip_x_max) {
                                uint32_t col = lerp_col(c_left, c_right, px - x, total_w);
                                buf[py * w + px] = blend_pixel(buf[py * w + px], col, alpha);
                            }
                        }
                    }
                }
            }
        }
        cx += 6 * scale;
    }
}

static void render_cinematic(uint32_t *back, uint32_t *fb, int stride_px, int w, int h,
                             int stage, int anim_pct, int reduced_motion) {
    const uint32_t void_bg = 0xFF070A12U;
    const uint32_t cyan = 0xFF00F0FFU, violet = 0xFFA855F7U, green = 0xFF2DFF9EU, amber = 0xFFF59E0BU;
    const uint32_t txt = 0xFFF1F5FFU, muted = 0xFF94A3B8U;

    if (anim_pct < 0) anim_pct = 0;
    if (anim_pct > 100) anim_pct = 100;

    int fade_alpha = 255;
    if (stage == 5) {
        fade_alpha = reduced_motion ? 255 : (255 * (100 - anim_pct) / 100);
    }

    int dcx = w / 2;
    int dcy = (h / 2) - 52;
    int R = (h < 600) ? 72 : 96;

    /* 1. Radial Obsidian Neon Gradient Bloom */
    int bloom_r = 0;
    if (reduced_motion) {
        bloom_r = 0;
    } else if (stage == 1) {
        bloom_r = 80 + anim_pct;
    } else if (stage == 2) {
        bloom_r = 180 + anim_pct * 2;
    } else {
        bloom_r = 380;
    }

    int bloom_r2 = bloom_r * bloom_r + 1;
    for (int y = 0; y < h; y++) {
        int dy = y - dcy;
        int dy2 = dy * dy;
        for (int x = 0; x < w; x++) {
            uint32_t px_col = void_bg;
            if (!reduced_motion && bloom_r > 0) {
                int dx = x - dcx;
                int d2 = dx * dx + dy2;
                if (d2 < bloom_r2) {
                    int norm = (bloom_r2 - d2) * 255 / bloom_r2;
                    int strength = norm * norm / 255;
                    uint32_t aura = lerp_col(0xFF0B2940U, 0xFF22133AU, dx + bloom_r, 2 * bloom_r);
                    px_col = lerp_col(void_bg, aura, strength * fade_alpha / 255, 255);
                }
            }
            back[y * w + x] = px_col;
        }
    }

    /* 2. KAIN Diamond Self-Drawing Stroke (Clockwise: Top -> Right -> Bottom -> Left -> Top) */
    int stroke_total = reduced_motion ? 4000 : ((stage == 1) ? (anim_pct * 40) : 4000);
    int vx[5] = { dcx, dcx + R, dcx, dcx - R, dcx };
    int vy[5] = { dcy - R, dcy, dcy + R, dcy, dcy - R };
    for (int edge = 0; edge < 4; edge++) {
        int seg_pct = stroke_total - edge * 1000;
        if (seg_pct > 0) {
            uint32_t ec = (edge < 2) ? cyan : violet;
            draw_neon_seg(back, w, h, vx[edge], vy[edge], vx[edge + 1], vy[edge + 1],
                          seg_pct, reduced_motion ? 2 : 3, ec, ec, fade_alpha);
        }
    }

    /* Inner geometric diamond facet (stages >= 2) */
    int facet_total = reduced_motion ? 4000 : ((stage == 1) ? 0 : (stage == 2 ? anim_pct * 40 : 4000));
    int ir = R * 56 / 100;
    int ivx[5] = { dcx, dcx + ir, dcx, dcx - ir, dcx };
    int ivy[5] = { dcy - ir, dcy, dcy + ir, dcy, dcy - ir };
    for (int edge = 0; edge < 4; edge++) {
        int seg_pct = facet_total - edge * 1000;
        if (seg_pct > 0) {
            draw_neon_seg(back, w, h, ivx[edge], ivy[edge], ivx[edge + 1], ivy[edge + 1],
                          seg_pct, 2, green, cyan, fade_alpha * 200 / 255);
        }
    }

    /* 3. Wordmark Reveal ("KAIN_OS") with sweep clip */
    const char *wm = "KAIN_OS";
    int wm_scale = 5;
    int wm_w = (int)strlen(wm) * 6 * wm_scale;
    int wm_x = dcx - wm_w / 2;
    int wm_y = dcy + R + 28;
    int reveal_x = w;
    if (!reduced_motion) {
        if (stage <= 1) reveal_x = wm_x - 1;
        else if (stage == 2) reveal_x = wm_x + wm_w * anim_pct / 200;
        else if (stage == 3) reveal_x = wm_x + wm_w * (50 + anim_pct / 2) / 100;
        else reveal_x = wm_x + wm_w + 10;
    }
    if (reveal_x >= wm_x) {
        draw_str_clip(back, w, h, wm_x, wm_y, wm_scale, cyan, violet, wm, reveal_x, fade_alpha);
        if (!reduced_motion && stage >= 2 && stage <= 3 && reveal_x < wm_x + wm_w) {
            draw_glow_disk(back, w, h, reveal_x, wm_y + 17, 6, 0xFFFFFFFFU, fade_alpha);
        }
    }

    /* 4. Stage Progress Tied to Real Boot Stages (sleek hairline arc/line, no chunky bar) */
    const char *titles[5] = {
        "STAGE 1/4: KERNEL & LIVE OVERLAYFS ROOT",
        "STAGE 2/4: KERNEL SECURITY (LANDLOCK & NFTABLES)",
        "STAGE 3/4: HARDWARE DAEMONS (DBUS / IWD / PIPEWIRE)",
        "STAGE 4/4: WAYLAND COMPOSITOR & KAIN SHELL READY",
        "HANDOFF: ENTERING WAYLAND SHELL"
    };
    int t_idx = (stage >= 1 && stage <= 5) ? (stage - 1) : 0;
    int tw = (int)strlen(titles[t_idx]) * 6 * 2;
    int tx = (w - tw) / 2;
    if (tx < 16) tx = 16;
    draw_str_clip(back, w, h, tx, wm_y + 52, 2, txt, txt, titles[t_idx], w, fade_alpha);

    int sub_pct = (stage >= 5) ? 100 : ((stage - 1) * 25 + anim_pct / 4);
    if (reduced_motion && stage <= 4) sub_pct = stage * 25;
    char status_line[96];
    if (reduced_motion) {
        snprintf(status_line, sizeof(status_line), "BOOT %d%%  |  REDUCED MOTION FALLBACK ACTIVE", sub_pct);
    } else if (stage == 5) {
        snprintf(status_line, sizeof(status_line), "100%% READY  |  DISSOLVING INTO OBSIDIAN SHELL");
    } else {
        snprintf(status_line, sizeof(status_line), "OBSIDIAN NEON SEQUENCE  |  BOOT PROGRESS %d%%", sub_pct);
    }
    int sw = (int)strlen(status_line) * 6;
    draw_str_clip(back, w, h, (w - sw) / 2, wm_y + 80, 1, muted, green, status_line, w, fade_alpha);

    /* Sleek 2px hairline indicator under subtitle */
    int line_w = 340;
    int lx0 = (w - line_w) / 2;
    int ly = wm_y + 98;
    for (int i = 0; i < line_w; i++) {
        uint32_t c = (i < line_w * sub_pct / 100) ? lerp_col(cyan, green, i, line_w) : 0xFF1A243DU;
        back[ly * w + lx0 + i] = blend_pixel(back[ly * w + lx0 + i], c, fade_alpha);
        back[(ly + 1) * w + lx0 + i] = blend_pixel(back[(ly + 1) * w + lx0 + i], c, fade_alpha);
    }
    (void)amber;

    /* Atomic blit to /dev/fb0 */
    for (int y = 0; y < h; y++) {
        memcpy(fb + y * stride_px, back + y * w, (size_t)w * sizeof(uint32_t));
    }
}

static int read_stage_file(void) {
    FILE *f = fopen("/run/kain-boot-stage", "r");
    if (!f) return 1;
    char buf[32];
    int s = 1;
    if (fgets(buf, sizeof(buf), f)) {
        if (strncmp(buf, "fade", 4) == 0) s = 5;
        else s = atoi(buf);
    }
    fclose(f);
    if (s < 1) s = 1;
    if (s > 5) s = 5;
    return s;
}

static int detect_reduced_motion(int flag_arg) {
    if (flag_arg) return 1;
    const char *env = getenv("KAIN_REDUCED_MOTION");
    if (env && strcmp(env, "1") == 0) return 1;
    if (access("/etc/kain/reduced_motion", F_OK) == 0) return 1;
    if (access("/run/kain-reduced-motion", F_OK) == 0) return 1;
    return 0;
}

int main(int argc, char **argv) {
    int stage = 0;
    int anim_pct = 100;
    int watch = 0;
    int rm_arg = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--stage=fade") == 0) stage = 5;
        else if (strncmp(argv[i], "--stage=", 8) == 0) stage = atoi(argv[i] + 8);
        else if (strncmp(argv[i], "--anim-pct=", 11) == 0) anim_pct = atoi(argv[i] + 11);
        else if (strcmp(argv[i], "--watch") == 0) watch = 1;
        else if (strcmp(argv[i], "--reduced-motion") == 0) rm_arg = 1;
    }
    int reduced = detect_reduced_motion(rm_arg);

    int fd = open("/dev/fb0", O_RDWR);
    if (fd < 0) {
        perror("open /dev/fb0");
        return 1;
    }
    struct fb_var_screeninfo vinfo;
    struct fb_fix_screeninfo finfo;
    if (ioctl(fd, FBIOGET_VSCREENINFO, &vinfo) < 0 || ioctl(fd, FBIOGET_FSCREENINFO, &finfo) < 0) {
        perror("fb ioctl");
        close(fd);
        return 1;
    }
    size_t sz = finfo.smem_len;
    uint32_t *fb = mmap(NULL, sz, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (fb == MAP_FAILED) {
        perror("mmap fb0");
        close(fd);
        return 1;
    }
    int stride_px = (int)(finfo.line_length / 4);
    int w = (int)vinfo.xres, h = (int)vinfo.yres;
    uint32_t *back = malloc((size_t)w * (size_t)h * sizeof(uint32_t));
    if (!back) {
        munmap(fb, sz);
        close(fd);
        return 1;
    }

    if (watch) {
        int last = -1;
        for (int i = 0; i < 300; i++) {
            int cur = read_stage_file();
            if (cur != last) {
                if (reduced) {
                    render_cinematic(back, fb, stride_px, w, h, cur, 100, 1);
                } else {
                    for (int p = 20; p <= 100; p += 20) {
                        render_cinematic(back, fb, stride_px, w, h, cur, p, 0);
                        usleep(35000);
                    }
                }
                last = cur;
            }
            if (cur >= 5) break;
            usleep(80000);
        }
    } else {
        if (stage == 0) stage = read_stage_file();
        render_cinematic(back, fb, stride_px, w, h, stage, anim_pct, reduced);
        printf("KAIN_SPLASH stage=%s anim_pct=%d reduced_motion=%d size=%dx%d\n",
               stage == 5 ? "fade" : (stage == 1 ? "1" : stage == 2 ? "2" : stage == 3 ? "3" : "4"),
               anim_pct, reduced, w, h);
    }

    free(back);
    munmap(fb, sz);
    close(fd);
    return 0;
}
