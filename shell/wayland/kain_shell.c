/*
 * kain_shell.c — KAIN_OS Responsive Native Wayland Shell Client
 * Connects to kain-compositor over Wayland (wl_compositor, wl_shm, xdg_wm_base, wl_output, wl_seat),
 * dynamically handles xdg_toplevel::configure resizes (reallocating SHM buffers seamlessly),
 * detects form factor (Phone / Tablet / Laptop) from viewport + input/cmdline signals,
 * and renders non-overlapping Obsidian Neon UI with strict self-checked bounds assertions.
 * SPDX-License-Identifier: Apache-2.0
 */

#define _POSIX_C_SOURCE 200809L
#define _DEFAULT_SOURCE

#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/utsname.h>
#include <unistd.h>

#include <wayland-client.h>
#include "xdg-shell-client-protocol.h"

/* Obsidian Neon design tokens */
#define COL_BG_TOP      0xFF070B14u
#define COL_BG_BOT      0xFF0D1426u
#define COL_PANEL       0xFF111A2Eu
#define COL_PANEL_ALT   0xFF152038u
#define COL_BORDER      0xFF233554u
#define COL_CYAN        0xFF00F0FFu
#define COL_SKY         0xFF38BDF8u
#define COL_GREEN       0xFF10B981u
#define COL_PURPLE      0xFFA855F7u
#define COL_AMBER       0xFFF59E0Bu
#define COL_TEXT        0xFFF1F5F9u
#define COL_MUTED       0xFF94A3B8u
#define COL_DOCK        0xFF0B1221u

typedef enum {
    PROFILE_PHONE = 0,  /* Pulse: single pane, 4-col grid, bottom dock */
    PROFILE_TABLET = 1, /* Slate: wider grid, two-pane workspace, bottom dock */
    PROFILE_LAPTOP = 2, /* Horizon: top bar (Horizon/Pulse/Slate), 3 cards, dock */
} device_profile_t;

typedef struct {
    int x, y, w, h;
    char name[32];
} layout_rect_t;

struct shell_state {
    struct wl_display *display;
    struct wl_registry *registry;
    struct wl_compositor *compositor;
    struct wl_shm *shm;
    struct xdg_wm_base *wm_base;
    struct wl_output *output;
    struct wl_seat *seat;
    struct wl_surface *surface;
    struct xdg_surface *xdg_surface;
    struct xdg_toplevel *xdg_toplevel;
    int width;
    int height;
    int pending_w;
    int pending_h;
    int out_w;
    int out_h;
    bool has_touch;
    bool has_kbd;
    bool has_pointer;
    bool configured;
    bool running;
    void *shm_data;
    struct wl_buffer *buffer;
    size_t shm_size;
    layout_rect_t rects[64];
    int rect_count;
    int clip_count;
    int overlap_count;
};

/* Compact 5x7 ASCII bitmap font (32..126) */
static const uint8_t FONT5X7[95][5] = {
    {0x00,0x00,0x00,0x00,0x00}, /*   */ {0x00,0x00,0x5F,0x00,0x00}, /* ! */
    {0x00,0x07,0x00,0x07,0x00}, /* " */ {0x14,0x7F,0x14,0x7F,0x14}, /* # */
    {0x24,0x2A,0x7F,0x2A,0x12}, /* $ */ {0x23,0x13,0x08,0x64,0x62}, /* % */
    {0x36,0x49,0x55,0x22,0x50}, /* & */ {0x00,0x05,0x03,0x00,0x00}, /* ' */
    {0x00,0x1C,0x22,0x41,0x00}, /* ( */ {0x00,0x41,0x22,0x1C,0x00}, /* ) */
    {0x14,0x08,0x3E,0x08,0x14}, /* * */ {0x08,0x08,0x3E,0x08,0x08}, /* + */
    {0x00,0x50,0x30,0x00,0x00}, /* , */ {0x08,0x08,0x08,0x08,0x08}, /* - */
    {0x00,0x60,0x60,0x00,0x00}, /* . */ {0x20,0x10,0x08,0x04,0x02}, /* / */
    {0x3E,0x51,0x49,0x45,0x3E}, /* 0 */ {0x00,0x42,0x7F,0x40,0x00}, /* 1 */
    {0x42,0x61,0x51,0x49,0x46}, /* 2 */ {0x21,0x41,0x45,0x4B,0x31}, /* 3 */
    {0x18,0x14,0x12,0x7F,0x10}, /* 4 */ {0x27,0x45,0x45,0x45,0x39}, /* 5 */
    {0x3C,0x4A,0x49,0x49,0x30}, /* 6 */ {0x01,0x71,0x09,0x05,0x03}, /* 7 */
    {0x36,0x49,0x49,0x49,0x36}, /* 8 */ {0x06,0x49,0x49,0x29,0x1E}, /* 9 */
    {0x00,0x36,0x36,0x00,0x00}, /* : */ {0x00,0x56,0x36,0x00,0x00}, /* ; */
    {0x08,0x14,0x22,0x41,0x00}, /* < */ {0x14,0x14,0x14,0x14,0x14}, /* = */
    {0x00,0x41,0x22,0x14,0x08}, /* > */ {0x02,0x01,0x51,0x09,0x06}, /* ? */
    {0x32,0x49,0x79,0x41,0x3E}, /* @ */ {0x7E,0x11,0x11,0x11,0x7E}, /* A */
    {0x7F,0x49,0x49,0x49,0x36}, /* B */ {0x3E,0x41,0x41,0x41,0x22}, /* C */
    {0x7F,0x41,0x41,0x22,0x1C}, /* D */ {0x7F,0x49,0x49,0x49,0x41}, /* E */
    {0x7F,0x09,0x09,0x09,0x01}, /* F */ {0x3E,0x41,0x49,0x49,0x7A}, /* G */
    {0x7F,0x08,0x08,0x08,0x7F}, /* H */ {0x00,0x41,0x7F,0x41,0x00}, /* I */
    {0x20,0x40,0x41,0x3F,0x01}, /* J */ {0x7F,0x08,0x14,0x22,0x41}, /* K */
    {0x7F,0x40,0x40,0x40,0x40}, /* L */ {0x7F,0x02,0x0C,0x02,0x7F}, /* M */
    {0x7F,0x04,0x08,0x10,0x7F}, /* N */ {0x3E,0x41,0x41,0x41,0x3E}, /* O */
    {0x7F,0x09,0x09,0x09,0x06}, /* P */ {0x3E,0x41,0x51,0x21,0x5E}, /* Q */
    {0x7F,0x09,0x19,0x29,0x46}, /* R */ {0x46,0x49,0x49,0x49,0x31}, /* S */
    {0x01,0x01,0x7F,0x01,0x01}, /* T */ {0x3F,0x40,0x40,0x40,0x3F}, /* U */
    {0x1F,0x20,0x40,0x20,0x1F}, /* V */ {0x3F,0x40,0x38,0x40,0x3F}, /* W */
    {0x63,0x14,0x08,0x14,0x63}, /* X */ {0x07,0x08,0x70,0x08,0x07}, /* Y */
    {0x61,0x51,0x49,0x45,0x43}, /* Z */ {0x00,0x7F,0x41,0x41,0x00}, /* [ */
    {0x02,0x04,0x08,0x10,0x20}, /* \ */ {0x00,0x41,0x41,0x7F,0x00}, /* ] */
    {0x04,0x02,0x01,0x02,0x04}, /* ^ */ {0x40,0x40,0x40,0x40,0x40}, /* _ */
    {0x00,0x01,0x02,0x04,0x00}, /* ` */ {0x20,0x54,0x54,0x54,0x78}, /* a */
    {0x7F,0x48,0x44,0x44,0x38}, /* b */ {0x38,0x44,0x44,0x44,0x20}, /* c */
    {0x38,0x44,0x44,0x48,0x7F}, /* d */ {0x38,0x54,0x54,0x54,0x18}, /* e */
    {0x08,0x7E,0x09,0x01,0x02}, /* f */ {0x0C,0x52,0x52,0x52,0x3E}, /* g */
    {0x7F,0x08,0x04,0x04,0x78}, /* h */ {0x00,0x44,0x7D,0x40,0x00}, /* i */
    {0x20,0x40,0x44,0x3D,0x00}, /* j */ {0x7F,0x10,0x28,0x44,0x00}, /* k */
    {0x00,0x41,0x7F,0x40,0x00}, /* l */ {0x7C,0x04,0x18,0x04,0x78}, /* m */
    {0x7C,0x08,0x04,0x04,0x78}, /* n */ {0x38,0x44,0x44,0x44,0x38}, /* o */
    {0x7C,0x14,0x14,0x14,0x08}, /* p */ {0x08,0x14,0x14,0x18,0x7C}, /* q */
    {0x7C,0x08,0x04,0x04,0x08}, /* r */ {0x48,0x54,0x54,0x54,0x20}, /* s */
    {0x04,0x3F,0x44,0x40,0x20}, /* t */ {0x3C,0x40,0x40,0x20,0x7C}, /* u */
    {0x1C,0x20,0x40,0x20,0x1C}, /* v */ {0x3C,0x40,0x30,0x40,0x3C}, /* w */
    {0x44,0x28,0x10,0x28,0x44}, /* x */ {0x0C,0x50,0x50,0x50,0x3C}, /* y */
    {0x44,0x64,0x54,0x4C,0x44}, /* z */ {0x00,0x08,0x36,0x41,0x00}, /* { */
    {0x00,0x00,0x7F,0x00,0x00}, /* | */ {0x00,0x41,0x36,0x08,0x00}, /* } */
    {0x08,0x04,0x08,0x10,0x08}, /* ~ */
};

