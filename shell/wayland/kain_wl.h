/*
 * kain_wl.h — Shared Native Wayland SHM UI, Typography, Layout Verifier & Input Helper
 * Zero-dependency client library shared by kain-shell, kain-settings, and kain-files.
 * SPDX-License-Identifier: Apache-2.0
 */

#ifndef KAIN_WL_H
#define KAIN_WL_H

#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#ifndef _DEFAULT_SOURCE
#define _DEFAULT_SOURCE
#endif

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#include <wayland-client.h>
#include "xdg-shell-client-protocol.h"

/* Obsidian Neon Design Tokens */
#define KCOL_BG_TOP      0xFF070B14u
#define KCOL_BG_BOT      0xFF0D1426u
#define KCOL_PANEL       0xFF111A2Eu
#define KCOL_PANEL_ALT   0xFF152038u
#define KCOL_BORDER      0xFF233554u
#define KCOL_CYAN        0xFF00F0FFu
#define KCOL_SKY         0xFF38BDF8u
#define KCOL_GREEN       0xFF10B981u
#define KCOL_PURPLE      0xFFA855F7u
#define KCOL_AMBER       0xFFF59E0Bu
#define KCOL_RED         0xFFEF4444u
#define KCOL_TEXT        0xFFF1F5F9u
#define KCOL_MUTED       0xFF94A3B8u
#define KCOL_DOCK        0xFF0B1221u

typedef struct {
    int x, y, w, h;
    char name[32];
} kain_rect_t;

typedef struct {
    int x, y, w, h;
    int id;
    char arg[64];
} kain_hitbox_t;

struct kain_wl_app;
typedef void (*kain_render_fn)(struct kain_wl_app *app, uint32_t *px, int w, int h);
typedef void (*kain_click_fn)(struct kain_wl_app *app, int hit_id, const char *arg);

struct kain_wl_app {
    struct wl_display *display;
    struct wl_registry *registry;
    struct wl_compositor *compositor;
    struct wl_shm *shm;
    struct xdg_wm_base *wm_base;
    struct wl_output *output;
    struct wl_seat *seat;
    struct wl_pointer *pointer;
    struct wl_surface *surface;
    struct xdg_surface *xdg_surface;
    struct xdg_toplevel *xdg_toplevel;

    int width, height;
    int pending_w, pending_h;
    int out_w, out_h;
    int ptr_x, ptr_y;
    bool running;
    bool configured;

    void *shm_data;
    struct wl_buffer *buffer;
    size_t shm_size;

    kain_rect_t rects[64];
    int rect_count;
    int clips;
    int overlaps;

    kain_hitbox_t hits[64];
    int hit_count;

    const char *app_id;
    const char *title;
    void *user_data;
    kain_render_fn on_render;
    kain_click_fn on_click;
};

