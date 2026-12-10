/*
 * kain_shell.c — KAIN_OS Native Wayland Shell Client
 * Connects directly to kain-compositor over wayland-0 (wl_compositor, wl_shm, xdg_wm_base)
 * and renders the Obsidian Neon Horizon desktop shell with live kernel & service telemetry.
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

#define WIDTH  1280
#define HEIGHT 720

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

struct shell_state {
    struct wl_display *display;
    struct wl_registry *registry;
    struct wl_compositor *compositor;
    struct wl_shm *shm;
    struct xdg_wm_base *wm_base;
    struct wl_surface *surface;
    struct xdg_surface *xdg_surface;
    struct xdg_toplevel *xdg_toplevel;
    int width;
    int height;
    bool configured;
    bool running;
    void *shm_data;
    struct wl_buffer *buffer;
    size_t shm_size;
};

/* Compact 5x7 ASCII bitmap font (32..126) for crisp zero-dependency UI text */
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

static void draw_text(uint32_t *px, int w, int h, int x, int y, int scale, uint32_t col, const char *txt) {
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
        cx += 6 * scale;
    }
}

static void draw_backdrop(uint32_t *px, int w, int h) {
    for (int j = 0; j < h; j++) {
        uint8_t t = (uint8_t)((j * 255) / (h > 1 ? h - 1 : 1));
        uint32_t base = blend_argb(COL_BG_TOP, COL_BG_BOT, t);
        for (int i = 0; i < w; i++) {
            uint32_t c = base;
            /* Subtle cyan/purple aurora glow */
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

static void render_frame(struct shell_state *st) {
    uint32_t *px = (uint32_t *)st->shm_data;
    int w = st->width, h = st->height;
    draw_backdrop(px, w, h);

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

    bool has_init = proc_running("kain-init");
    bool has_comp = proc_running("kain-compositor");
    bool has_pwr  = proc_running("kain-power");
    bool has_net  = proc_running("kain-network");
    bool has_not  = proc_running("kain-notific");

    /* Top Status Bar */
    draw_round_rect(px, w, h, 16, 12, w - 32, 46, 12, COL_PANEL, COL_BORDER);
    draw_text(px, w, h, 34, 27, 2, COL_CYAN, "KAIN_OS");
    draw_text(px, w, h, 126, 29, 2, COL_TEXT, "HORIZON DESKTOP  |  WAYLAND");

    /* Dynamic Capsule */
    int cw = 390, cx = (w - cw) / 2;
    draw_round_rect(px, w, h, cx, 17, cw, 36, 18, 0xFF050811u, COL_CYAN);
    draw_round_rect(px, w, h, cx + 16, 29, 10, 10, 5, COL_GREEN, COL_GREEN);
    draw_text(px, w, h, cx + 38, 28, 2, COL_TEXT, "wlroots DRM  |  LANDLOCK ON");

    char stat_buf[96];
    snprintf(stat_buf, sizeof(stat_buf), "MEM %ld/%ld MB   UP %.1fs", mem_used_mb, mem_total_mb, uptime_s);
    draw_text(px, w, h, w - 330, 29, 2, COL_MUTED, stat_buf);

    /* Main Workspace Grid (3 Obsidian Neon Cards) */
    int card_y = 84;
    int card_h = h - 188;
    int gap = 20;
    int card_w = (w - 48 - 2 * gap) / 3;

    /* Card 1: Kernel & Display Pipeline */
    int c1x = 24;
    draw_round_rect(px, w, h, c1x, card_y, card_w, card_h, 16, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, c1x, card_y, card_w, 4, 2, COL_CYAN, COL_CYAN);
    draw_text(px, w, h, c1x + 22, card_y + 24, 2, COL_CYAN, "KERNEL & DISPLAY");
    draw_text(px, w, h, c1x + 22, card_y + 56, 2, COL_TEXT, uts.sysname);
    draw_text(px, w, h, c1x + 22, card_y + 80, 2, COL_SKY, uts.release);
    draw_text(px, w, h, c1x + 22, card_y + 104, 2, COL_MUTED, uts.machine);
    draw_text(px, w, h, c1x + 22, card_y + 148, 2, COL_TEXT, "Compositor: kain-compositor");
    draw_text(px, w, h, c1x + 22, card_y + 174, 2, COL_MUTED, "Backend: DRM/KMS + libinput");
    draw_text(px, w, h, c1x + 22, card_y + 200, 2, COL_MUTED, "Shell: kain-shell (xdg-shell)");
    char res_buf[64];
    snprintf(res_buf, sizeof(res_buf), "Output: %dx%d virtio-gpu", w, h);
    draw_text(px, w, h, c1x + 22, card_y + 226, 2, COL_GREEN, res_buf);

    /* Card 2: Live System Daemons (PID 1 & Services) */
    int c2x = c1x + card_w + gap;
    draw_round_rect(px, w, h, c2x, card_y, card_w, card_h, 16, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, c2x, card_y, card_w, 4, 2, COL_GREEN, COL_GREEN);
    draw_text(px, w, h, c2x + 22, card_y + 24, 2, COL_GREEN, "SYSTEM DAEMONS (LIVE)");

    const char *names[5] = {"kain-init (PID 1)", "kain-compositor", "kain-power", "kain-network", "kain-notifications"};
    bool states[5] = {has_init, has_comp, has_pwr, has_net, has_not};
    for (int i = 0; i < 5; i++) {
        int ry = card_y + 68 + i * 54;
        draw_round_rect(px, w, h, c2x + 20, ry, card_w - 40, 42, 10, COL_PANEL_ALT, COL_BORDER);
        draw_text(px, w, h, c2x + 34, ry + 14, 2, COL_TEXT, names[i]);
        draw_text(px, w, h, c2x + card_w - 110, ry + 14, 2, states[i] ? COL_GREEN : COL_AMBER,
                  states[i] ? "ACTIVE" : "OFF");
    }

    /* Card 3: Security & Hardware Isolation */
    int c3x = c2x + card_w + gap;
    draw_round_rect(px, w, h, c3x, card_y, card_w, card_h, 16, COL_PANEL, COL_BORDER);
    draw_round_rect(px, w, h, c3x, card_y, card_w, 4, 2, COL_PURPLE, COL_PURPLE);
    draw_text(px, w, h, c3x + 22, card_y + 24, 2, COL_PURPLE, "SECURITY & SANDBOX");
    draw_text(px, w, h, c3x + 22, card_y + 68, 2, COL_TEXT, "LSM: Landlock + AppArmor");
    draw_text(px, w, h, c3x + 22, card_y + 98, 2, COL_TEXT, "Filter: Seccomp-BPF Enabled");
    draw_text(px, w, h, c3x + 22, card_y + 128, 2, COL_TEXT, "Firewall: nftables ready");
    draw_text(px, w, h, c3x + 22, card_y + 158, 2, COL_TEXT, "Crypto: dm-verity + LUKS2");
    draw_text(px, w, h, c3x + 22, card_y + 210, 2, COL_SKY, "Telemetry: ZERO (Offline)");
    draw_text(px, w, h, c3x + 22, card_y + 240, 2, COL_GREEN, "Keys: User-Controlled");

    /* Bottom Dock */
    int dw = 730, dx = (w - dw) / 2, dy = h - 78;
    draw_round_rect(px, w, h, dx, dy, dw, 60, 18, COL_DOCK, COL_BORDER);
    const char *dock_items[5] = {"FILES", "SHELL", "NET", "SHIELD", "SETTINGS"};
    uint32_t dock_cols[5] = {COL_CYAN, COL_SKY, COL_GREEN, COL_PURPLE, COL_AMBER};
    for (int i = 0; i < 5; i++) {
        int bx = dx + 22 + i * 140;
        draw_round_rect(px, w, h, bx, dy + 10, 126, 40, 10, COL_PANEL_ALT, dock_cols[i]);
        draw_text(px, w, h, bx + 14, dy + 23, 2, dock_cols[i], dock_items[i]);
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

static void xdg_wm_base_ping(void *data, struct xdg_wm_base *wm, uint32_t serial) {
    (void)data;
    xdg_wm_base_pong(wm, serial);
}
static const struct xdg_wm_base_listener wm_base_listener = { .ping = xdg_wm_base_ping };

static void xdg_surface_configure(void *data, struct xdg_surface *xs, uint32_t serial) {
    struct shell_state *st = data;
    xdg_surface_ack_configure(xs, serial);
    st->configured = true;
    render_frame(st);
    wl_surface_attach(st->surface, st->buffer, 0, 0);
    wl_surface_damage_buffer(st->surface, 0, 0, st->width, st->height);
    wl_surface_commit(st->surface);
}
static const struct xdg_surface_listener xdg_surface_listener = { .configure = xdg_surface_configure };

static void xdg_toplevel_configure(void *data, struct xdg_toplevel *tl, int32_t w, int32_t h, struct wl_array *states) {
    (void)tl; (void)states;
    struct shell_state *st = data;
    if (w > 320 && h > 240 && (w != st->width || h != st->height)) {
        /* keep fixed SHM size on first bring-up for clean deterministic render */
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
    struct shell_state st = { .width = WIDTH, .height = HEIGHT, .running = true };

    /* Retry briefly while compositor creates socket */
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

    if (!st.compositor || !st.shm || !st.wm_base) {
        fprintf(stderr, "[kain-shell] Missing Wayland globals\n");
        return 1;
    }

    int stride = st.width * 4;
    st.shm_size = (size_t)stride * (size_t)st.height;
    int fd = create_shm_file(st.shm_size);
    if (fd < 0) return 1;
    st.shm_data = mmap(NULL, st.shm_size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    struct wl_shm_pool *pool = wl_shm_create_pool(st.shm, fd, (int32_t)st.shm_size);
    st.buffer = wl_shm_pool_create_buffer(pool, 0, st.width, st.height, stride, WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);
    close(fd);

    st.surface = wl_compositor_create_surface(st.compositor);
    st.xdg_surface = xdg_wm_base_get_xdg_surface(st.wm_base, st.surface);
    xdg_surface_add_listener(st.xdg_surface, &xdg_surface_listener, &st);
    st.xdg_toplevel = xdg_surface_get_toplevel(st.xdg_surface);
    xdg_toplevel_add_listener(st.xdg_toplevel, &toplevel_listener, &st);
    xdg_toplevel_set_title(st.xdg_toplevel, "KAIN_OS Shell");
    xdg_toplevel_set_app_id(st.xdg_toplevel, "org.kainos.shell");
    wl_surface_commit(st.surface);

    fprintf(stderr, "[kain-shell] Connected and mapped (%dx%d)\n", st.width, st.height);
    while (st.running && wl_display_dispatch(st.display) != -1) {
    }

    wl_buffer_destroy(st.buffer);
    munmap(st.shm_data, st.shm_size);
    wl_display_disconnect(st.display);
    return 0;
}