static uint32_t blend_argb(uint32_t dst, uint32_t src, uint8_t alpha) {
    uint32_t rb_d = dst & 0x00FF00FFu;
    uint32_t g_d  = dst & 0x0000FF00u;
    uint32_t rb_s = src & 0x00FF00FFu;
    uint32_t g_s  = src & 0x0000FF00u;
    uint32_t rb = ((rb_s * alpha + rb_d * (255u - alpha)) >> 8) & 0x00FF00FFu;
    uint32_t g  = ((g_s  * alpha + g_d  * (255u - alpha)) >> 8) & 0x0000FF00u;
    return 0xFF000000u | rb | g;
}

static void draw_rect(uint32_t *px, int w, int h, int x, int y, int rw, int rh, uint32_t col) {
    int x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y;
    int x1 = x + rw > w ? w : x + rw;
    int y1 = y + rh > h ? h : y + rh;
    for (int j = y0; j < y1; j++) {
        uint32_t *row = px + j * w;
        for (int i = x0; i < x1; i++) row[i] = col;
    }
}

static void draw_round_rect(uint32_t *px, int w, int h, int x, int y, int rw, int rh, int r, uint32_t col, uint32_t border) {
    int x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y;
    int x1 = x + rw > w ? w : x + rw;
    int y1 = y + rh > h ? h : y + rh;
    for (int j = y0; j < y1; j++) {
        for (int i = x0; i < x1; i++) {
            int dx = 0, dy = 0;
            if (i < x + r) dx = (x + r) - i;
            else if (i >= x + rw - r) dx = i - (x + rw - r - 1);
            if (j < y + r) dy = (y + r) - j;
            else if (j >= y + rh - r) dy = j - (y + rh - r - 1);
            int d2 = dx * dx + dy * dy;
            if (dx > 0 && dy > 0 && d2 > r * r) continue;
            bool is_edge = (i == x || i == x + rw - 1 || j == y || j == y + rh - 1 ||
                           (dx > 0 && dy > 0 && d2 >= (r - 1) * (r - 1)));
            px[j * w + i] = is_edge ? border : col;
        }
    }
}

static void draw_text_fit(uint32_t *px, int w, int h, int x, int y, int scale, uint32_t col, const char *txt, int max_w) {
    char buf[128];
    int len = (int)strlen(txt);
    int char_w = 6 * scale;
    int max_chars = (max_w > 0 && char_w > 0) ? (max_w / char_w) : len;
    if (len > max_chars && max_chars >= 3) {
        int keep = max_chars - 2;
        if (keep > (int)sizeof(buf) - 3) keep = (int)sizeof(buf) - 3;
        memcpy(buf, txt, (size_t)keep);
        buf[keep] = '.';
        buf[keep + 1] = '.';
        buf[keep + 2] = '\0';
        txt = buf;
    } else if (len > max_chars && max_chars > 0) {
        int keep = max_chars;
        if (keep > (int)sizeof(buf) - 1) keep = (int)sizeof(buf) - 1;
        memcpy(buf, txt, (size_t)keep);
        buf[keep] = '\0';
        txt = buf;
    } else if (max_chars <= 0) {
        return;
    }

    int cx = x;
    for (; *txt; txt++) {
        unsigned char c = (unsigned char)*txt;
        if (c < 32 || c > 126) c = '?';
        const uint8_t *g = FONT5X7[c - 32];
        for (int col_i = 0; col_i < 5; col_i++) {
            uint8_t bits = g[col_i];
            for (int row_i = 0; row_i < 7; row_i++) {
                if (bits & (1u << row_i)) {
                    draw_rect(px, w, h, cx + col_i * scale, y + row_i * scale, scale, scale, col);
                }
            }
        }
        cx += char_w;
    }
}

static void draw_backdrop(uint32_t *px, int w, int h) {
    for (int j = 0; j < h; j++) {
        uint8_t t = (uint8_t)((j * 255) / (h > 1 ? h - 1 : 1));
        uint32_t base = blend_argb(COL_BG_TOP, COL_BG_BOT, t);
        for (int i = 0; i < w; i++) {
            uint32_t c = base;
            int dx1 = i - (w / 4), dy1 = j - (h / 3);
            int d1 = (dx1 * dx1 + dy1 * dy1) / 3000;
            if (d1 < 90) c = blend_argb(c, 0xFF0A3248u, (uint8_t)((90 - d1) / 2));
            int dx2 = i - (3 * w / 4), dy2 = j - (2 * h / 3);
            int d2 = (dx2 * dx2 + dy2 * dy2) / 3200;
            if (d2 < 85) c = blend_argb(c, 0xFF281242u, (uint8_t)((85 - d2) / 2));
            px[j * w + i] = c;
        }
    }
}