static const uint8_t KWL_FONT5X7[95][5] = {
    {0x00,0x00,0x00,0x00,0x00}, {0x00,0x00,0x5F,0x00,0x00},
    {0x00,0x07,0x00,0x07,0x00}, {0x14,0x7F,0x14,0x7F,0x14},
    {0x24,0x2A,0x7F,0x2A,0x12}, {0x23,0x13,0x08,0x64,0x62},
    {0x36,0x49,0x55,0x22,0x50}, {0x00,0x05,0x03,0x00,0x00},
    {0x00,0x1C,0x22,0x41,0x00}, {0x00,0x41,0x22,0x1C,0x00},
    {0x14,0x08,0x3E,0x08,0x14}, {0x08,0x08,0x3E,0x08,0x08},
    {0x00,0x50,0x30,0x00,0x00}, {0x08,0x08,0x08,0x08,0x08},
    {0x00,0x60,0x60,0x00,0x00}, {0x20,0x10,0x08,0x04,0x02},
    {0x3E,0x51,0x49,0x45,0x3E}, {0x00,0x42,0x7F,0x40,0x00},
    {0x42,0x61,0x51,0x49,0x46}, {0x21,0x41,0x45,0x4B,0x31},
    {0x18,0x14,0x12,0x7F,0x10}, {0x27,0x45,0x45,0x45,0x39},
    {0x3C,0x4A,0x49,0x49,0x30}, {0x01,0x71,0x09,0x05,0x03},
    {0x36,0x49,0x49,0x49,0x36}, {0x06,0x49,0x49,0x29,0x1E},
    {0x00,0x36,0x36,0x00,0x00}, {0x00,0x56,0x36,0x00,0x00},
    {0x08,0x14,0x22,0x41,0x00}, {0x14,0x14,0x14,0x14,0x14},
    {0x00,0x41,0x22,0x14,0x08}, {0x02,0x01,0x51,0x09,0x06},
    {0x32,0x49,0x79,0x41,0x3E}, {0x7E,0x11,0x11,0x11,0x7E},
    {0x7F,0x49,0x49,0x49,0x36}, {0x3E,0x41,0x41,0x41,0x22},
    {0x7F,0x41,0x41,0x22,0x1C}, {0x7F,0x49,0x49,0x49,0x41},
    {0x7F,0x09,0x09,0x09,0x01}, {0x3E,0x41,0x49,0x49,0x7A},
    {0x7F,0x08,0x08,0x08,0x7F}, {0x00,0x41,0x7F,0x41,0x00},
    {0x20,0x40,0x41,0x3F,0x01}, {0x7F,0x08,0x14,0x22,0x41},
    {0x7F,0x40,0x40,0x40,0x40}, {0x7F,0x02,0x0C,0x02,0x7F},
    {0x7F,0x04,0x08,0x10,0x7F}, {0x3E,0x41,0x41,0x41,0x3E},
    {0x7F,0x09,0x09,0x09,0x06}, {0x3E,0x41,0x51,0x21,0x5E},
    {0x7F,0x09,0x19,0x29,0x46}, {0x46,0x49,0x49,0x49,0x31},
    {0x01,0x01,0x7F,0x01,0x01}, {0x3F,0x40,0x40,0x40,0x3F},
    {0x1F,0x20,0x40,0x20,0x1F}, {0x3F,0x40,0x38,0x40,0x3F},
    {0x63,0x14,0x08,0x14,0x63}, {0x07,0x08,0x70,0x08,0x07},
    {0x61,0x51,0x49,0x45,0x43}, {0x00,0x7F,0x41,0x41,0x00},
    {0x02,0x04,0x08,0x10,0x20}, {0x00,0x41,0x41,0x7F,0x00},
    {0x04,0x02,0x01,0x02,0x04}, {0x40,0x40,0x40,0x40,0x40},
    {0x00,0x01,0x02,0x04,0x00}, {0x20,0x54,0x54,0x54,0x78},
    {0x7F,0x48,0x44,0x44,0x38}, {0x38,0x44,0x44,0x44,0x20},
    {0x38,0x44,0x44,0x48,0x7F}, {0x38,0x54,0x54,0x54,0x18},
    {0x08,0x7E,0x09,0x01,0x02}, {0x0C,0x52,0x52,0x52,0x3E},
    {0x7F,0x08,0x04,0x04,0x78}, {0x00,0x44,0x7D,0x40,0x00},
    {0x20,0x40,0x44,0x3D,0x00}, {0x7F,0x10,0x28,0x44,0x00},
    {0x00,0x41,0x7F,0x40,0x00}, {0x7C,0x04,0x18,0x04,0x78},
    {0x7C,0x08,0x04,0x04,0x78}, {0x38,0x44,0x44,0x44,0x38},
    {0x7C,0x14,0x14,0x14,0x08}, {0x08,0x14,0x14,0x18,0x7C},
    {0x7C,0x08,0x04,0x04,0x08}, {0x48,0x54,0x54,0x54,0x20},
    {0x04,0x3F,0x44,0x40,0x20}, {0x3C,0x40,0x40,0x20,0x7C},
    {0x1C,0x20,0x40,0x20,0x1C}, {0x3C,0x40,0x30,0x40,0x3C},
    {0x44,0x28,0x10,0x28,0x44}, {0x0C,0x50,0x50,0x50,0x3C},
    {0x44,0x64,0x54,0x4C,0x44}, {0x00,0x08,0x36,0x41,0x00},
    {0x00,0x00,0x7F,0x00,0x00}, {0x00,0x41,0x36,0x08,0x00},
    {0x08,0x04,0x08,0x10,0x08},
};