static void layout_reset(struct shell_state *st) {
    st->rect_count = 0;
    st->clip_count = 0;
    st->overlap_count = 0;
}

static void layout_track(struct shell_state *st, const char *name, int x, int y, int rw, int rh) {
    if (x < 0 || y < 0 || rw <= 0 || rh <= 0 || x + rw > st->width || y + rh > st->height) {
        st->clip_count++;
        fprintf(stderr, "[kain-shell][LAYOUT_CLIP] rect=%s (%d,%d %dx%d) outside %dx%d\n",
                name, x, y, rw, rh, st->width, st->height);
    }
    if (st->rect_count < 64) {
        layout_rect_t *r = &st->rects[st->rect_count++];
        r->x = x; r->y = y; r->w = rw; r->h = rh;
        snprintf(r->name, sizeof(r->name), "%s", name);
    }
}

static void layout_verify_peers(struct shell_state *st, const char *profile_name) {
    for (int i = 0; i < st->rect_count; i++) {
        for (int j = i + 1; j < st->rect_count; j++) {
            layout_rect_t *a = &st->rects[i];
            layout_rect_t *b = &st->rects[j];
            bool ov = !(a->x + a->w <= b->x || b->x + b->w <= a->x ||
                        a->y + a->h <= b->y || b->y + b->h <= a->y);
            if (ov) {
                st->overlap_count++;
                fprintf(stderr, "[kain-shell][LAYOUT_OVERLAP] %s (%d,%d %dx%d) vs %s (%d,%d %dx%d)\n",
                        a->name, a->x, a->y, a->w, a->h, b->name, b->x, b->y, b->w, b->h);
            }
        }
    }
    FILE *rf = fopen("/tmp/kain-shell-layout.report", "w");
    if (rf) {
        fprintf(rf, "KAIN_SHELL_LAYOUT profile=%s size=%dx%d rects=%d clips=%d overlaps=%d\n",
                profile_name, st->width, st->height, st->rect_count, st->clip_count, st->overlap_count);
        fclose(rf);
    }
    fprintf(stderr, "[kain-shell] KAIN_SHELL_LAYOUT profile=%s size=%dx%d rects=%d clips=%d overlaps=%d\n",
            profile_name, st->width, st->height, st->rect_count, st->clip_count, st->overlap_count);
}

static bool proc_running(const char *comm_prefix) {
    DIR *d = opendir("/proc");
    if (!d) return false;
    struct dirent *de;
    bool found = false;
    while ((de = readdir(d)) != NULL) {
        if (!isdigit((unsigned char)de->d_name[0])) continue;
        char path[320], buf[256];
        snprintf(path, sizeof(path), "/proc/%s/comm", de->d_name);
        FILE *f = fopen(path, "r");
        if (f) {
            if (fgets(buf, sizeof(buf), f) && strncmp(buf, comm_prefix, strlen(comm_prefix)) == 0) {
                found = true;
            }
            fclose(f);
        }
        if (!found) {
            snprintf(path, sizeof(path), "/proc/%s/exe", de->d_name);
            ssize_t len = readlink(path, buf, sizeof(buf) - 1);
            if (len > 0) {
                buf[len] = '\0';
                if (strstr(buf, comm_prefix) != NULL) found = true;
            }
        }
        if (found) break;
    }
    closedir(d);
    return found;
}

/* Device-detection weighted classifier following KAIN_OS device_detector design */
static device_profile_t detect_profile(const struct shell_state *st) {
    int score_phone = 0, score_tablet = 0, score_laptop = 0;

    /* Check explicit kernel/env override first */
    const char *env_prof = getenv("KAIN_PROFILE");
    if (!env_prof) {
        static char cmd_buf[512];
        FILE *cf = fopen("/proc/cmdline", "r");
        if (cf) {
            if (fgets(cmd_buf, sizeof(cmd_buf), cf)) {
                if (strstr(cmd_buf, "KAIN_PROFILE=phone")) score_phone += 25;
                else if (strstr(cmd_buf, "KAIN_PROFILE=tablet")) score_tablet += 40;
                else if (strstr(cmd_buf, "KAIN_PROFILE=desktop") || strstr(cmd_buf, "KAIN_PROFILE=laptop")) score_laptop += 25;
            }
            fclose(cf);
        }
    } else {
        if (strcmp(env_prof, "phone") == 0) score_phone += 25;
        else if (strcmp(env_prof, "tablet") == 0) score_tablet += 40;
        else if (strcmp(env_prof, "desktop") == 0 || strcmp(env_prof, "laptop") == 0) score_laptop += 25;
    }

    int w = st->width, h = st->height;
    /* Geometry & aspect signals matching 390x844, 768x1280, 820x1180, 1180x820, 1366x768, 1920x1080 */
    if (w < 800 && h > w) {
        score_phone += 70;
    } else if (w <= 1220) {
        score_tablet += 70;
    } else {
        score_laptop += 70;
    }

    if (st->has_touch && !st->has_kbd) {
        score_phone += 20;
        score_tablet += 20;
    }
    if (st->has_kbd && st->has_pointer && w > 1220) {
        score_laptop += 25;
    }

    if (score_phone >= score_tablet && score_phone >= score_laptop) return PROFILE_PHONE;
    if (score_tablet >= score_phone && score_tablet >= score_laptop) return PROFILE_TABLET;
    return PROFILE_LAPTOP;
}

static void draw_app_tile(uint32_t *px, int w, int h, int x, int y, int tw, int th,
                          uint32_t accent, const char *tag, const char *label) {
    draw_round_rect(px, w, h, x, y, tw, th, 12, COL_PANEL_ALT, COL_BORDER);
    int icon_sz = (tw >= 130 && th >= 90) ? 36 : 24;
    int ix = x + (tw - icon_sz) / 2;
    int iy = y + (th >= 90 ? 12 : 8);
    draw_round_rect(px, w, h, ix, iy, icon_sz, icon_sz, 8, COL_PANEL, accent);
    int ts = (icon_sz >= 32) ? 2 : 1;
    int tag_w = (int)strlen(tag) * 6 * ts;
    draw_text_fit(px, w, h, ix + (icon_sz - tag_w) / 2, iy + (icon_sz - 7 * ts) / 2, ts, accent, tag, icon_sz - 4);
    int ls = (tw >= 115) ? 2 : 1;
    int lw = (int)strlen(label) * 6 * ls;
    int lx = x + (tw - lw) / 2;
    if (lx < x + 4) lx = x + 4;
    draw_text_fit(px, w, h, lx, y + th - (ls == 2 ? 22 : 14), ls, COL_TEXT, label, tw - 8);
}

static void render_phone(struct shell_state *st, uint32_t *px, const struct utsname *uts,
                         long mem_used_mb, long mem_total_mb, double uptime_s, int active_daemons) {
    int w = st->width, h = st->height;
    int pad = (w < 480) ? 10 : 16;
    int inner_w = w - 2 * pad;

    /* 1. Top Status Bar */
    int top_h = (w < 480) ? 38 : 44;
    draw_round_rect(px, w, h, pad, 10, inner_w, top_h, 12, COL_PANEL, COL_BORDER);
    layout_track(st, "top_bar", pad, 10, inner_w, top_h);
    int ts = (w < 480) ? 1 : 2;
    draw_text_fit(px, w, h, pad + 12, 10 + (top_h - 7 * ts) / 2, ts, COL_CYAN, "KAIN_OS PULSE", inner_w / 2);
    char stat_buf[48];
    snprintf(stat_buf, sizeof(stat_buf), "%ldM  %.0fs", mem_used_mb, uptime_s);
    int sw = (int)strlen(stat_buf) * 6 * ts;
    draw_text_fit(px, w, h, w - pad - sw - 12, 10 + (top_h - 7 * ts) / 2, ts, COL_GREEN, stat_buf, inner_w / 2);

    /* 2. Single-Pane Live Telemetry Card */
    int card_y = 10 + top_h + 12;
    int card_h = (h >= 1000) ? 168 : 132;
    draw_round_rect(px, w, h, pad, card_y, inner_w, card_h, 14, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, pad, card_y, inner_w, 4, 2, COL_CYAN, COL_CYAN);
    layout_track(st, "phone_telemetry_card", pad, card_y, inner_w, card_h);

    int ls = (w < 500) ? 1 : 2;
    int row_step = (ls == 2) ? 26 : 18;
    draw_text_fit(px, w, h, pad + 14, card_y + 14, ls, COL_CYAN, "PULSE MOBILE  |  WAYLAND", inner_w - 28);
    char kbuf[96];
    snprintf(kbuf, sizeof(kbuf), "Kernel: %s %s (%dx%d)", uts->release, uts->machine, w, h);
    draw_text_fit(px, w, h, pad + 14, card_y + 14 + row_step, ls, COL_TEXT, kbuf, inner_w - 28);
    char sbuf[96];
    snprintf(sbuf, sizeof(sbuf), "Daemons: %d/5 ACTIVE  |  Mem %ld/%ldMB", active_daemons, mem_used_mb, mem_total_mb);
    draw_text_fit(px, w, h, pad + 14, card_y + 14 + row_step * 2, ls, COL_GREEN, sbuf, inner_w - 28);
    draw_text_fit(px, w, h, pad + 14, card_y + 14 + row_step * 3, ls, COL_PURPLE,
                  "Security: Landlock v3 + Seccomp + nftables", inner_w - 28);

    /* 3. 4-Column App Grid */
    int dock_h = (w < 480) ? 58 : 66;
    int dock_y = h - dock_h - 12;
    int grid_y = card_y + card_h + 14;
    int grid_h = dock_y - grid_y - 14;
    int gap = (w < 480) ? 8 : 14;
    int cols = 4, rows = 3;
    int tile_w = (inner_w - (cols - 1) * gap) / cols;
    int tile_h = (grid_h - (rows - 1) * gap) / rows;
    if (tile_h > 112) tile_h = 112;

    const char *tags[12] = {"FL","SH","ST","WB","PH","MS","NT","LD","CL","MC","VD","PW"};
    const char *lbls[12] = {"FILES","SHELL","SETTINGS","WEB","PHONE","MSG","NET","SHIELD","CLOCK","MUSIC","MEDIA","POWER"};
    uint32_t accs[12] = {COL_CYAN,COL_SKY,COL_AMBER,COL_SKY,COL_GREEN,COL_GREEN,COL_CYAN,COL_PURPLE,COL_MUTED,COL_PURPLE,COL_AMBER,COL_GREEN};

    for (int r = 0; r < rows; r++) {
        for (int c = 0; c < cols; c++) {
            int idx = r * cols + c;
            int tx = pad + c * (tile_w + gap);
            int ty = grid_y + r * (tile_h + gap);
            char rname[24];
            snprintf(rname, sizeof(rname), "grid_%d", idx);
            draw_app_tile(px, w, h, tx, ty, tile_w, tile_h, accs[idx], tags[idx], lbls[idx]);
            layout_track(st, rname, tx, ty, tile_w, tile_h);
        }
    }

    /* 4. Bottom Dock */
    draw_round_rect(px, w, h, pad, dock_y, inner_w, dock_h, 16, COL_DOCK, COL_BORDER);
    layout_track(st, "dock", pad, dock_y, inner_w, dock_h);
    const char *dlbls[4] = {"PHONE", "MSG", "FILES", "SET"};
    uint32_t dcols[4] = {COL_GREEN, COL_SKY, COL_CYAN, COL_AMBER};
    int btn_gap = 8;
    int btn_w = (inner_w - 20 - 3 * btn_gap) / 4;
    int btn_s = (btn_w >= 110) ? 2 : 1;
    for (int i = 0; i < 4; i++) {
        int bx = pad + 10 + i * (btn_w + btn_gap);
        draw_round_rect(px, w, h, bx, dock_y + 8, btn_w, dock_h - 16, 10, COL_PANEL_ALT, dcols[i]);
        int lw = (int)strlen(dlbls[i]) * 6 * btn_s;
        draw_text_fit(px, w, h, bx + (btn_w - lw) / 2, dock_y + (dock_h - 7 * btn_s) / 2,
                      btn_s, dcols[i], dlbls[i], btn_w - 8);
    }
    layout_verify_peers(st, "PHONE_PULSE");
}