static inline uint32_t kwl_blend(uint32_t dst, uint32_t src, uint8_t alpha) {
    uint32_t rb_d = dst & 0x00FF00FFu, g_d = dst & 0x0000FF00u;
    uint32_t rb_s = src & 0x00FF00FFu, g_s = src & 0x0000FF00u;
    uint32_t rb = ((rb_s * alpha + rb_d * (255u - alpha)) >> 8) & 0x00FF00FFu;
    uint32_t g  = ((g_s  * alpha + g_d  * (255u - alpha)) >> 8) & 0x0000FF00u;
    return 0xFF000000u | rb | g;
}

static inline void kwl_rect(uint32_t *px, int w, int h, int x, int y, int rw, int rh, uint32_t col) {
    int x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y;
    int x1 = x + rw > w ? w : x + rw, y1 = y + rh > h ? h : y + rh;
    for (int j = y0; j < y1; j++) {
        uint32_t *row = px + j * w;
        for (int i = x0; i < x1; i++) row[i] = col;
    }
}

static inline void kwl_round_rect(uint32_t *px, int w, int h, int x, int y, int rw, int rh, int r, uint32_t col, uint32_t border) {
    int x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y;
    int x1 = x + rw > w ? w : x + rw, y1 = y + rh > h ? h : y + rh;
    for (int j = y0; j < y1; j++) {
        for (int i = x0; i < x1; i++) {
            int dx = 0, dy = 0;
            if (i < x + r) dx = (x + r) - i;
            else if (i >= x + rw - r) dx = i - (x + rw - r - 1);
            if (j < y + r) dy = (y + r) - j;
            else if (j >= y + rh - r) dy = j - (y + rh - r - 1);
            int d2 = dx * dx + dy * dy;
            if (dx > 0 && dy > 0 && d2 > r * r) continue;
            bool edge = (i == x || i == x + rw - 1 || j == y || j == y + rh - 1 ||
                        (dx > 0 && dy > 0 && d2 >= (r - 1) * (r - 1)));
            px[j * w + i] = edge ? border : col;
        }
    }
}

static inline void kwl_text_fit(uint32_t *px, int w, int h, int x, int y, int scale, uint32_t col, const char *txt, int max_w) {
    char buf[160];
    int len = (int)strlen(txt);
    int cw = 6 * scale;
    int max_chars = (max_w > 0 && cw > 0) ? (max_w / cw) : len;
    if (len > max_chars && max_chars >= 3) {
        int keep = max_chars - 2;
        if (keep > (int)sizeof(buf) - 3) keep = (int)sizeof(buf) - 3;
        memcpy(buf, txt, (size_t)keep);
        buf[keep] = '.'; buf[keep + 1] = '.'; buf[keep + 2] = '\0';
        txt = buf;
    } else if (len > max_chars && max_chars > 0) {
        int keep = max_chars < (int)sizeof(buf) ? max_chars : (int)sizeof(buf) - 1;
        memcpy(buf, txt, (size_t)keep); buf[keep] = '\0';
        txt = buf;
    } else if (max_chars <= 0) {
        return;
    }
    int cx = x;
    for (; *txt; txt++) {
        unsigned char c = (unsigned char)*txt;
        if (c < 32 || c > 126) c = '?';
        const uint8_t *g = KWL_FONT5X7[c - 32];
        for (int ci = 0; ci < 5; ci++) {
            uint8_t bits = g[ci];
            for (int ri = 0; ri < 7; ri++) {
                if (bits & (1u << ri)) kwl_rect(px, w, h, cx + ci * scale, y + ri * scale, scale, scale, col);
            }
        }
        cx += cw;
    }
}

static inline void kwl_backdrop(uint32_t *px, int w, int h) {
    for (int j = 0; j < h; j++) {
        uint8_t t = (uint8_t)((j * 255) / (h > 1 ? h - 1 : 1));
        uint32_t base = kwl_blend(KCOL_BG_TOP, KCOL_BG_BOT, t);
        for (int i = 0; i < w; i++) px[j * w + i] = base;
    }
}

static inline void kwl_reset_layout(struct kain_wl_app *app) {
    app->rect_count = 0;
    app->clips = 0;
    app->overlaps = 0;
    app->hit_count = 0;
}