static void render_tablet(struct shell_state *st, uint32_t *px, const struct utsname *uts,
                          long mem_used_mb, long mem_total_mb, double uptime_s, bool *states) {
    int w = st->width, h = st->height;
    int pad = 16;
    int inner_w = w - 2 * pad;

    /* 1. Top Slate Bar */
    int top_h = 46;
    draw_round_rect(px, w, h, pad, 12, inner_w, top_h, 12, COL_PANEL, COL_BORDER);
    layout_track(st, "top_bar", pad, 12, inner_w, top_h);
    draw_text_fit(px, w, h, pad + 16, 28, 2, COL_CYAN, "KAIN_OS", 100);
    draw_text_fit(px, w, h, pad + 114, 28, 2, COL_PURPLE, "SLATE TABLET", 170);
    int cw = 300, cx = (w - cw) / 2;
    if (cx > pad + 290) {
        draw_round_rect(px, w, h, cx, 17, cw, 36, 18, 0xFF050811u, COL_PURPLE);
        draw_text_fit(px, w, h, cx + 22, 28, 2, COL_TEXT, "TWO-PANE | LANDLOCK", cw - 36);
    }
    char stat_buf[64];
    snprintf(stat_buf, sizeof(stat_buf), "MEM %ld/%ldM  UP %.0fs", mem_used_mb, mem_total_mb, uptime_s);
    draw_text_fit(px, w, h, w - pad - 245, 28, 2, COL_MUTED, stat_buf, 235);

    int dock_h = 62;
    int dock_y = h - dock_h - 14;
    int work_y = 12 + top_h + 14;
    int work_h = dock_y - work_y - 14;
    int gap = 16;

    const char *dnames[5] = {"kain-init (PID 1)", "kain-compositor", "kain-power", "kain-network", "kain-notifications"};
    const char *tags[8] = {"FL","SH","ST","WB","NT","LD","CL","VD"};
    const char *lbls[8] = {"FILES","SHELL","SETTINGS","WEB","NET","SHIELD","CLOCK","MEDIA"};
    uint32_t accs[8] = {COL_CYAN,COL_SKY,COL_AMBER,COL_SKY,COL_GREEN,COL_PURPLE,COL_MUTED,COL_AMBER};

    if (w >= h) {
        /* 1180x820 Landscape Tablet: Left Pane = Wider 4x2 App Grid, Right Pane = Split Telemetry + Daemons */
        int left_w = (inner_w - gap) / 2;
        int right_x = pad + left_w + gap;
        int right_w = inner_w - left_w - gap;

        draw_round_rect(px, w, h, pad, work_y, left_w, work_h, 16, COL_PANEL, COL_BORDER);
        draw_round_rect(px, w, h, pad, work_y, left_w, 4, 2, COL_CYAN, COL_CYAN);
        layout_track(st, "tablet_pane_left", pad, work_y, left_w, work_h);
        draw_text_fit(px, w, h, pad + 18, work_y + 18, 2, COL_CYAN, "SLATE WORKSPACE GRID", left_w - 36);

        int tgap = 10;
        int cols = 4, rows = 2;
        int tw = (left_w - 32 - (cols - 1) * tgap) / cols;
        int th = (work_h - 70 - tgap) / rows;
        if (th > 130) th = 130;
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                int idx = r * cols + c;
                draw_app_tile(px, w, h, pad + 16 + c * (tw + tgap), work_y + 52 + r * (th + tgap),
                              tw, th, accs[idx], tags[idx], lbls[idx]);
            }
        }

        int top_pane_h = (work_h - gap) / 2;
        int bot_pane_y = work_y + top_pane_h + gap;
        int bot_pane_h = work_h - top_pane_h - gap;

        draw_round_rect(px, w, h, right_x, work_y, right_w, top_pane_h, 16, COL_PANEL, COL_BORDER);
        draw_round_rect(px, w, h, right_x, work_y, right_w, 4, 2, COL_PURPLE, COL_PURPLE);
        layout_track(st, "tablet_pane_top_right", right_x, work_y, right_w, top_pane_h);
        draw_text_fit(px, w, h, right_x + 18, work_y + 18, 2, COL_PURPLE, "KERNEL & SECURITY", right_w - 36);
        char rb[96];
        snprintf(rb, sizeof(rb), "%s %s (%s)  %dx%d", uts->sysname, uts->release, uts->machine, w, h);
        draw_text_fit(px, w, h, right_x + 18, work_y + 54, 2, COL_TEXT, rb, right_w - 36);
        draw_text_fit(px, w, h, right_x + 18, work_y + 84, 2, COL_GREEN, "LSM: Landlock + Seccomp + nftables", right_w - 36);
        draw_text_fit(px, w, h, right_x + 18, work_y + 114, 2, COL_SKY, "Mode: Dual-Pane Touch Slate", right_w - 36);

        draw_round_rect(px, w, h, right_x, bot_pane_y, right_w, bot_pane_h, 16, COL_PANEL, COL_BORDER);
        draw_round_rect(px, w, h, right_x, bot_pane_y, right_w, 4, 2, COL_GREEN, COL_GREEN);
        layout_track(st, "tablet_pane_bot_right", right_x, bot_pane_y, right_w, bot_pane_h);
        draw_text_fit(px, w, h, right_x + 18, bot_pane_y + 18, 2, COL_GREEN, "SYSTEM DAEMONS (LIVE)", right_w - 36);
        for (int i = 0; i < 5; i++) {
            int ry = bot_pane_y + 52 + i * 38;
            if (ry + 32 > bot_pane_y + bot_pane_h - 8) break;
            draw_round_rect(px, w, h, right_x + 16, ry, right_w - 32, 32, 8, COL_PANEL_ALT, COL_BORDER);
            draw_text_fit(px, w, h, right_x + 28, ry + 9, 2, COL_TEXT, dnames[i], right_w - 135);
            draw_text_fit(px, w, h, right_x + right_w - 102, ry + 9, 2, states[i] ? COL_GREEN : COL_AMBER,
                          states[i] ? "ACTIVE" : "OFF", 84);
        }
    } else {
        /* 820x1180 Portrait Tablet: Top Two-Pane Cards + Bottom Wider 4x2 App Grid */
        int pane_w = (inner_w - gap) / 2;
        int pane_h = 290;
        draw_round_rect(px, w, h, pad, work_y, pane_w, pane_h, 16, COL_PANEL, COL_BORDER);
        draw_round_rect(px, w, h, pad, work_y, pane_w, 4, 2, COL_CYAN, COL_CYAN);
        layout_track(st, "tablet_pane_left", pad, work_y, pane_w, pane_h);
        draw_text_fit(px, w, h, pad + 16, work_y + 20, 2, COL_CYAN, "KERNEL & SLATE", pane_w - 32);
        char rb[96];
        snprintf(rb, sizeof(rb), "%s %s", uts->sysname, uts->release);
        draw_text_fit(px, w, h, pad + 16, work_y + 56, 2, COL_TEXT, rb, pane_w - 32);
        draw_text_fit(px, w, h, pad + 16, work_y + 84, 2, COL_MUTED, uts->machine, pane_w - 32);
        snprintf(rb, sizeof(rb), "Output: %dx%d", w, h);
        draw_text_fit(px, w, h, pad + 16, work_y + 118, 2, COL_GREEN, rb, pane_w - 32);
        draw_text_fit(px, w, h, pad + 16, work_y + 150, 2, COL_PURPLE, "Landlock v3 + Seccomp", pane_w - 32);
        draw_text_fit(px, w, h, pad + 16, work_y + 180, 2, COL_SKY, "Firewall: nftables", pane_w - 32);

        int rx = pad + pane_w + gap;
        draw_round_rect(px, w, h, rx, work_y, pane_w, pane_h, 16, COL_PANEL, COL_BORDER);
        draw_round_rect(px, w, h, rx, work_y, pane_w, 4, 2, COL_GREEN, COL_GREEN);
        layout_track(st, "tablet_pane_right", rx, work_y, pane_w, pane_h);
        draw_text_fit(px, w, h, rx + 16, work_y + 20, 2, COL_GREEN, "LIVE DAEMONS", pane_w - 32);
        for (int i = 0; i < 5; i++) {
            int ry = work_y + 56 + i * 44;
            draw_round_rect(px, w, h, rx + 12, ry, pane_w - 24, 36, 8, COL_PANEL_ALT, COL_BORDER);
            draw_text_fit(px, w, h, rx + 22, ry + 11, 2, COL_TEXT, dnames[i], pane_w - 116);
            draw_text_fit(px, w, h, rx + pane_w - 86, ry + 11, 2, states[i] ? COL_GREEN : COL_AMBER,
                          states[i] ? "ON" : "OFF", 60);
        }

        int grid_y = work_y + pane_h + gap;
        int grid_h = dock_y - grid_y - gap;
        draw_round_rect(px, w, h, pad, grid_y, inner_w, grid_h, 16, COL_PANEL, COL_BORDER);
        layout_track(st, "tablet_app_grid", pad, grid_y, inner_w, grid_h);
        draw_text_fit(px, w, h, pad + 18, grid_y + 16, 2, COL_SKY, "SLATE APPS (WIDER 4-COLUMN GRID)", inner_w - 36);
        int tgap = 14;
        int tw = (inner_w - 36 - 3 * tgap) / 4;
        int th = (grid_h - 68 - tgap) / 2;
        if (th > 150) th = 150;
        for (int r = 0; r < 2; r++) {
            for (int c = 0; c < 4; c++) {
                int idx = r * 4 + c;
                draw_app_tile(px, w, h, pad + 18 + c * (tw + tgap), grid_y + 50 + r * (th + tgap),
                              tw, th, accs[idx], tags[idx], lbls[idx]);
            }
        }
    }

    /* Bottom Dock */
    int dw = (inner_w < 730) ? inner_w : 730;
    int dx = (w - dw) / 2;
    draw_round_rect(px, w, h, dx, dock_y, dw, dock_h, 18, COL_DOCK, COL_BORDER);
    layout_track(st, "dock", dx, dock_y, dw, dock_h);
    const char *dock_items[5] = {"FILES", "SHELL", "NET", "SHIELD", "SETTINGS"};
    uint32_t dock_cols[5] = {COL_CYAN, COL_SKY, COL_GREEN, COL_PURPLE, COL_AMBER};
    int btn_w = (dw - 36 - 4 * 10) / 5;
    for (int i = 0; i < 5; i++) {
        int bx = dx + 18 + i * (btn_w + 10);
        draw_round_rect(px, w, h, bx, dock_y + 10, btn_w, 42, 10, COL_PANEL_ALT, dock_cols[i]);
        int lw = (int)strlen(dock_items[i]) * 12;
        int lx = bx + (btn_w - lw) / 2;
        if (lx < bx + 6) lx = bx + 6;
        draw_text_fit(px, w, h, lx, dock_y + 24, 2, dock_cols[i], dock_items[i], btn_w - 12);
    }
    layout_verify_peers(st, "TABLET_SLATE");
}

static void render_laptop(struct shell_state *st, uint32_t *px, const struct utsname *uts,
                          long mem_used_mb, long mem_total_mb, double uptime_s, bool *states) {
    int w = st->width, h = st->height;

    /* 1. Top Bar with Horizon / Pulse / Slate switcher */
    draw_round_rect(px, w, h, 16, 12, w - 32, 46, 12, COL_PANEL, COL_BORDER);
    layout_track(st, "top_bar", 16, 12, w - 32, 46);
    draw_text_fit(px, w, h, 32, 27, 2, COL_CYAN, "KAIN_OS", 100);
    draw_round_rect(px, w, h, 132, 20, 104, 30, 8, COL_PANEL_ALT, COL_CYAN);
    draw_text_fit(px, w, h, 142, 28, 2, COL_CYAN, "HORIZON", 90);
    draw_round_rect(px, w, h, 244, 20, 82, 30, 8, COL_PANEL_ALT, COL_BORDER);
    draw_text_fit(px, w, h, 255, 28, 2, COL_MUTED, "PULSE", 70);
    draw_round_rect(px, w, h, 334, 20, 82, 30, 8, COL_PANEL_ALT, COL_BORDER);
    draw_text_fit(px, w, h, 345, 28, 2, COL_MUTED, "SLATE", 70);

    int cw = 340, cx = (w - cw) / 2;
    if (cx > 430 && cx + cw < w - 340) {
        draw_round_rect(px, w, h, cx, 17, cw, 36, 18, 0xFF050811u, COL_CYAN);
        draw_round_rect(px, w, h, cx + 14, 29, 10, 10, 5, COL_GREEN, COL_GREEN);
        draw_text_fit(px, w, h, cx + 34, 28, 2, COL_TEXT, "wlroots DRM  |  LANDLOCK", cw - 44);
    }

    char stat_buf[96];
    snprintf(stat_buf, sizeof(stat_buf), "MEM %ld/%ld MB   UP %.1fs", mem_used_mb, mem_total_mb, uptime_s);
    draw_text_fit(px, w, h, w - 328, 29, 2, COL_MUTED, stat_buf, 300);

    /* 2. Desktop Windows Grid (3 cards bounded to w, h) */
    int card_y = 78;
    int dock_y = h - 76;
    int card_h = dock_y - card_y - 16;
    int gap = 20;
    int card_w = (w - 48 - 2 * gap) / 3;

    int c1x = 24;
    draw_round_rect(px, w, h, c1x, card_y, card_w, card_h, 16, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, c1x, card_y, card_w, 4, 2, COL_CYAN, COL_CYAN);
    layout_track(st, "laptop_win_kernel", c1x, card_y, card_w, card_h);
    draw_text_fit(px, w, h, c1x + 20, card_y + 24, 2, COL_CYAN, "KERNEL & DISPLAY", card_w - 40);
    draw_text_fit(px, w, h, c1x + 20, card_y + 56, 2, COL_TEXT, uts->sysname, card_w - 40);
    draw_text_fit(px, w, h, c1x + 20, card_y + 82, 2, COL_SKY, uts->release, card_w - 40);
    draw_text_fit(px, w, h, c1x + 20, card_y + 108, 2, COL_MUTED, uts->machine, card_w - 40);
    draw_text_fit(px, w, h, c1x + 20, card_y + 150, 2, COL_TEXT, "Compositor: kain-compositor", card_w - 40);
    draw_text_fit(px, w, h, c1x + 20, card_y + 178, 2, COL_MUTED, "Backend: DRM/KMS + libinput", card_w - 40);
    draw_text_fit(px, w, h, c1x + 20, card_y + 206, 2, COL_MUTED, "Shell: kain-shell (xdg-shell)", card_w - 40);
    char res_buf[64];
    snprintf(res_buf, sizeof(res_buf), "Output: %dx%d virtio-gpu", w, h);
    draw_text_fit(px, w, h, c1x + 20, card_y + 234, 2, COL_GREEN, res_buf, card_w - 40);

    int c2x = c1x + card_w + gap;
    draw_round_rect(px, w, h, c2x, card_y, card_w, card_h, 16, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, c2x, card_y, card_w, 4, 2, COL_GREEN, COL_GREEN);
    layout_track(st, "laptop_win_daemons", c2x, card_y, card_w, card_h);
    draw_text_fit(px, w, h, c2x + 20, card_y + 24, 2, COL_GREEN, "SYSTEM DAEMONS (LIVE)", card_w - 40);
    const char *names[5] = {"kain-init (PID 1)", "kain-compositor", "kain-power", "kain-network", "kain-notifications"};
    for (int i = 0; i < 5; i++) {
        int ry = card_y + 68 + i * 54;
        draw_round_rect(px, w, h, c2x + 18, ry, card_w - 36, 42, 10, COL_PANEL_ALT, COL_BORDER);
        draw_text_fit(px, w, h, c2x + 30, ry + 14, 2, COL_TEXT, names[i], card_w - 140);
        draw_text_fit(px, w, h, c2x + card_w - 104, ry + 14, 2, states[i] ? COL_GREEN : COL_AMBER,
                      states[i] ? "ACTIVE" : "OFF", 80);
    }

    int c3x = c2x + card_w + gap;
    draw_round_rect(px, w, h, c3x, card_y, card_w, card_h, 16, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, c3x, card_y, card_w, 4, 2, COL_PURPLE, COL_PURPLE);
    layout_track(st, "laptop_win_security", c3x, card_y, card_w, card_h);
    draw_text_fit(px, w, h, c3x + 20, card_y + 24, 2, COL_PURPLE, "SECURITY & SANDBOX", card_w - 40);
    draw_text_fit(px, w, h, c3x + 20, card_y + 68, 2, COL_TEXT, "LSM: Landlock + AppArmor", card_w - 40);
    draw_text_fit(px, w, h, c3x + 20, card_y + 98, 2, COL_TEXT, "Filter: Seccomp-BPF Enabled", card_w - 40);
    draw_text_fit(px, w, h, c3x + 20, card_y + 128, 2, COL_TEXT, "Firewall: nftables inet kain_shield", card_w - 40);
    draw_text_fit(px, w, h, c3x + 20, card_y + 158, 2, COL_TEXT, "Crypto: dm-verity + LUKS2 target", card_w - 40);
    draw_text_fit(px, w, h, c3x + 20, card_y + 210, 2, COL_SKY, "Telemetry: ZERO (Offline)", card_w - 40);
    draw_text_fit(px, w, h, c3x + 20, card_y + 240, 2, COL_GREEN, "Keys: User-Controlled", card_w - 40);

    /* 3. Bottom Desktop Dock */
    int dw = 730, dx = (w - dw) / 2;
    draw_round_rect(px, w, h, dx, dock_y, dw, 60, 18, COL_DOCK, COL_BORDER);
    layout_track(st, "dock", dx, dock_y, dw, 60);
    const char *dock_items[5] = {"FILES", "SHELL", "NET", "SHIELD", "SETTINGS"};
    uint32_t dock_cols[5] = {COL_CYAN, COL_SKY, COL_GREEN, COL_PURPLE, COL_AMBER};
    for (int i = 0; i < 5; i++) {
        int bx = dx + 22 + i * 140;
        draw_round_rect(px, w, h, bx, dock_y + 10, 126, 40, 10, COL_PANEL_ALT, dock_cols[i]);
        draw_text_fit(px, w, h, bx + 14, dock_y + 23, 2, dock_cols[i], dock_items[i], 104);
    }
    layout_verify_peers(st, "LAPTOP_HORIZON");
}