static inline void kwl_track_rect(struct kain_wl_app *app, const char *name, int x, int y, int rw, int rh) {
    if (x < 0 || y < 0 || rw <= 0 || rh <= 0 || x + rw > app->width || y + rh > app->height) app->clips++;
    if (app->rect_count < 64) {
        kain_rect_t *r = &app->rects[app->rect_count++];
        r->x = x; r->y = y; r->w = rw; r->h = rh;
        snprintf(r->name, sizeof(r->name), "%s", name);
    }
}

static inline void kwl_add_hit(struct kain_wl_app *app, int id, const char *arg, int x, int y, int w, int h) {
    if (app->hit_count < 64) {
        kain_hitbox_t *hb = &app->hits[app->hit_count++];
        hb->id = id; hb->x = x; hb->y = y; hb->w = w; hb->h = h;
        snprintf(hb->arg, sizeof(hb->arg), "%s", arg ? arg : "");
    }
}

static inline void kwl_verify_layout(struct kain_wl_app *app, const char *report_path, const char *extra) {
    for (int i = 0; i < app->rect_count; i++) {
        for (int j = i + 1; j < app->rect_count; j++) {
            kain_rect_t *a = &app->rects[i], *b = &app->rects[j];
            if (!(a->x + a->w <= b->x || b->x + b->w <= a->x ||
                  a->y + a->h <= b->y || b->y + b->h <= a->y)) {
                app->overlaps++;
            }
        }
    }
    if (report_path) {
        FILE *f = fopen(report_path, "w");
        if (f) {
            fprintf(f, "KAIN_APP app=%s size=%dx%d rects=%d clips=%d overlaps=%d %s\n",
                    app->app_id, app->width, app->height, app->rect_count, app->clips, app->overlaps, extra ? extra : "");
            fclose(f);
        }
    }
}

static int kwl_shm_file(size_t size) {
    char tpl[] = "/tmp/kain-wl-XXXXXX";
    int fd = mkstemp(tpl);
    if (fd < 0) return -1;
    unlink(tpl);
    if (ftruncate(fd, (off_t)size) < 0) { close(fd); return -1; }
    return fd;
}

static int kwl_ensure_shm(struct kain_wl_app *app, int w, int h) {
    if (w < 280) w = 280;
    if (h < 220) h = 220;
    if (app->buffer && app->width == w && app->height == h) return 0;
    if (app->buffer) { wl_buffer_destroy(app->buffer); app->buffer = NULL; }
    if (app->shm_data) { munmap(app->shm_data, app->shm_size); app->shm_data = NULL; }
    int stride = w * 4;
    size_t sz = (size_t)stride * (size_t)h;
    int fd = kwl_shm_file(sz);
    if (fd < 0) return -1;
    void *data = mmap(NULL, sz, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) { close(fd); return -1; }
    struct wl_shm_pool *pool = wl_shm_create_pool(app->shm, fd, (int32_t)sz);
    app->buffer = wl_shm_pool_create_buffer(pool, 0, w, h, stride, WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);
    close(fd);
    app->width = w; app->height = h; app->shm_data = data; app->shm_size = sz;
    return 0;
}

static void kwl_redraw(struct kain_wl_app *app) {
    int tw = app->pending_w > 0 ? app->pending_w : app->width;
    int th = app->pending_h > 0 ? app->pending_h : app->height;
    if (kwl_ensure_shm(app, tw, th) < 0) return;
    if (app->on_render) app->on_render(app, (uint32_t *)app->shm_data, app->width, app->height);
    wl_surface_attach(app->surface, app->buffer, 0, 0);
    wl_surface_damage_buffer(app->surface, 0, 0, app->width, app->height);
    wl_surface_commit(app->surface);
}