static void render_frame(struct shell_state *st) {
    uint32_t *px = (uint32_t *)st->shm_data;
    int w = st->width, h = st->height;
    draw_backdrop(px, w, h);
    layout_reset(st);

    struct utsname uts;
    uname(&uts);

    double uptime_s = 0.0;
    FILE *fu = fopen("/proc/uptime", "r");
    if (fu) { if (fscanf(fu, "%lf", &uptime_s) != 1) uptime_s = 0.0; fclose(fu); }

    long mem_total_kb = 0, mem_avail_kb = 0;
    FILE *fm = fopen("/proc/meminfo", "r");
    if (fm) {
        char line[128];
        while (fgets(line, sizeof(line), fm)) {
            if (sscanf(line, "MemTotal: %ld kB", &mem_total_kb) == 1) continue;
            if (sscanf(line, "MemAvailable: %ld kB", &mem_avail_kb) == 1) continue;
        }
        fclose(fm);
    }
    long mem_used_mb = (mem_total_kb - mem_avail_kb) / 1024;
    long mem_total_mb = mem_total_kb / 1024;

    bool states[5] = {
        proc_running("kain-init"),
        proc_running("kain-compositor"),
        proc_running("kain-power"),
        proc_running("kain-network"),
        proc_running("kain-notific"),
    };
    int active_cnt = 0;
    for (int i = 0; i < 5; i++) active_cnt += states[i] ? 1 : 0;

    device_profile_t prof = detect_profile(st);
    if (prof == PROFILE_PHONE) {
        render_phone(st, px, &uts, mem_used_mb, mem_total_mb, uptime_s, active_cnt);
    } else if (prof == PROFILE_TABLET) {
        render_tablet(st, px, &uts, mem_used_mb, mem_total_mb, uptime_s, states);
    } else {
        render_laptop(st, px, &uts, mem_used_mb, mem_total_mb, uptime_s, states);
    }
}