static void kwl_out_geom(void *d, struct wl_output *o, int32_t x, int32_t y, int32_t pw, int32_t ph, int32_t s, const char *mk, const char *md, int32_t tf) {
    (void)d; (void)o; (void)x; (void)y; (void)pw; (void)ph; (void)s; (void)mk; (void)md; (void)tf;
}
static void kwl_out_mode(void *d, struct wl_output *o, uint32_t fl, int32_t w, int32_t h, int32_t rf) {
    (void)o; (void)rf;
    struct kain_wl_app *app = d;
    if ((fl & WL_OUTPUT_MODE_CURRENT) && w > 0 && h > 0) { app->out_w = w; app->out_h = h; }
}
static void kwl_out_done(void *d, struct wl_output *o) { (void)d; (void)o; }
static void kwl_out_scale(void *d, struct wl_output *o, int32_t f) { (void)d; (void)o; (void)f; }
static const struct wl_output_listener KWL_OUT_L = {
    .geometry = kwl_out_geom,
    .mode = kwl_out_mode,
    .done = kwl_out_done,
    .scale = kwl_out_scale,
};

static void kwl_ptr_enter(void *d, struct wl_pointer *p, uint32_t s, struct wl_surface *sf, wl_fixed_t sx, wl_fixed_t sy) {
    (void)p; (void)s; (void)sf;
    struct kain_wl_app *app = d;
    app->ptr_x = wl_fixed_to_int(sx); app->ptr_y = wl_fixed_to_int(sy);
}
static void kwl_ptr_leave(void *d, struct wl_pointer *p, uint32_t s, struct wl_surface *sf) { (void)d; (void)p; (void)s; (void)sf; }
static void kwl_ptr_motion(void *d, struct wl_pointer *p, uint32_t t, wl_fixed_t sx, wl_fixed_t sy) {
    (void)p; (void)t;
    struct kain_wl_app *app = d;
    app->ptr_x = wl_fixed_to_int(sx); app->ptr_y = wl_fixed_to_int(sy);
}
static void kwl_ptr_button(void *d, struct wl_pointer *p, uint32_t s, uint32_t t, uint32_t btn, uint32_t state) {
    (void)p; (void)s; (void)t;
    struct kain_wl_app *app = d;
    if (state == WL_POINTER_BUTTON_STATE_PRESSED && btn == 0x110 && app->on_click) {
        for (int i = app->hit_count - 1; i >= 0; i--) {
            kain_hitbox_t *hb = &app->hits[i];
            if (app->ptr_x >= hb->x && app->ptr_x < hb->x + hb->w &&
                app->ptr_y >= hb->y && app->ptr_y < hb->y + hb->h) {
                app->on_click(app, hb->id, hb->arg);
                kwl_redraw(app);
                break;
            }
        }
    }
}
static void kwl_ptr_axis(void *d, struct wl_pointer *p, uint32_t t, uint32_t a, wl_fixed_t v) { (void)d; (void)p; (void)t; (void)a; (void)v; }
static void kwl_ptr_frame(void *d, struct wl_pointer *p) { (void)d; (void)p; }
static void kwl_ptr_asrc(void *d, struct wl_pointer *p, uint32_t s) { (void)d; (void)p; (void)s; }
static void kwl_ptr_astop(void *d, struct wl_pointer *p, uint32_t t, uint32_t a) { (void)d; (void)p; (void)t; (void)a; }
static void kwl_ptr_adisc(void *d, struct wl_pointer *p, uint32_t a, int32_t st) { (void)d; (void)p; (void)a; (void)st; }
static const struct wl_pointer_listener KWL_PTR_L = {
    .enter = kwl_ptr_enter,
    .leave = kwl_ptr_leave,
    .motion = kwl_ptr_motion,
    .button = kwl_ptr_button,
    .axis = kwl_ptr_axis,
    .frame = kwl_ptr_frame,
    .axis_source = kwl_ptr_asrc,
    .axis_stop = kwl_ptr_astop,
    .axis_discrete = kwl_ptr_adisc,
};

static void kwl_seat_caps(void *d, struct wl_seat *s, uint32_t caps) {
    struct kain_wl_app *app = d;
    if ((caps & WL_SEAT_CAPABILITY_POINTER) && !app->pointer) {
        app->pointer = wl_seat_get_pointer(s);
        wl_pointer_add_listener(app->pointer, &KWL_PTR_L, app);
    }
}
static void kwl_seat_name(void *d, struct wl_seat *s, const char *n) { (void)d; (void)s; (void)n; }
static const struct wl_seat_listener KWL_SEAT_L = { kwl_seat_caps, kwl_seat_name };