static int create_shm_file(size_t size) {
    char tpl[] = "/tmp/kain-shell-shm-XXXXXX";
    int fd = mkstemp(tpl);
    if (fd < 0) return -1;
    unlink(tpl);
    if (ftruncate(fd, (off_t)size) < 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static int ensure_shm_buffer(struct shell_state *st, int w, int h) {
    if (w < 240) w = 240;
    if (h < 240) h = 240;
    if (st->buffer && st->width == w && st->height == h) return 0;

    if (st->buffer) {
        wl_buffer_destroy(st->buffer);
        st->buffer = NULL;
    }
    if (st->shm_data) {
        munmap(st->shm_data, st->shm_size);
        st->shm_data = NULL;
    }

    int stride = w * 4;
    size_t sz = (size_t)stride * (size_t)h;
    int fd = create_shm_file(sz);
    if (fd < 0) return -1;
    void *data = mmap(NULL, sz, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) {
        close(fd);
        return -1;
    }
    struct wl_shm_pool *pool = wl_shm_create_pool(st->shm, fd, (int32_t)sz);
    struct wl_buffer *buf = wl_shm_pool_create_buffer(pool, 0, w, h, stride, WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);
    close(fd);

    st->width = w;
    st->height = h;
    st->shm_data = data;
    st->shm_size = sz;
    st->buffer = buf;
    return 0;
}

static void output_geometry(void *data, struct wl_output *out, int32_t x, int32_t y,
                            int32_t pw, int32_t ph, int32_t sub, const char *make,
                            const char *model, int32_t tf) {
    (void)data; (void)out; (void)x; (void)y; (void)pw; (void)ph;
    (void)sub; (void)make; (void)model; (void)tf;
}
static void output_mode(void *data, struct wl_output *out, uint32_t flags,
                        int32_t w, int32_t h, int32_t refresh) {
    (void)out; (void)refresh;
    struct shell_state *st = data;
    if ((flags & WL_OUTPUT_MODE_CURRENT) && w > 0 && h > 0) {
        st->out_w = w;
        st->out_h = h;
    }
}
static void output_done(void *data, struct wl_output *out) { (void)data; (void)out; }
static void output_scale(void *data, struct wl_output *out, int32_t factor) { (void)data; (void)out; (void)factor; }
static const struct wl_output_listener output_listener = {
    .geometry = output_geometry,
    .mode = output_mode,
    .done = output_done,
    .scale = output_scale,
};

static void seat_capabilities(void *data, struct wl_seat *seat, uint32_t caps) {
    (void)seat;
    struct shell_state *st = data;
    st->has_touch = (caps & WL_SEAT_CAPABILITY_TOUCH) != 0;
    st->has_kbd = (caps & WL_SEAT_CAPABILITY_KEYBOARD) != 0;
    st->has_pointer = (caps & WL_SEAT_CAPABILITY_POINTER) != 0;
}
static void seat_name(void *data, struct wl_seat *seat, const char *name) { (void)data; (void)seat; (void)name; }
static const struct wl_seat_listener seat_listener = {
    .capabilities = seat_capabilities,
    .name = seat_name,
};

static void xdg_wm_base_ping(void *data, struct xdg_wm_base *wm, uint32_t serial) {
    (void)data;
    xdg_wm_base_pong(wm, serial);
}
static const struct xdg_wm_base_listener wm_base_listener = { .ping = xdg_wm_base_ping };

static void xdg_surface_configure(void *data, struct xdg_surface *xs, uint32_t serial) {
    struct shell_state *st = data;
    xdg_surface_ack_configure(xs, serial);
    st->configured = true;

    int target_w = st->pending_w > 0 ? st->pending_w : (st->out_w > 0 ? st->out_w : st->width);
    int target_h = st->pending_h > 0 ? st->pending_h : (st->out_h > 0 ? st->out_h : st->height);
    if (ensure_shm_buffer(st, target_w, target_h) < 0) return;

    render_frame(st);
    wl_surface_attach(st->surface, st->buffer, 0, 0);
    wl_surface_damage_buffer(st->surface, 0, 0, st->width, st->height);
    wl_surface_commit(st->surface);
}
static const struct xdg_surface_listener xdg_surface_listener = { .configure = xdg_surface_configure };

static void xdg_toplevel_configure(void *data, struct xdg_toplevel *tl, int32_t w, int32_t h, struct wl_array *states) {
    (void)tl; (void)states;
    struct shell_state *st = data;
    if (w >= 240 && h >= 240) {
        st->pending_w = w;
        st->pending_h = h;
    }
}
static void xdg_toplevel_close(void *data, struct xdg_toplevel *tl) {
    (void)tl;
    ((struct shell_state *)data)->running = false;
}
static const struct xdg_toplevel_listener toplevel_listener = {
    .configure = xdg_toplevel_configure,
    .close = xdg_toplevel_close,
};

static void registry_global(void *data, struct wl_registry *reg, uint32_t name, const char *iface, uint32_t ver) {
    (void)ver;
    struct shell_state *st = data;
    if (strcmp(iface, wl_compositor_interface.name) == 0) {
        st->compositor = wl_registry_bind(reg, name, &wl_compositor_interface, 4);
    } else if (strcmp(iface, wl_shm_interface.name) == 0) {
        st->shm = wl_registry_bind(reg, name, &wl_shm_interface, 1);
    } else if (strcmp(iface, xdg_wm_base_interface.name) == 0) {
        st->wm_base = wl_registry_bind(reg, name, &xdg_wm_base_interface, 1);
        xdg_wm_base_add_listener(st->wm_base, &wm_base_listener, st);
    } else if (strcmp(iface, wl_output_interface.name) == 0 && !st->output) {
        st->output = wl_registry_bind(reg, name, &wl_output_interface, 2);
        wl_output_add_listener(st->output, &output_listener, st);
    } else if (strcmp(iface, wl_seat_interface.name) == 0 && !st->seat) {
        st->seat = wl_registry_bind(reg, name, &wl_seat_interface, 4);
        wl_seat_add_listener(st->seat, &seat_listener, st);
    }
}
static void registry_global_remove(void *data, struct wl_registry *reg, uint32_t name) {
    (void)data; (void)reg; (void)name;
}
static const struct wl_registry_listener registry_listener = {
    .global = registry_global,
    .global_remove = registry_global_remove,
};

int main(void) {
    struct shell_state st = { .width = 1280, .height = 720, .running = true };

    for (int i = 0; i < 20 && !st.display; i++) {
        st.display = wl_display_connect(NULL);
        if (!st.display) usleep(100000);
    }
    if (!st.display) {
        fprintf(stderr, "[kain-shell] Failed to connect to Wayland display\n");
        return 1;
    }

    st.registry = wl_display_get_registry(st.display);
    wl_registry_add_listener(st.registry, &registry_listener, &st);
    wl_display_roundtrip(st.display);
    wl_display_roundtrip(st.display); /* receive initial wl_output::mode and wl_seat::capabilities */

    if (!st.compositor || !st.shm || !st.wm_base) {
        fprintf(stderr, "[kain-shell] Missing Wayland globals\n");
        return 1;
    }

    int init_w = st.out_w > 0 ? st.out_w : 1280;
    int init_h = st.out_h > 0 ? st.out_h : 720;
    if (ensure_shm_buffer(&st, init_w, init_h) < 0) return 1;

    st.surface = wl_compositor_create_surface(st.compositor);
    st.xdg_surface = xdg_wm_base_get_xdg_surface(st.wm_base, st.surface);
    xdg_surface_add_listener(st.xdg_surface, &xdg_surface_listener, &st);
    st.xdg_toplevel = xdg_surface_get_toplevel(st.xdg_surface);
    xdg_toplevel_add_listener(st.xdg_toplevel, &toplevel_listener, &st);
    xdg_toplevel_set_title(st.xdg_toplevel, "KAIN_OS Shell");
    xdg_toplevel_set_app_id(st.xdg_toplevel, "org.kainos.shell");
    xdg_toplevel_set_maximized(st.xdg_toplevel);
    wl_surface_commit(st.surface);

    fprintf(stderr, "[kain-shell] Connected (output=%dx%d)\n", init_w, init_h);
    while (st.running && wl_display_dispatch(st.display) != -1) {
    }

    if (st.buffer) wl_buffer_destroy(st.buffer);
    if (st.shm_data) munmap(st.shm_data, st.shm_size);
    wl_display_disconnect(st.display);
    return 0;
}