static void kwl_wm_ping(void *d, struct xdg_wm_base *wm, uint32_t ser) { (void)d; xdg_wm_base_pong(wm, ser); }
static const struct xdg_wm_base_listener KWL_WM_L = { kwl_wm_ping };

static void kwl_xs_cfg(void *d, struct xdg_surface *xs, uint32_t ser) {
    struct kain_wl_app *app = d;
    xdg_surface_ack_configure(xs, ser);
    app->configured = true;
    kwl_redraw(app);
}
static const struct xdg_surface_listener KWL_XS_L = { kwl_xs_cfg };

static void kwl_tl_cfg(void *d, struct xdg_toplevel *tl, int32_t w, int32_t h, struct wl_array *st) {
    (void)tl; (void)st;
    struct kain_wl_app *app = d;
    if (w >= 280 && h >= 220) { app->pending_w = w; app->pending_h = h; }
}
static void kwl_tl_close(void *d, struct xdg_toplevel *tl) { (void)tl; ((struct kain_wl_app *)d)->running = false; }
static const struct xdg_toplevel_listener KWL_TL_L = {
    .configure = kwl_tl_cfg,
    .close = kwl_tl_close,
};

static void kwl_reg_glob(void *d, struct wl_registry *r, uint32_t n, const char *iface, uint32_t v) {
    (void)v;
    struct kain_wl_app *app = d;
    if (strcmp(iface, wl_compositor_interface.name) == 0) app->compositor = wl_registry_bind(r, n, &wl_compositor_interface, 4);
    else if (strcmp(iface, wl_shm_interface.name) == 0) app->shm = wl_registry_bind(r, n, &wl_shm_interface, 1);
    else if (strcmp(iface, xdg_wm_base_interface.name) == 0) {
        app->wm_base = wl_registry_bind(r, n, &xdg_wm_base_interface, 1);
        xdg_wm_base_add_listener(app->wm_base, &KWL_WM_L, app);
    } else if (strcmp(iface, wl_output_interface.name) == 0 && !app->output) {
        app->output = wl_registry_bind(r, n, &wl_output_interface, 2);
        wl_output_add_listener(app->output, &KWL_OUT_L, app);
    } else if (strcmp(iface, wl_seat_interface.name) == 0 && !app->seat) {
        app->seat = wl_registry_bind(r, n, &wl_seat_interface, 4);
        wl_seat_add_listener(app->seat, &KWL_SEAT_L, app);
    }
}
static void kwl_reg_rem(void *d, struct wl_registry *r, uint32_t n) { (void)d; (void)r; (void)n; }
static const struct wl_registry_listener KWL_REG_L = { kwl_reg_glob, kwl_reg_rem };

static inline int kwl_run(struct kain_wl_app *app, int def_w, int def_h) {
    app->width = def_w; app->height = def_h; app->running = true;
    for (int i = 0; i < 20 && !app->display; i++) {
        app->display = wl_display_connect(NULL);
        if (!app->display) usleep(100000);
    }
    if (!app->display) return 1;
    app->registry = wl_display_get_registry(app->display);
    wl_registry_add_listener(app->registry, &KWL_REG_L, app);
    wl_display_roundtrip(app->display);
    wl_display_roundtrip(app->display);
    if (!app->compositor || !app->shm || !app->wm_base) return 1;
    if (kwl_ensure_shm(app, def_w, def_h) < 0) return 1;

    app->surface = wl_compositor_create_surface(app->compositor);
    app->xdg_surface = xdg_wm_base_get_xdg_surface(app->wm_base, app->surface);
    xdg_surface_add_listener(app->xdg_surface, &KWL_XS_L, app);
    app->xdg_toplevel = xdg_surface_get_toplevel(app->xdg_surface);
    xdg_toplevel_add_listener(app->xdg_toplevel, &KWL_TL_L, app);
    xdg_toplevel_set_title(app->xdg_toplevel, app->title);
    xdg_toplevel_set_app_id(app->xdg_toplevel, app->app_id);
    wl_surface_commit(app->surface);

    while (app->running && wl_display_dispatch(app->display) != -1) {}
    if (app->buffer) wl_buffer_destroy(app->buffer);
    if (app->shm_data) munmap(app->shm_data, app->shm_size);
    wl_display_disconnect(app->display);
    return 0;
}

#endif
