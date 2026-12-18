/*
 * kain_splash.c — KAIN_OS Heartbeat Boot Animation & DRM/KMS + Framebuffer Splash
 *
 * Faithfully ports boot/themes/heartbeat/index.html:
 *   - mulberry32(7) deterministic RR beat schedule with respiratory sinus arrhythmia
 *   - 1 mV calibration pulse + Gaussian P/Q/R/S/T waveform + wander/noise
 *   - Cached 1mm/5mm violet ECG paper grid
 *   - Phosphor trace (CH=5 segments, lighter additive blend, erase gap, beat flash, writing head)
 *   - Top-left HUD ("ECG · LEAD II · 25 MM/S", pulsing heart, live bpm)
 *   - Bottom stage label + 2px violet->pink->cyan progress bar
 *   - Single ignition shockwave ring + radial bloom + single "◆ KAIN" glow + "OBSIDIAN NEON"
 *   - Shared DejaVuSans / DejaVuSans-Bold TrueType fonts via stb_truetype.h
 *   - Variants: --reduced-motion, --shutdown, --restart, --theme=simple|heartbeat, --watch
 *   - Deterministic verification: --render-png <w> <h> <t> <out.png>
 *   - Display backends: /dev/dri/card0 DRM/KMS (with explicit drmDropMaster on exit) + /dev/fb0 fallback
 *
 * SPDX-License-Identifier: MIT
 */
#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wsign-conversion"
#endif
#define STB_TRUETYPE_IMPLEMENTATION
#include "stb_truetype.h"
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif

#include "kain_boot_fonts.h"

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

/* ─── Linux FBDEV UAPI ──────────────────────────────────────────────────────── */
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

/* ─── Minimal Linux DRM/KMS UAPI (zero external libdrm dependency) ──────────── */
#define DRM_IOCTL_BASE 'd'
#define DRM_IO(nr)        _IO(DRM_IOCTL_BASE, nr)
#define DRM_IOWR(nr, sz)  _IOWR(DRM_IOCTL_BASE, nr, sz)

#define KAIN_DRM_SET_MASTER        DRM_IO(0x1e)
#define KAIN_DRM_DROP_MASTER       DRM_IO(0x1f)
#define KAIN_DRM_MODE_GETRESOURCES DRM_IOWR(0xA0, struct k_drm_mode_card_res)
#define KAIN_DRM_MODE_GETCRTC      DRM_IOWR(0xA1, struct k_drm_mode_crtc)
#define KAIN_DRM_MODE_SETCRTC      DRM_IOWR(0xA2, struct k_drm_mode_crtc)
#define KAIN_DRM_MODE_GETCONNECTOR DRM_IOWR(0xA7, struct k_drm_mode_get_connector)
#define KAIN_DRM_MODE_GETENCODER   DRM_IOWR(0xA6, struct k_drm_mode_get_encoder)
#define KAIN_DRM_MODE_ADDFB        DRM_IOWR(0xAE, struct k_drm_mode_fb_cmd)
#define KAIN_DRM_MODE_RMFB         DRM_IOWR(0xAF, unsigned int)
#define KAIN_DRM_MODE_CREATE_DUMB  DRM_IOWR(0xB2, struct k_drm_mode_create_dumb)
#define KAIN_DRM_MODE_MAP_DUMB     DRM_IOWR(0xB3, struct k_drm_mode_map_dumb)
#define KAIN_DRM_MODE_DESTROY_DUMB DRM_IOWR(0xB4, struct k_drm_mode_destroy_dumb)

struct k_drm_mode_modeinfo {
    uint32_t clock;
    uint16_t hdisplay, hsync_start, hsync_end, htotal, hskew;
    uint16_t vdisplay, vsync_start, vsync_end, vtotal, vscan;
    uint32_t vrefresh, flags, type;
    char name[32];
};

struct k_drm_mode_card_res {
    uint64_t fb_id_ptr, crtc_id_ptr, connector_id_ptr, encoder_id_ptr;
    uint32_t count_fbs, count_crtcs, count_connectors, count_encoders;
    uint32_t min_width, max_width, min_height, max_height;
};

struct k_drm_mode_crtc {
    uint64_t set_connectors_ptr;
    uint32_t count_connectors, crtc_id, fb_id, x, y, gamma_size, mode_valid;
    struct k_drm_mode_modeinfo mode;
};

struct k_drm_mode_get_connector {
    uint64_t encoders_ptr, modes_ptr, props_ptr, prop_values_ptr;
    uint32_t count_modes, count_props, count_encoders;
    uint32_t encoder_id, connector_id, connector_type, connector_type_id;
    uint32_t connection, mm_width, mm_height, subpixel, pad;
};

struct k_drm_mode_get_encoder {
    uint32_t encoder_id, encoder_type, crtc_id, possible_crtcs, possible_clones;
};

struct k_drm_mode_fb_cmd {
    uint32_t fb_id, width, height, pitch, bpp, depth, handle;
};

struct k_drm_mode_create_dumb {
    uint32_t height, width, bpp, flags, handle, pitch;
    uint64_t size;
};

struct k_drm_mode_map_dumb {
    uint32_t handle, pad;
    uint64_t offset;
};

struct k_drm_mode_destroy_dumb {
    uint32_t handle;
};

/* ─── Signal Handling ───────────────────────────────────────────────────────── */
static volatile sig_atomic_t g_stop_requested = 0;
static volatile sig_atomic_t g_stop_sig = 0;

static void on_signal(int sig) {
    g_stop_requested = 1;
    g_stop_sig = sig;
}

/* ─── Minimal Stored-DEFLATE PNG Writer (zero external library deps) ────────── */
static uint32_t crc32_update(uint32_t crc, const uint8_t *buf, size_t len) {
    crc = ~crc;
    for (size_t i = 0; i < len; i++) {
        crc ^= buf[i];
        for (int k = 0; k < 8; k++) {
            crc = (crc >> 1) ^ (0xEDB88320U & (uint32_t)(-(int32_t)(crc & 1U)));
        }
    }
    return ~crc;
}

static void write_be32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)((v >> 24) & 0xFF);
    p[1] = (uint8_t)((v >> 16) & 0xFF);
    p[2] = (uint8_t)((v >> 8) & 0xFF);
    p[3] = (uint8_t)(v & 0xFF);
}

static int png_write_chunk(FILE *f, const char type[4], const uint8_t *data, uint32_t len) {
    uint8_t len_be[4], crc_be[4];
    write_be32(len_be, len);
    if (fwrite(len_be, 1, 4, f) != 4) return -1;
    if (fwrite(type, 1, 4, f) != 4) return -1;
    if (len > 0 && fwrite(data, 1, len, f) != len) return -1;
    uint32_t crc = crc32_update(0, (const uint8_t *)type, 4);
    if (len > 0) crc = crc32_update(crc, data, len);
    write_be32(crc_be, crc);
    if (fwrite(crc_be, 1, 4, f) != 4) return -1;
    return 0;
}

static int write_png_xrgb(const char *path, const uint32_t *buf, int w, int h) {
    FILE *f = fopen(path, "wb");
    if (!f) return -1;

    static const uint8_t sig[8] = {137, 80, 78, 71, 13, 10, 26, 10};
    if (fwrite(sig, 1, 8, f) != 8) { fclose(f); return -1; }

    uint8_t ihdr[13];
    write_be32(ihdr, (uint32_t)w);
    write_be32(ihdr + 4, (uint32_t)h);
    ihdr[8] = 8;  /* bit depth */
    ihdr[9] = 2;  /* color type RGB */
    ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
    if (png_write_chunk(f, "IHDR", ihdr, 13) != 0) { fclose(f); return -1; }

    size_t row_bytes = 1 + (size_t)w * 3;
    size_t raw_len = row_bytes * (size_t)h;
    uint8_t *raw = (uint8_t *)malloc(raw_len);
    if (!raw) { fclose(f); return -1; }

    uint32_t s1 = 1, s2 = 0;
    for (int y = 0; y < h; y++) {
        uint8_t *row = raw + (size_t)y * row_bytes;
        row[0] = 0; /* filter None */
        s1 = (s1 + 0) % 65521U;
        s2 = (s2 + s1) % 65521U;
        const uint32_t *src = buf + (size_t)y * (size_t)w;
        for (int x = 0; x < w; x++) {
            uint32_t px = src[x];
            uint8_t r = (uint8_t)((px >> 16) & 0xFF);
            uint8_t g = (uint8_t)((px >> 8) & 0xFF);
            uint8_t b = (uint8_t)(px & 0xFF);
            row[1 + x * 3 + 0] = r;
            row[1 + x * 3 + 1] = g;
            row[1 + x * 3 + 2] = b;
            s1 = (s1 + r) % 65521U; s2 = (s2 + s1) % 65521U;
            s1 = (s1 + g) % 65521U; s2 = (s2 + s1) % 65521U;
            s1 = (s1 + b) % 65521U; s2 = (s2 + s1) % 65521U;
        }
    }

    size_t max_blk = 65535;
    size_t n_blks = (raw_len + max_blk - 1) / max_blk;
    if (n_blks == 0) n_blks = 1;
    size_t zlib_len = 2 + raw_len + n_blks * 5 + 4;
    uint8_t *zbuf = (uint8_t *)malloc(zlib_len);
    if (!zbuf) { free(raw); fclose(f); return -1; }

    size_t pos = 0;
    zbuf[pos++] = 0x78;
    zbuf[pos++] = 0x01;
    size_t off = 0;
    while (off < raw_len) {
        size_t chunk = raw_len - off;
        if (chunk > max_blk) chunk = max_blk;
        int is_last = (off + chunk == raw_len) ? 1 : 0;
        zbuf[pos++] = (uint8_t)is_last;
        uint16_t len16 = (uint16_t)chunk;
        uint16_t nlen16 = (uint16_t)(~len16);
        zbuf[pos++] = (uint8_t)(len16 & 0xFF);
        zbuf[pos++] = (uint8_t)((len16 >> 8) & 0xFF);
        zbuf[pos++] = (uint8_t)(nlen16 & 0xFF);
        zbuf[pos++] = (uint8_t)((nlen16 >> 8) & 0xFF);
        memcpy(zbuf + pos, raw + off, chunk);
        pos += chunk;
        off += chunk;
    }
    write_be32(zbuf + pos, (s2 << 16) | s1);
    pos += 4;

    int rc = png_write_chunk(f, "IDAT", zbuf, (uint32_t)pos);
    free(zbuf);
    free(raw);
    if (rc != 0) { fclose(f); return -1; }
    rc = png_write_chunk(f, "IEND", NULL, 0);
    fclose(f);
    return rc;
}

/* ─── Heartbeat Deterministic ECG Model (exact JS parity) ───────────────────── */
typedef struct {
    double t, RR, ts, a;
} Beat;

typedef struct {
    Beat beats[64];
    int nbeats;
    double T0, TC, tIgn;
} HeartbeatSchedule;

static double clamp01(double x) {
    return x < 0.0 ? 0.0 : (x > 1.0 ? 1.0 : x);
}

static double sstep(double x) {
    x = clamp01(x);
    return x * x * (3.0 - 2.0 * x);
}

static double gauss(double d, double m, double s) {
    double x = d - m;
    return exp(-(x * x) / (2.0 * s * s));
}

static void init_schedule(HeartbeatSchedule *sched) {
    sched->T0 = 0.5;
    sched->TC = 4.6;
    sched->nbeats = 0;
    sched->tIgn = 0.0;

    uint32_t a = 7U;
    double tR = 1.15;
    while (tR < 24.0 && sched->nbeats < 64) {
        a += 0x6D2B79F5U;
        uint32_t t1 = (a ^ (a >> 15)) * (1U | a);
        t1 = (t1 + ((t1 ^ (t1 >> 7)) * (61U | t1))) ^ t1;
        double r1 = (double)(t1 ^ (t1 >> 14)) / 4294967296.0;

        a += 0x6D2B79F5U;
        uint32_t t2 = (a ^ (a >> 15)) * (1U | a);
        t2 = (t2 + ((t2 ^ (t2 >> 7)) * (61U | t2))) ^ t2;
        double r2 = (double)(t2 ^ (t2 >> 14)) / 4294967296.0;

        double resp = sin(2.0 * M_PI * tR / 4.6);
        double RR = 0.83 * (1.0 + 0.045 * resp + 0.024 * (r1 - 0.5));
        Beat b;
        b.t = tR;
        b.RR = RR;
        b.ts = sqrt(RR / 0.83);
        b.a = 1.0 + 0.04 * resp + 0.03 * (r2 - 0.5);
        sched->beats[sched->nbeats++] = b;
        tR += RR;
    }

    for (int i = 0; i < sched->nbeats; i++) {
        if (sched->beats[i].t >= sched->TC - sched->T0) {
            sched->tIgn = sched->T0 + sched->beats[i].t;
            break;
        }
    }
}

static double ecg_sig(const HeartbeatSchedule *s, double tau) {
    double v = 0.0;
    v += 0.7 * sstep((tau - 0.12) / 0.012) * (1.0 - sstep((tau - 0.42) / 0.012));
    for (int i = 0; i < s->nbeats; i++) {
        const Beat *b = &s->beats[i];
        double d = tau - b->t;
        if (d < -0.45 || d > 0.75) continue;
        double ts = b->ts;
        v += b->a * (
            0.14 * gauss(d, -0.19, 0.022)
            - 0.10 * gauss(d, -0.032, 0.0085)
            + 1.00 * gauss(d, 0.0, 0.0125)
            - 0.20 * gauss(d, 0.031, 0.011)
            + 0.30 * gauss(d, 0.27 * ts, 0.043 * ts)
        );
    }
    v += 0.028 * sin(6.2832 * 0.22 * tau) + 0.012 * sin(6.2832 * 0.61 * tau + 1.3);
    v += 0.006 * sin(tau * 131.7) + 0.004 * sin(tau * 377.3 + 2.1) + 0.003 * sin(tau * 811.0 + 0.4);
    return v;
}

static double ecg_env(const HeartbeatSchedule *s, double tau) {
    double e = 0.0;
    for (int i = 0; i < s->nbeats; i++) {
        double d = tau - s->beats[i].t;
        if (d < -0.3 || d > 0.7) continue;
        e += gauss(d, 0.0, 0.05) + 0.55 * gauss(d, 0.31, 0.06);
    }
    return e > 1.0 ? 1.0 : e;
}

static void ecg_color(double t, int out[3]) {
    static const int stops[3][3] = {
        {139, 92, 246},
        {236, 72, 153},
        {34, 211, 238}
    };
    double u = clamp01(t) * 2.0;
    int i = u >= 1.0 ? 1 : 0;
    double f = u - i;
    out[0] = (int)(stops[i][0] + (stops[i + 1][0] - stops[i][0]) * f);
    out[1] = (int)(stops[i][1] + (stops[i + 1][1] - stops[i][1]) * f);
    out[2] = (int)(stops[i][2] + (stops[i + 1][2] - stops[i][2]) * f);
}

/* ─── Pixel Blending & Anti-Aliased Primitives ──────────────────────────────── */
static inline void blend_over_px(uint32_t *dst, uint8_t sr, uint8_t sg, uint8_t sb, double alpha) {
    if (alpha <= 0.001) return;
    if (alpha >= 0.999) {
        *dst = 0xFF000000U | ((uint32_t)sr << 16) | ((uint32_t)sg << 8) | sb;
        return;
    }
    int a = (int)(alpha * 255.0 + 0.5);
    if (a <= 0) return;
    if (a >= 255) {
        *dst = 0xFF000000U | ((uint32_t)sr << 16) | ((uint32_t)sg << 8) | sb;
        return;
    }
    uint32_t d = *dst;
    int dr = (int)((d >> 16) & 0xFF);
    int dg = (int)((d >> 8) & 0xFF);
    int db = (int)(d & 0xFF);
    int ia = 255 - a;
    int rr = (dr * ia + (int)sr * a + 127) / 255;
    int rg = (dg * ia + (int)sg * a + 127) / 255;
    int rb = (db * ia + (int)sb * a + 127) / 255;
    *dst = 0xFF000000U | ((uint32_t)rr << 16) | ((uint32_t)rg << 8) | (uint32_t)rb;
}

static inline void blend_add_px(uint32_t *dst, uint8_t sr, uint8_t sg, uint8_t sb, double alpha) {
    if (alpha <= 0.001) return;
    uint32_t d = *dst;
    int dr = (int)((d >> 16) & 0xFF);
    int dg = (int)((d >> 8) & 0xFF);
    int db = (int)(d & 0xFF);
    int rr = dr + (int)(sr * alpha + 0.5);
    int rg = dg + (int)(sg * alpha + 0.5);
    int rb = db + (int)(sb * alpha + 0.5);
    if (rr > 255) rr = 255;
    if (rg > 255) rg = 255;
    if (rb > 255) rb = 255;
    *dst = 0xFF000000U | ((uint32_t)rr << 16) | ((uint32_t)rg << 8) | (uint32_t)rb;
}

static void draw_aa_circle_fill(uint32_t *buf, int w, int h, double cx, double cy, double r,
                                uint8_t sr, uint8_t sg, uint8_t sb, double alpha) {
    if (alpha <= 0.001 || r <= 0.0) return;
    int x0 = (int)floor(cx - r - 1.0); if (x0 < 0) x0 = 0;
    int x1 = (int)ceil(cx + r + 1.0);  if (x1 >= w) x1 = w - 1;
    int y0 = (int)floor(cy - r - 1.0); if (y0 < 0) y0 = 0;
    int y1 = (int)ceil(cy + r + 1.0);  if (y1 >= h) y1 = h - 1;
    for (int y = y0; y <= y1; y++) {
        double dy = (y + 0.5) - cy;
        for (int x = x0; x <= x1; x++) {
            double dx = (x + 0.5) - cx;
            double d = sqrt(dx * dx + dy * dy);
            double cov = clamp01(r + 0.5 - d);
            if (cov > 0.0) blend_over_px(&buf[y * w + x], sr, sg, sb, cov * alpha);
        }
    }
}

static void draw_aa_ring(uint32_t *buf, int w, int h, double cx, double cy, double r, double lw,
                         uint8_t sr, uint8_t sg, uint8_t sb, double alpha) {
    if (alpha <= 0.001 || r <= 0.0) return;
    double half_w = lw * 0.5;
    double outer = r + half_w + 1.0;
    double inner = r - half_w - 1.0;
    int y0 = (int)floor(cy - outer); if (y0 < 0) y0 = 0;
    int y1 = (int)ceil(cy + outer);  if (y1 >= h) y1 = h - 1;
    int x0_all = (int)floor(cx - outer); if (x0_all < 0) x0_all = 0;
    int x1_all = (int)ceil(cx + outer);  if (x1_all >= w) x1_all = w - 1;

    for (int y = y0; y <= y1; y++) {
        double dy = (y + 0.5) - cy;
        double dy2 = dy * dy;
        double skip_x = (inner > 0.0 && inner * inner > dy2) ? sqrt(inner * inner - dy2) : 0.0;
        for (int x = x0_all; x <= x1_all; x++) {
            double dx = (x + 0.5) - cx;
            if (skip_x > 2.0 && fabs(dx) < skip_x - 1.0) {
                x = (int)floor(cx + skip_x - 1.0);
                continue;
            }
            double d = fabs(sqrt(dx * dx + dy2) - r);
            double cov = clamp01(half_w + 0.5 - d);
            if (cov > 0.0) blend_over_px(&buf[y * w + x], sr, sg, sb, cov * alpha);
        }
    }
}

static void draw_radial_grad_2(uint32_t *buf, int w, int h, double cx, double cy, double R,
                               uint8_t r0, uint8_t g0, uint8_t b0, double a0,
                               uint8_t r1, uint8_t g1, uint8_t b1, double a1) {
    if (R <= 1.0 || a0 <= 0.001) return;
    int x0 = (int)floor(cx - R); if (x0 < 0) x0 = 0;
    int x1 = (int)ceil(cx + R);  if (x1 >= w) x1 = w - 1;
    int y0 = (int)floor(cy - R); if (y0 < 0) y0 = 0;
    int y1 = (int)ceil(cy + R);  if (y1 >= h) y1 = h - 1;
    double R2 = R * R;
    for (int y = y0; y <= y1; y++) {
        double dy = (y + 0.5) - cy;
        double dy2 = dy * dy;
        for (int x = x0; x <= x1; x++) {
            double dx = (x + 0.5) - cx;
            double d2 = dx * dx + dy2;
            if (d2 >= R2) continue;
            double t = sqrt(d2) / R;
            double a = a0 + (a1 - a0) * t;
            uint8_t rr = (uint8_t)(r0 + (r1 - r0) * t);
            uint8_t gg = (uint8_t)(g0 + (g1 - g0) * t);
            uint8_t bb = (uint8_t)(b0 + (b1 - b0) * t);
            blend_over_px(&buf[y * w + x], rr, gg, bb, a);
        }
    }
}

static void draw_radial_grad_3(uint32_t *buf, int w, int h, double cx, double cy, double R,
                               double stop_mid,
                               uint8_t r0, uint8_t g0, uint8_t b0, double a0,
                               uint8_t r1, uint8_t g1, uint8_t b1, double a1,
                               uint8_t r2, uint8_t g2, uint8_t b2, double a2) {
    if (R <= 1.0) return;
    int x0 = (int)floor(cx - R); if (x0 < 0) x0 = 0;
    int x1 = (int)ceil(cx + R);  if (x1 >= w) x1 = w - 1;
    int y0 = (int)floor(cy - R); if (y0 < 0) y0 = 0;
    int y1 = (int)ceil(cy + R);  if (y1 >= h) y1 = h - 1;
    double R2 = R * R;
    for (int y = y0; y <= y1; y++) {
        double dy = (y + 0.5) - cy;
        double dy2 = dy * dy;
        for (int x = x0; x <= x1; x++) {
            double dx = (x + 0.5) - cx;
            double d2 = dx * dx + dy2;
            if (d2 >= R2) continue;
            double t = sqrt(d2) / R;
            double f, a;
            uint8_t rr, gg, bb;
            if (t < stop_mid) {
                f = t / stop_mid;
                a = a0 + (a1 - a0) * f;
                rr = (uint8_t)(r0 + (r1 - r0) * f);
                gg = (uint8_t)(g0 + (g1 - g0) * f);
                bb = (uint8_t)(b0 + (b1 - b0) * f);
            } else {
                f = (t - stop_mid) / (1.0 - stop_mid);
                a = a1 + (a2 - a1) * f;
                rr = (uint8_t)(r1 + (r2 - r1) * f);
                gg = (uint8_t)(g1 + (g2 - g1) * f);
                bb = (uint8_t)(b1 + (b2 - b1) * f);
            }
            blend_over_px(&buf[y * w + x], rr, gg, bb, a);
        }
    }
}

/* Additive anti-aliased polyline chunk (exact HTML5 Canvas rounded stroke) */
static void draw_aa_polyline_add(uint32_t *buf, int w, int h,
                                 const double *px, const double *py, int npts,
                                 double lw, uint8_t sr, uint8_t sg, uint8_t sb, double alpha) {
    if (npts < 2 || alpha <= 0.001) return;
    double r = lw * 0.5;
    double minx = px[0], maxx = px[0], miny = py[0], maxy = py[0];
    for (int i = 1; i < npts; i++) {
        if (px[i] < minx) minx = px[i];
        if (px[i] > maxx) maxx = px[i];
        if (py[i] < miny) miny = py[i];
        if (py[i] > maxy) maxy = py[i];
    }
    double pad = r + 1.2;
    int x0 = (int)floor(minx - pad); if (x0 < 0) x0 = 0;
    int x1 = (int)ceil(maxx + pad);  if (x1 >= w) x1 = w - 1;
    int y0 = (int)floor(miny - pad); if (y0 < 0) y0 = 0;
    int y1 = (int)ceil(maxy + pad);  if (y1 >= h) y1 = h - 1;

    for (int y = y0; y <= y1; y++) {
        double qy = y + 0.5;
        for (int x = x0; x <= x1; x++) {
            double qx = x + 0.5;
            double best_d2 = 1e18;
            for (int i = 0; i < npts - 1; i++) {
                double ax = px[i], ay = py[i];
                double vx = px[i + 1] - ax, vy = py[i + 1] - ay;
                double wx = qx - ax, wy = qy - ay;
                double vv = vx * vx + vy * vy;
                double u = (vv > 1e-12) ? clamp01((wx * vx + wy * vy) / vv) : 0.0;
                double dx = wx - u * vx, dy = wy - u * vy;
                double d2 = dx * dx + dy * dy;
                if (d2 < best_d2) best_d2 = d2;
            }
            double cov = clamp01(r + 0.5 - sqrt(best_d2));
            if (cov > 0.0) blend_add_px(&buf[y * w + x], sr, sg, sb, cov * alpha);
        }
    }
}

/* ─── TrueType Text & Glow Renderer (stb_truetype + DejaVuSans) ────────────── */
typedef struct {
    stbtt_fontinfo reg;
    stbtt_fontinfo bold;
    int reg_asc, reg_desc, reg_gap;
    int bold_asc, bold_desc, bold_gap;
} KainFonts;

static int init_fonts(KainFonts *f) {
    if (!stbtt_InitFont(&f->reg, kain_font_regular_ttf, 0)) return -1;
    if (!stbtt_InitFont(&f->bold, kain_font_bold_ttf, 0)) return -1;
    stbtt_GetFontVMetrics(&f->reg, &f->reg_asc, &f->reg_desc, &f->reg_gap);
    stbtt_GetFontVMetrics(&f->bold, &f->bold_asc, &f->bold_desc, &f->bold_gap);
    return 0;
}

static uint32_t utf8_next(const char **p) {
    const uint8_t *s = (const uint8_t *)(*p);
    if (!*s) return 0;
    uint32_t cp = 0;
    if (s[0] < 0x80) {
        cp = s[0]; *p += 1;
    } else if ((s[0] & 0xE0) == 0xC0 && s[1]) {
        cp = ((uint32_t)(s[0] & 0x1F) << 6) | (s[1] & 0x3F); *p += 2;
    } else if ((s[0] & 0xF0) == 0xE0 && s[1] && s[2]) {
        cp = ((uint32_t)(s[0] & 0x0F) << 12) | ((uint32_t)(s[1] & 0x3F) << 6) | (s[2] & 0x3F); *p += 3;
    } else if ((s[0] & 0xF8) == 0xF0 && s[1] && s[2] && s[3]) {
        cp = ((uint32_t)(s[0] & 0x07) << 18) | ((uint32_t)(s[1] & 0x3F) << 12) | ((uint32_t)(s[2] & 0x3F) << 6) | (s[3] & 0x3F); *p += 4;
    } else {
        cp = s[0]; *p += 1;
    }
    return cp;
}

static double measure_text_w(const stbtt_fontinfo *fi, double px_size, const char *txt, double letter_spacing, int include_trailing) {
    double scale = stbtt_ScaleForMappingEmToPixels(fi, (float)px_size);
    double w = 0.0;
    int count = 0;
    const char *p = txt;
    uint32_t prev = 0;
    while (*p) {
        uint32_t cp = utf8_next(&p);
        int adv = 0, lsb = 0;
        stbtt_GetCodepointHMetrics(fi, (int)cp, &adv, &lsb);
        if (prev) w += stbtt_GetCodepointKernAdvance(fi, (int)prev, (int)cp) * scale;
        w += adv * scale + letter_spacing;
        prev = cp;
        count++;
    }
    if (!include_trailing && count > 0) w -= letter_spacing;
    return w;
}

/* Rasterize text into an alpha mask (mw x mh) starting at (ox, oy) baseline */
static void rasterize_text_mask(const stbtt_fontinfo *fi, double px_size, const char *txt,
                                double letter_spacing, double start_x, double baseline_y,
                                float *mask, int mw, int mh, int mask_x0, int mask_y0) {
    double scale = stbtt_ScaleForMappingEmToPixels(fi, (float)px_size);
    double pen_x = start_x;
    const char *p = txt;
    uint32_t prev = 0;
    while (*p) {
        uint32_t cp = utf8_next(&p);
        if (prev) pen_x += stbtt_GetCodepointKernAdvance(fi, (int)prev, (int)cp) * scale;
        int adv = 0, lsb = 0;
        stbtt_GetCodepointHMetrics(fi, (int)cp, &adv, &lsb);

        float fx = (float)pen_x;
        int ix = (int)floorf(fx);
        float shift_x = fx - (float)ix;
        float fy = (float)baseline_y;
        int iy = (int)floorf(fy);
        float shift_y = fy - (float)iy;

        int x0, y0, x1, y1;
        stbtt_GetCodepointBitmapBoxSubpixel(fi, (int)cp, (float)scale, (float)scale, shift_x, shift_y, &x0, &y0, &x1, &y1);
        int gw = x1 - x0, gh = y1 - y0;
        if (gw > 0 && gh > 0) {
            uint8_t *bmp = (uint8_t *)malloc((size_t)gw * (size_t)gh);
            if (bmp) {
                stbtt_MakeCodepointBitmapSubpixel(fi, bmp, gw, gh, gw, (float)scale, (float)scale, shift_x, shift_y, (int)cp);
                for (int gy = 0; gy < gh; gy++) {
                    int dy = iy + y0 + gy - mask_y0;
                    if (dy < 0 || dy >= mh) continue;
                    for (int gx = 0; gx < gw; gx++) {
                        int dx = ix + x0 + gx - mask_x0;
                        if (dx < 0 || dx >= mw) continue;
                        float v = bmp[gy * gw + gx] / 255.0f;
                        float cur = mask[dy * mw + dx];
                        mask[dy * mw + dx] = cur + v * (1.0f - cur);
                    }
                }
                free(bmp);
            }
        }
        pen_x += adv * scale + letter_spacing;
        prev = cp;
    }
}

/* Separable 3-pass box blur approximating Gaussian blur (sigma ~ blur_px * 0.5) */
static void blur_mask_gauss(const float *src, float *dst, float *tmp, int w, int h, double blur_px) {
    double sigma = blur_px * 0.5;
    if (sigma < 0.6) {
        memcpy(dst, src, (size_t)w * (size_t)h * sizeof(float));
        return;
    }
    int r = (int)floor(sqrt((12.0 * sigma * sigma / 3.0) + 1.0) * 0.5);
    if (r < 1) r = 1;
    memcpy(dst, src, (size_t)w * (size_t)h * sizeof(float));
    float *row_acc = (float *)malloc((size_t)(w > h ? w : h) * sizeof(float));
    if (!row_acc) return;

    for (int pass = 0; pass < 3; pass++) {
        /* Horizontal */
        float inv = 1.0f / (float)(2 * r + 1);
        for (int y = 0; y < h; y++) {
            const float *srow = dst + y * w;
            float *drow = tmp + y * w;
            float sum = 0.0f;
            for (int k = -r; k <= r; k++) {
                int kk = k < 0 ? 0 : (k >= w ? w - 1 : k);
                sum += srow[kk];
            }
            for (int x = 0; x < w; x++) {
                drow[x] = sum * inv;
                int x_add = x + r + 1; if (x_add >= w) x_add = w - 1;
                int x_sub = x - r;     if (x_sub < 0) x_sub = 0;
                sum += srow[x_add] - srow[x_sub];
            }
        }
        /* Vertical */
        for (int x = 0; x < w; x++) {
            float sum = 0.0f;
            for (int k = -r; k <= r; k++) {
                int kk = k < 0 ? 0 : (k >= h ? h - 1 : k);
                sum += tmp[kk * w + x];
            }
            for (int y = 0; y < h; y++) {
                dst[y * w + x] = sum * inv;
                int y_add = y + r + 1; if (y_add >= h) y_add = h - 1;
                int y_sub = y - r;     if (y_sub < 0) y_sub = 0;
                sum += tmp[y_add * w + x] - tmp[y_sub * w + x];
            }
        }
    }
    free(row_acc);
}

static void draw_text_styled(uint32_t *buf, int w, int h, const stbtt_fontinfo *fi,
                             double px_size, const char *txt, double letter_spacing,
                             double start_x, double baseline_y,
                             uint8_t cr, uint8_t cg, uint8_t cb, double alpha,
                             double glow1_blur, uint8_t g1r, uint8_t g1g, uint8_t g1b, double g1a,
                             double glow2_blur, uint8_t g2r, uint8_t g2g, uint8_t g2b, double g2a) {
    if (alpha <= 0.001) return;
    double tw = measure_text_w(fi, px_size, txt, letter_spacing, 0);
    double max_blur = glow2_blur > glow1_blur ? glow2_blur : glow1_blur;
    int pad = (int)ceil(max_blur * 1.4 + px_size * 0.4) + 4;
    int x0 = (int)floor(start_x - pad); if (x0 < 0) x0 = 0;
    int x1 = (int)ceil(start_x + tw + pad); if (x1 > w) x1 = w;
    int y0 = (int)floor(baseline_y - px_size * 1.3 - pad); if (y0 < 0) y0 = 0;
    int y1 = (int)ceil(baseline_y + px_size * 0.5 + pad); if (y1 > h) y1 = h;
    int mw = x1 - x0, mh = y1 - y0;
    if (mw <= 0 || mh <= 0) return;

    size_t npx = (size_t)mw * (size_t)mh;
    float *mask = (float *)calloc(npx, sizeof(float));
    if (!mask) return;
    rasterize_text_mask(fi, px_size, txt, letter_spacing, start_x, baseline_y, mask, mw, mh, x0, y0);

    if (glow2_blur > 0.0 && g2a > 0.001) {
        float *g2 = (float *)malloc(npx * sizeof(float));
        float *tmp = (float *)malloc(npx * sizeof(float));
        if (g2 && tmp) {
            blur_mask_gauss(mask, g2, tmp, mw, mh, glow2_blur);
            for (int y = 0; y < mh; y++) {
                for (int x = 0; x < mw; x++) {
                    float a = g2[y * mw + x];
                    if (a > 0.001f) blend_over_px(&buf[(y0 + y) * w + (x0 + x)], g2r, g2g, g2b, a * g2a * alpha);
                }
            }
        }
        free(g2); free(tmp);
    }

    if (glow1_blur > 0.0 && g1a > 0.001) {
        float *g1 = (float *)malloc(npx * sizeof(float));
        float *tmp = (float *)malloc(npx * sizeof(float));
        if (g1 && tmp) {
            blur_mask_gauss(mask, g1, tmp, mw, mh, glow1_blur);
            for (int y = 0; y < mh; y++) {
                for (int x = 0; x < mw; x++) {
                    float a = g1[y * mw + x];
                    if (a > 0.001f) blend_over_px(&buf[(y0 + y) * w + (x0 + x)], g1r, g1g, g1b, a * g1a * alpha);
                }
            }
        }
        free(g1); free(tmp);
    }

    for (int y = 0; y < mh; y++) {
        for (int x = 0; x < mw; x++) {
            float a = mask[y * mw + x];
            if (a > 0.001f) blend_over_px(&buf[(y0 + y) * w + (x0 + x)], cr, cg, cb, a * alpha);
        }
    }
    free(mask);
}

/* ─── Cached ECG Paper Grid ─────────────────────────────────────────────────── */
typedef struct {
    int w, h;
    float *alpha;
} GridCache;

static void build_grid_cache(GridCache *gc, int w, int h) {
    if (gc->alpha && gc->w == w && gc->h == h) return;
    free(gc->alpha);
    gc->w = w; gc->h = h;
    gc->alpha = (float *)calloc((size_t)w * (size_t)h, sizeof(float));
    if (!gc->alpha) return;

    double mm = fmax(6.0, fmin((double)w, (double)h) / 52.0);
    double oy = fmod(h * 0.52, mm);

    /* Vertical grid lines */
    for (int n = 0; ; n++) {
        double gx = n * mm;
        if (gx > w) break;
        double lw = (n % 5 == 0) ? 1.0 : 0.6;
        double ga = (n % 5 == 0) ? 0.075 : 0.028;
        int x0 = (int)floor(gx - lw * 0.5 - 0.5); if (x0 < 0) x0 = 0;
        int x1 = (int)ceil(gx + lw * 0.5 + 0.5);  if (x1 >= w) x1 = w - 1;
        for (int x = x0; x <= x1; x++) {
            double dist = fabs((x + 0.5) - gx);
            double cov = clamp01(lw * 0.5 + 0.5 - dist) * ga;
            if (cov > 0.0) {
                for (int y = 0; y < h; y++) {
                    float cur = gc->alpha[y * w + x];
                    gc->alpha[y * w + x] = cur + (float)cov * (1.0f - cur);
                }
            }
        }
    }
    /* Horizontal grid lines */
    for (int m = 0; ; m++) {
        double gy = oy + m * mm;
        if (gy > h) break;
        double lw = (m % 5 == 0) ? 1.0 : 0.6;
        double ga = (m % 5 == 0) ? 0.075 : 0.028;
        int y0 = (int)floor(gy - lw * 0.5 - 0.5); if (y0 < 0) y0 = 0;
        int y1 = (int)ceil(gy + lw * 0.5 + 0.5);  if (y1 >= h) y1 = h - 1;
        for (int y = y0; y <= y1; y++) {
            double dist = fabs((y + 0.5) - gy);
            double cov = clamp01(lw * 0.5 + 0.5 - dist) * ga;
            if (cov > 0.0) {
                for (int x = 0; x < w; x++) {
                    float cur = gc->alpha[y * w + x];
                    gc->alpha[y * w + x] = cur + (float)cov * (1.0f - cur);
                }
            }
        }
    }
}

/* ─── Render Heartbeat / Simple / Shutdown / Restart Frame ──────────────────── */
typedef enum {
    THEME_HEARTBEAT = 0,
    THEME_SIMPLE = 1
} BootTheme;

typedef enum {
    MODE_BOOT = 0,
    MODE_SHUTDOWN = 1,
    MODE_RESTART = 2
} PowerMode;

static const char *STAGES_TEXT[6] = {
    "INITIALIZING MONITOR",
    "STARTING SERVICES",
    "SECURING SYSTEM",
    "CONNECTING NETWORK",
    "LOADING APPS",
    "READY"
};
static const double STAGES_PROG[6] = { 0.0, 0.15, 0.4, 0.62, 0.82, 1.0 };

static double css_clamp(double mn, double val, double mx) {
    return val < mn ? mn : (val > mx ? mx : val);
}

static void render_frame(uint32_t *buf, int w, int h, double t_sec,
                         const HeartbeatSchedule *sched, const KainFonts *fonts,
                         GridCache *gcache, int reduced_motion,
                         BootTheme theme, PowerMode pmode,
                         const char *override_status, double override_prog,
                         double master_fade) {
    /* Pure black #000000 background */
    for (int i = 0; i < w * h; i++) buf[i] = 0xFF000000U;

    if (pmode != MODE_BOOT) {
        double wm_sz = css_clamp(34.0, 0.09 * w, 84.0);
        double wm_ls = 0.3 * wm_sz;
        double wm_w = measure_text_w(&fonts->bold, wm_sz, "\xE2\x97\x86 KAIN", wm_ls, 1);
        double wm_x = (w + wm_ls - wm_w) * 0.5;
        double sub_sz = css_clamp(11.0, 0.022 * w, 15.0);
        double sub_ls = 0.35 * sub_sz;
        double sub_w = measure_text_w(&fonts->reg, sub_sz, "OBSIDIAN NEON", sub_ls, 1);
        double sub_x = (w + sub_ls - sub_w) * 0.5;

        double cy = h * 0.5;
        double R = fmin((double)w, (double)h) * 0.35;
        draw_radial_grad_3(buf, w, h, w * 0.5, cy, R, 0.5,
                           236, 72, 153, 0.24 * master_fade,
                           139, 92, 246, 0.12 * master_fade,
                           34, 211, 238, 0.0);

        double wm_base_y = cy - 4.0;
        draw_text_styled(buf, w, h, &fonts->bold, wm_sz, "\xE2\x97\x86 KAIN", wm_ls, wm_x, wm_base_y,
                         245, 243, 255, master_fade,
                         18.0, 236, 72, 153, 0.45,
                         48.0, 139, 92, 246, 0.30);
        draw_text_styled(buf, w, h, &fonts->reg, sub_sz, "OBSIDIAN NEON", sub_ls, sub_x, wm_base_y + 14.0 + sub_sz,
                         167, 139, 250, master_fade,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);

        const char *msg = (pmode == MODE_SHUTDOWN) ? "SHUTTING DOWN SYSTEM" : "RESTARTING SYSTEM";
        double st_sz = 13.0, st_ls = 0.2 * st_sz;
        double st_w = measure_text_w(&fonts->reg, st_sz, msg, st_ls, 1);
        draw_text_styled(buf, w, h, &fonts->reg, st_sz, msg, st_ls, (w + st_ls - st_w) * 0.5, h - 51.0,
                         167, 139, 250, master_fade,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);
        return;
    }

    if (theme == THEME_SIMPLE) {
        double wm_sz = css_clamp(34.0, 0.09 * w, 84.0);
        double wm_ls = 0.3 * wm_sz;
        double wm_w = measure_text_w(&fonts->bold, wm_sz, "\xE2\x97\x86 KAIN", wm_ls, 1);
        double wm_x = (w + wm_ls - wm_w) * 0.5;
        double sub_sz = css_clamp(11.0, 0.022 * w, 15.0);
        double sub_ls = 0.35 * sub_sz;
        double sub_w = measure_text_w(&fonts->reg, sub_sz, "OBSIDIAN NEON", sub_ls, 1);
        double sub_x = (w + sub_ls - sub_w) * 0.5;
        double wm_base_y = h * 0.5 - 4.0;
        draw_text_styled(buf, w, h, &fonts->bold, wm_sz, "\xE2\x97\x86 KAIN", wm_ls, wm_x, wm_base_y,
                         245, 243, 255, master_fade,
                         18.0, 236, 72, 153, 0.35, 0.0, 0, 0, 0, 0.0);
        draw_text_styled(buf, w, h, &fonts->reg, sub_sz, "OBSIDIAN NEON", sub_ls, sub_x, wm_base_y + 14.0 + sub_sz,
                         167, 139, 250, master_fade,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);

        double prog = override_prog >= 0.0 ? clamp01(override_prog) : clamp01((t_sec - sched->T0) / (sched->tIgn - sched->T0));
        const char *st_txt = override_status ? override_status : STAGES_TEXT[5];
        if (!override_status) {
            for (int s = 5; s >= 0; s--) {
                if (prog >= STAGES_PROG[s]) { st_txt = STAGES_TEXT[s]; break; }
            }
        }
        double st_sz = 13.0, st_ls = 0.2 * st_sz;
        double st_w = measure_text_w(&fonts->reg, st_sz, st_txt, st_ls, 1);
        draw_text_styled(buf, w, h, &fonts->reg, st_sz, st_txt, st_ls, (w + st_ls - st_w) * 0.5, h - 51.0,
                         167, 139, 250, master_fade,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);

        int bx0 = (int)(w * 0.15 + 0.5), bx1 = (int)(w * 0.85 + 0.5);
        int bw = bx1 - bx0, by = h - 32;
        int fw = (int)(bw * prog + 0.5);
        for (int y = by; y < by + 2 && y < h; y++) {
            for (int x = bx0; x < bx1 && x < w; x++) {
                blend_over_px(&buf[y * w + x], 167, 139, 250, 0.2 * master_fade);
                if (x - bx0 < fw && fw > 0) {
                    int c[3];
                    ecg_color((double)(x - bx0) / (double)fw, c);
                    blend_over_px(&buf[y * w + x], (uint8_t)c[0], (uint8_t)c[1], (uint8_t)c[2], master_fade);
                }
            }
        }
        return;
    }

    /* ── Heartbeat ECG Theme (exact index.html parity) ── */
    double t = reduced_motion ? 9.0 : t_sec;
    double T0 = sched->T0;
    double tIgn = sched->tIgn;
    double tau = t - T0;
    double baseY = h * 0.52;
    double amp = fmin(h * 0.21, 160.0);
    double pxPerSec = w / 3.2;
    double MAXR = hypot((double)w, (double)h) * 0.6;
    double introA = clamp01(t / T0);
    double out = clamp01((t - tIgn) / 0.9);

    /* 1. Paper grid */
    build_grid_cache(gcache, w, h);
    double gridA = introA * (1.0 - 0.65 * out) * master_fade;
    if (gcache->alpha && gridA > 0.001) {
        for (int i = 0; i < w * h; i++) {
            float ga = gcache->alpha[i] * (float)gridA;
            if (ga > 0.0005f) blend_over_px(&buf[i], 139, 92, 246, (double)ga);
        }
    }

    /* 2. Sweep sample arrays & phosphor trace */
    char bpm_buf[16] = "--";
    int heart_beat_active = 0;
    if (reduced_motion) {
        snprintf(bpm_buf, sizeof(bpm_buf), "72");
    }

    if (!reduced_motion && tau >= 0.0) {
        double *yArr = (double *)malloc((size_t)(w + 2) * sizeof(double));
        double *tArr = (double *)malloc((size_t)(w + 2) * sizeof(double));
        if (yArr && tArr) {
            for (int i = 0; i < w + 2; i++) { yArr[i] = baseY; tArr[i] = -999.0; }
            double dt = 1.0 / pxPerSec;
            for (double tt = 0.0; tt <= tau + 1e-9; tt += dt) {
                int x = (int)floor(fmod(tt * pxPerSec, (double)w));
                if (x >= 0 && x < w) {
                    yArr[x] = baseY - amp * ecg_sig(sched, tt);
                    tArr[x] = tt;
                }
            }
            const Beat *lastBeat = NULL;
            for (int bi = 0; bi < sched->nbeats; bi++) {
                if (sched->beats[bi].t <= tau) {
                    if (T0 + sched->beats[bi].t < tIgn + 3.0) lastBeat = &sched->beats[bi];
                }
            }
            double pulse = 0.0;
            if (lastBeat) {
                double dtBeat = tau - lastBeat->t;
                snprintf(bpm_buf, sizeof(bpm_buf), "%d", (int)llround(60.0 / lastBeat->RR));
                pulse = pow(0.92, fmax(0.0, dtBeat * 60.0));
                if (dtBeat >= 0.0 && dtBeat < 0.12) heart_beat_active = 1;
            }

            int headX = (int)floor(fmod(tau * pxPerSec, (double)w));
            if (headX < 0) headX = 0;
            if (headX >= w) headX = w - 1;
            double hy = (tArr[headX] > -900.0) ? yArr[headX] : baseY;

            /* Beat flash radial gradient */
            if (pulse > 0.02 && out < 1.0) {
                double fr = fmin((double)w, (double)h) * 0.45;
                draw_radial_grad_2(buf, w, h, (double)headX, hy, fr,
                                   236, 72, 153, pulse * 0.12 * (1.0 - out) * master_fade,
                                   0, 0, 0, 0.0);
            }

            /* Phosphor trace (CH=5 segments, additive lighter blend) */
            double life = ((double)w / pxPerSec) * 0.92;
            double gap = fmax(26.0, w * 0.035);
            const int CH = 5;
            for (int x0 = 0; x0 < w - 1; x0 += CH) {
                if (tArr[x0] < -900.0) continue;
                int ahead = (x0 - headX + w) % w;
                if (ahead > 0 && ahead < (int)gap) continue;
                double age = tau - tArr[x0];
                if (age < 0.0 || age > life) continue;
                double a = pow(1.0 - age / life, 1.5) * (1.0 - out) * master_fade;
                if (a < 0.02) continue;

                double px_pts[6], py_pts[6];
                px_pts[0] = (double)x0; py_pts[0] = yArr[x0];
                int npts = 1, ok = 1;
                for (int j = 1; j <= CH && x0 + j < w; j++) {
                    int xx = x0 + j;
                    if (tArr[xx] < -900.0 || fabs(tArr[xx] - tArr[xx - 1]) > 0.06) {
                        ok = 0; break;
                    }
                    px_pts[npts] = (double)xx;
                    py_pts[npts] = yArr[xx];
                    npts++;
                }
                if (!ok && npts < 2) continue;
                if (npts < 2) continue;

                int cc[3];
                ecg_color((double)x0 / (double)w, cc);
                draw_aa_polyline_add(buf, w, h, px_pts, py_pts, npts, 5.0,
                                     (uint8_t)cc[0], (uint8_t)cc[1], (uint8_t)cc[2], a * 0.07);
                int r2 = cc[0] + 40; if (r2 > 255) r2 = 255;
                int g2 = cc[1] + 40; if (g2 > 255) g2 = 255;
                int b2 = cc[2] + 40; if (b2 > 255) b2 = 255;
                draw_aa_polyline_add(buf, w, h, px_pts, py_pts, npts, 1.9,
                                     (uint8_t)r2, (uint8_t)g2, (uint8_t)b2, a);
            }

            /* Bright writing head */
            if (out < 1.0) {
                draw_radial_grad_3(buf, w, h, (double)headX, hy, 16.0, 0.35,
                                   255, 255, 255, 0.95 * (1.0 - out) * master_fade,
                                   244, 114, 182, 0.50 * (1.0 - out) * master_fade,
                                   244, 114, 182, 0.0);
            }
        }
        free(yArr);
        free(tArr);
    }

    /* Power-on dot (t < T0) */
    if (!reduced_motion && t < T0) {
        double da = (0.5 + 0.5 * sin(t * 14.0)) * master_fade;
        draw_aa_circle_fill(buf, w, h, 3.0, baseY, 4.0, 196, 181, 253, da);
    }

    /* 3. Ignition radial bloom & SINGLE shockwave ring */
    double ig = reduced_motion ? 1.0 : clamp01((t - tIgn) / 1.3);
    double e = reduced_motion ? 0.0 : ecg_env(sched, tau);
    if (ig > 0.0) {
        double cx = w * 0.5, cy = h * 0.5;
        double R = fmin((double)w, (double)h) * (0.2 + 0.18 * ig + 0.05 * e);
        draw_radial_grad_3(buf, w, h, cx, cy, R, 0.5,
                           236, 72, 153, 0.30 * ig * (0.8 + 0.2 * e) * master_fade,
                           139, 92, 246, 0.14 * ig * master_fade,
                           34, 211, 238, 0.0);
        if (!reduced_motion) {
            double rr = sstep(clamp01((t - tIgn) / 1.4)) * MAXR;
            double ra = 1.0 - clamp01((t - tIgn) / 1.4);
            if (ra > 0.0) {
                draw_aa_ring(buf, w, h, cx, cy, rr, 2.5, 236, 72, 153, 0.55 * ra * master_fade);
            }
        }
    }

    /* 4. Top-left HUD (#hr) */
    double hr_op = ((t > T0) ? 1.0 : 0.0) * (1.0 - clamp01((t - tIgn) / 0.6)) * master_fade;
    if (hr_op > 0.005) {
        double hr_x = w * 0.05;
        double lead_top = 64.0;
        double lead_sz = 11.0;
        double lead_ls = 0.22 * lead_sz;
        double reg_scale = stbtt_ScaleForMappingEmToPixels(&fonts->reg, (float)lead_sz);
        double lead_base_y = lead_top + 1.0 + fonts->reg_asc * reg_scale;
        draw_text_styled(buf, w, h, &fonts->reg, lead_sz, "ECG \xC2\xB7 LEAD II \xC2\xB7 25 MM/S",
                         lead_ls, hr_x, lead_base_y,
                         167, 139, 250, 0.85 * hr_op,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);

        double bpm_sz = css_clamp(40.0, 0.08 * w, 64.0);
        double heart_sz = css_clamp(22.0, 0.04 * w, 30.0) * (heart_beat_active ? 1.4 : 1.0);
        double num_top = lead_top + 13.0 + 4.0;
        double bpm_scale = stbtt_ScaleForMappingEmToPixels(&fonts->reg, (float)bpm_sz);
        double bpm_base_y = num_top + fonts->reg_asc * bpm_scale * 0.86;

        double heart_w = measure_text_w(&fonts->reg, heart_sz, "\xE2\x99\xA5", 0.0, 0);
        draw_text_styled(buf, w, h, &fonts->reg, heart_sz, "\xE2\x99\xA5", 0.0, hr_x, bpm_base_y,
                         236, 72, 153, hr_op,
                         14.0, 236, 72, 153, 0.8, 0.0, 0, 0, 0, 0.0);

        double bpm_x = hr_x + heart_w + 10.0;
        double bpm_w = measure_text_w(&fonts->reg, bpm_sz, bpm_buf, 0.0, 0);
        draw_text_styled(buf, w, h, &fonts->reg, bpm_sz, bpm_buf, 0.0, bpm_x, bpm_base_y,
                         236, 72, 153, hr_op,
                         14.0, 236, 72, 153, 0.35, 0.0, 0, 0, 0, 0.0);

        double unit_x = bpm_x + bpm_w + 10.0;
        draw_text_styled(buf, w, h, &fonts->reg, 13.0, "bpm", 0.15 * 13.0, unit_x, bpm_base_y,
                         167, 139, 250, hr_op,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);
    }

    /* 5. Centered Wordmark ("◆ KAIN" + "OBSIDIAN NEON") */
    double wm = reduced_motion ? 1.0 : sstep(clamp01((t - tIgn - 0.15) / 1.0));
    if (ig > 0.0 && wm > 0.005) {
        double sc = 1.0 + 0.035 * e;
        double wm_sz = css_clamp(34.0, 0.09 * w, 84.0) * sc;
        double sub_sz = css_clamp(11.0, 0.022 * w, 15.0) * sc;
        double wm_ls = (0.6 - 0.3 * wm) * wm_sz;
        double sub_ls = 0.35 * sub_sz;

        double wm_w = measure_text_w(&fonts->bold, wm_sz, "\xE2\x97\x86 KAIN", wm_ls, 1);
        double sub_w = measure_text_w(&fonts->reg, sub_sz, "OBSIDIAN NEON", sub_ls, 1);
        double wm_x = (w + wm_ls - wm_w) * 0.5;
        double sub_x = (w + wm_ls - sub_w) * 0.5;

        double b_scale = stbtt_ScaleForMappingEmToPixels(&fonts->bold, (float)wm_sz);
        double r_scale = stbtt_ScaleForMappingEmToPixels(&fonts->reg, (float)sub_sz);
        double wm_lh = (fonts->bold_asc - fonts->bold_desc + fonts->bold_gap) * b_scale;
        double sub_lh = (fonts->reg_asc - fonts->reg_desc + fonts->reg_gap) * r_scale;
        double total_h = wm_lh + 14.0 * sc + sub_lh;
        double box_top = h * 0.5 - total_h * 0.5;

        double wm_base_y = box_top + fonts->bold_asc * b_scale;
        double sub_base_y = box_top + wm_lh + 14.0 * sc + fonts->reg_asc * r_scale;

        draw_text_styled(buf, w, h, &fonts->bold, wm_sz, "\xE2\x97\x86 KAIN", wm_ls, wm_x, wm_base_y,
                         245, 243, 255, wm * master_fade,
                         18.0, 236, 72, 153, 0.45,
                         48.0, 139, 92, 246, 0.30);
        draw_text_styled(buf, w, h, &fonts->reg, sub_sz, "OBSIDIAN NEON", sub_ls, sub_x, sub_base_y,
                         167, 139, 250, wm * master_fade,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);
    }

    /* 6. Bottom Status & 2px Gradient Progress Bar */
    double prog = (override_prog >= 0.0) ? clamp01(override_prog) : clamp01((t - T0) / (tIgn - T0));
    const char *st_txt = override_status ? override_status : STAGES_TEXT[0];
    if (!override_status) {
        for (int s = 5; s >= 0; s--) {
            if (prog >= STAGES_PROG[s]) { st_txt = STAGES_TEXT[s]; break; }
        }
    }
    double st_op = (1.0 - out * 0.85) * master_fade;
    if (st_op > 0.005) {
        double st_sz = 13.0, st_ls = 0.2 * st_sz;
        double st_w = measure_text_w(&fonts->reg, st_sz, st_txt, st_ls, 1);
        double st_x = (w + st_ls - st_w) * 0.5;
        double st_base_y = h - 48.0 - 3.0;
        draw_text_styled(buf, w, h, &fonts->reg, st_sz, st_txt, st_ls, st_x, st_base_y,
                         167, 139, 250, st_op,
                         0.0, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0.0);
    }

    double bar_op = (1.0 - out) * master_fade;
    if (bar_op > 0.005) {
        int bx0 = (int)floor(w * 0.15 + 0.5);
        int bx1 = (int)floor(w * 0.85 + 0.5);
        int bw = bx1 - bx0;
        int by = h - 32;
        int fw = (int)floor(bw * prog + 0.5);
        /* Bar glow */
        if (fw > 0) {
            for (int y = by - 4; y <= by + 5; y++) {
                if (y < 0 || y >= h) continue;
                double dy = (y < by) ? (by - y) : (y > by + 1 ? (y - (by + 1)) : 0.0);
                double ga = exp(-(dy * dy) / 8.0) * 0.30 * bar_op;
                for (int x = bx0; x < bx0 + fw && x < w; x++) {
                    blend_over_px(&buf[y * w + x], 236, 72, 153, ga);
                }
            }
        }
        /* Bar track & gradient fill */
        for (int y = by; y < by + 2 && y < h; y++) {
            for (int x = bx0; x < bx1 && x < w; x++) {
                blend_over_px(&buf[y * w + x], 167, 139, 250, 0.2 * bar_op);
                if (x - bx0 < fw && fw > 0) {
                    int c[3];
                    ecg_color((double)(x - bx0) / (double)fw, c);
                    blend_over_px(&buf[y * w + x], (uint8_t)c[0], (uint8_t)c[1], (uint8_t)c[2], bar_op);
                }
            }
        }
    }
}

/* ─── Display Backend (DRM/KMS with drmDropMaster + /dev/fb0 fallback) ─────── */
typedef struct {
    int is_drm;
    int fd;
    int w, h;
    int stride_px;
    uint32_t *map;
    size_t map_size;
    /* DRM fields */
    uint32_t fb_id, dumb_handle, crtc_id, conn_id;
    struct k_drm_mode_modeinfo mode;
} DisplayTarget;

static int open_drm_target(DisplayTarget *dt) {
    const char *cards[2] = { "/dev/dri/card0", "/dev/dri/card1" };
    for (int ci = 0; ci < 2; ci++) {
        int fd = open(cards[ci], O_RDWR | O_CLOEXEC);
        if (fd < 0) continue;

        ioctl(fd, KAIN_DRM_SET_MASTER, 0);

        struct k_drm_mode_card_res res;
        memset(&res, 0, sizeof(res));
        if (ioctl(fd, KAIN_DRM_MODE_GETRESOURCES, &res) < 0 ||
            res.count_connectors == 0 || res.count_crtcs == 0) {
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        uint32_t *conns = calloc(res.count_connectors, sizeof(uint32_t));
        uint32_t *crtcs = calloc(res.count_crtcs, sizeof(uint32_t));
        uint32_t *fbs   = calloc(res.count_fbs ? res.count_fbs : 1, sizeof(uint32_t));
        uint32_t *encs  = calloc(res.count_encoders ? res.count_encoders : 1, sizeof(uint32_t));
        if (!conns || !crtcs || !fbs || !encs) {
            free(conns); free(crtcs); free(fbs); free(encs);
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }
        res.connector_id_ptr = (uint64_t)(uintptr_t)conns;
        res.crtc_id_ptr = (uint64_t)(uintptr_t)crtcs;
        res.fb_id_ptr = (uint64_t)(uintptr_t)fbs;
        res.encoder_id_ptr = (uint64_t)(uintptr_t)encs;

        if (ioctl(fd, KAIN_DRM_MODE_GETRESOURCES, &res) < 0) {
            free(conns); free(crtcs); free(fbs); free(encs);
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        int found = 0;
        uint32_t chosen_conn = 0, chosen_crtc = 0;
        struct k_drm_mode_modeinfo chosen_mode;
        memset(&chosen_mode, 0, sizeof(chosen_mode));

        for (uint32_t i = 0; i < res.count_connectors && !found; i++) {
            struct k_drm_mode_get_connector conn;
            memset(&conn, 0, sizeof(conn));
            conn.connector_id = conns[i];
            if (ioctl(fd, KAIN_DRM_MODE_GETCONNECTOR, &conn) < 0) continue;
            if (conn.connection != 1 || conn.count_modes == 0) continue;

            struct k_drm_mode_modeinfo *modes = calloc(conn.count_modes, sizeof(struct k_drm_mode_modeinfo));
            uint32_t *c_encs = calloc(conn.count_encoders ? conn.count_encoders : 1, sizeof(uint32_t));
            uint32_t *props = calloc(conn.count_props ? conn.count_props : 1, sizeof(uint32_t));
            uint64_t *pvals = calloc(conn.count_props ? conn.count_props : 1, sizeof(uint64_t));
            if (modes && c_encs && props && pvals) {
                conn.modes_ptr = (uint64_t)(uintptr_t)modes;
                conn.encoders_ptr = (uint64_t)(uintptr_t)c_encs;
                conn.props_ptr = (uint64_t)(uintptr_t)props;
                conn.prop_values_ptr = (uint64_t)(uintptr_t)pvals;
                if (ioctl(fd, KAIN_DRM_MODE_GETCONNECTOR, &conn) == 0 && conn.count_modes > 0) {
                    chosen_mode = modes[0];
                    chosen_conn = conn.connector_id;
                    if (conn.encoder_id) {
                        struct k_drm_mode_get_encoder enc;
                        memset(&enc, 0, sizeof(enc));
                        enc.encoder_id = conn.encoder_id;
                        if (ioctl(fd, KAIN_DRM_MODE_GETENCODER, &enc) == 0 && enc.crtc_id) {
                            chosen_crtc = enc.crtc_id;
                        }
                    }
                    if (!chosen_crtc) chosen_crtc = crtcs[0];
                    found = 1;
                }
            }
            free(modes); free(c_encs); free(props); free(pvals);
        }
        free(conns); free(crtcs); free(fbs); free(encs);

        if (!found || chosen_mode.hdisplay == 0 || chosen_mode.vdisplay == 0) {
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        struct k_drm_mode_create_dumb creq;
        memset(&creq, 0, sizeof(creq));
        creq.width = chosen_mode.hdisplay;
        creq.height = chosen_mode.vdisplay;
        creq.bpp = 32;
        if (ioctl(fd, KAIN_DRM_MODE_CREATE_DUMB, &creq) < 0) {
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        struct k_drm_mode_fb_cmd fbcmd;
        memset(&fbcmd, 0, sizeof(fbcmd));
        fbcmd.width = creq.width;
        fbcmd.height = creq.height;
        fbcmd.pitch = creq.pitch;
        fbcmd.bpp = 32;
        fbcmd.depth = 24;
        fbcmd.handle = creq.handle;
        if (ioctl(fd, KAIN_DRM_MODE_ADDFB, &fbcmd) < 0) {
            struct k_drm_mode_destroy_dumb dreq = { creq.handle };
            ioctl(fd, KAIN_DRM_MODE_DESTROY_DUMB, &dreq);
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        struct k_drm_mode_map_dumb mreq;
        memset(&mreq, 0, sizeof(mreq));
        mreq.handle = creq.handle;
        if (ioctl(fd, KAIN_DRM_MODE_MAP_DUMB, &mreq) < 0) {
            ioctl(fd, KAIN_DRM_MODE_RMFB, &fbcmd.fb_id);
            struct k_drm_mode_destroy_dumb dreq = { creq.handle };
            ioctl(fd, KAIN_DRM_MODE_DESTROY_DUMB, &dreq);
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        void *map = mmap(0, (size_t)creq.size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, (off_t)mreq.offset);
        if (map == MAP_FAILED) {
            ioctl(fd, KAIN_DRM_MODE_RMFB, &fbcmd.fb_id);
            struct k_drm_mode_destroy_dumb dreq = { creq.handle };
            ioctl(fd, KAIN_DRM_MODE_DESTROY_DUMB, &dreq);
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        struct k_drm_mode_crtc crtc_set;
        memset(&crtc_set, 0, sizeof(crtc_set));
        crtc_set.crtc_id = chosen_crtc;
        crtc_set.fb_id = fbcmd.fb_id;
        crtc_set.set_connectors_ptr = (uint64_t)(uintptr_t)&chosen_conn;
        crtc_set.count_connectors = 1;
        crtc_set.mode_valid = 1;
        crtc_set.mode = chosen_mode;
        if (ioctl(fd, KAIN_DRM_MODE_SETCRTC, &crtc_set) < 0) {
            munmap(map, (size_t)creq.size);
            ioctl(fd, KAIN_DRM_MODE_RMFB, &fbcmd.fb_id);
            struct k_drm_mode_destroy_dumb dreq = { creq.handle };
            ioctl(fd, KAIN_DRM_MODE_DESTROY_DUMB, &dreq);
            ioctl(fd, KAIN_DRM_DROP_MASTER, 0);
            close(fd);
            continue;
        }

        memset(dt, 0, sizeof(*dt));
        dt->is_drm = 1;
        dt->fd = fd;
        dt->w = (int)creq.width;
        dt->h = (int)creq.height;
        dt->stride_px = (int)(creq.pitch / 4);
        dt->map = (uint32_t *)map;
        dt->map_size = (size_t)creq.size;
        dt->fb_id = fbcmd.fb_id;
        dt->dumb_handle = creq.handle;
        dt->crtc_id = chosen_crtc;
        dt->conn_id = chosen_conn;
        dt->mode = chosen_mode;
        return 0;
    }
    return -1;
}

static int open_fb_target(DisplayTarget *dt) {
    int fd = open("/dev/fb0", O_RDWR | O_CLOEXEC);
    if (fd < 0) return -1;
    struct fb_var_screeninfo vinfo;
    struct fb_fix_screeninfo finfo;
    if (ioctl(fd, FBIOGET_VSCREENINFO, &vinfo) < 0 ||
        ioctl(fd, FBIOGET_FSCREENINFO, &finfo) < 0) {
        close(fd);
        return -1;
    }
    void *map = mmap(NULL, finfo.smem_len, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (map == MAP_FAILED) {
        close(fd);
        return -1;
    }
    memset(dt, 0, sizeof(*dt));
    dt->is_drm = 0;
    dt->fd = fd;
    dt->w = (int)vinfo.xres;
    dt->h = (int)vinfo.yres;
    dt->stride_px = (int)(finfo.line_length / 4);
    dt->map = (uint32_t *)map;
    dt->map_size = finfo.smem_len;
    return 0;
}

static void present_target(const DisplayTarget *dt, const uint32_t *back) {
    for (int y = 0; y < dt->h; y++) {
        memcpy(dt->map + (size_t)y * (size_t)dt->stride_px,
               back + (size_t)y * (size_t)dt->w,
               (size_t)dt->w * sizeof(uint32_t));
    }
}

static void close_display_target(DisplayTarget *dt) {
    if (dt->fd < 0) return;
    if (dt->map && dt->map != MAP_FAILED) {
        munmap(dt->map, dt->map_size);
        dt->map = NULL;
    }
    if (dt->is_drm) {
        if (dt->fb_id) ioctl(dt->fd, KAIN_DRM_MODE_RMFB, &dt->fb_id);
        if (dt->dumb_handle) {
            struct k_drm_mode_destroy_dumb dreq = { dt->dumb_handle };
            ioctl(dt->fd, KAIN_DRM_MODE_DESTROY_DUMB, &dreq);
        }
        /* Explicit drmDropMaster so kain-compositor immediately acquires DRM master */
        ioctl(dt->fd, KAIN_DRM_DROP_MASTER, 0);
    }
    close(dt->fd);
    dt->fd = -1;
}

/* ─── Runtime Boot State & Config Helpers ───────────────────────────────────── */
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

static void read_status_file(char *label_out, size_t label_sz, double *pct_out) {
    *pct_out = -1.0;
    label_out[0] = '\0';
    FILE *f = fopen("/run/kain-boot-status", "r");
    if (!f) return;
    char buf[160];
    if (fgets(buf, sizeof(buf), f)) {
        char *nl = strchr(buf, '\n');
        if (nl) *nl = '\0';
        char *sp = strchr(buf, ' ');
        if (sp) {
            *sp = '\0';
            int pct = atoi(buf);
            if (pct >= 0 && pct <= 100) *pct_out = pct / 100.0;
            const char *lbl = sp + 1;
            while (*lbl == ' ') lbl++;
            size_t i = 0;
            for (; lbl[i] && i + 1 < label_sz; i++) {
                label_out[i] = (char)toupper((unsigned char)lbl[i]);
            }
            label_out[i] = '\0';
        }
    }
    fclose(f);
}

static int detect_reduced_motion(int flag_arg) {
    if (flag_arg) return 1;
    const char *env = getenv("KAIN_REDUCED_MOTION");
    if (env && strcmp(env, "1") == 0) return 1;
    if (access("/etc/kain/reduced_motion", F_OK) == 0) return 1;
    if (access("/run/kain-reduced-motion", F_OK) == 0) return 1;
    return 0;
}

static BootTheme detect_theme(const char *arg_theme) {
    if (arg_theme) {
        return (strcmp(arg_theme, "simple") == 0) ? THEME_SIMPLE : THEME_HEARTBEAT;
    }
    const char *env = getenv("KAIN_BOOT_THEME");
    if (env && strcmp(env, "simple") == 0) return THEME_SIMPLE;
    FILE *f = fopen("/etc/kain/boot_theme", "r");
    if (f) {
        char buf[32];
        if (fgets(buf, sizeof(buf), f) && strncmp(buf, "simple", 6) == 0) {
            fclose(f);
            return THEME_SIMPLE;
        }
        fclose(f);
    }
    return THEME_HEARTBEAT;
}

static double mono_sec(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void sleep_us(long us) {
    struct timespec req;
    req.tv_sec = us / 1000000L;
    req.tv_nsec = (us % 1000000L) * 1000L;
    nanosleep(&req, NULL);
}

/* ─── main ──────────────────────────────────────────────────────────────────── */
int main(int argc, char **argv) {
    int stage = 0;
    int anim_pct = 100;
    int watch = 0;
    int rm_arg = 0;
    const char *theme_arg = NULL;
    PowerMode pmode = MODE_BOOT;
    int render_png = 0;
    int png_w = 0, png_h = 0;
    double png_t = 0.0;
    const char *png_out = NULL;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--stage=fade") == 0) stage = 5;
        else if (strncmp(argv[i], "--stage=", 8) == 0) stage = atoi(argv[i] + 8);
        else if (strncmp(argv[i], "--anim-pct=", 11) == 0) anim_pct = atoi(argv[i] + 11);
        else if (strcmp(argv[i], "--watch") == 0) watch = 1;
        else if (strcmp(argv[i], "--reduced-motion") == 0) rm_arg = 1;
        else if (strcmp(argv[i], "--shutdown") == 0) pmode = MODE_SHUTDOWN;
        else if (strcmp(argv[i], "--restart") == 0) pmode = MODE_RESTART;
        else if (strncmp(argv[i], "--theme=", 8) == 0) theme_arg = argv[i] + 8;
        else if (strcmp(argv[i], "--render-png") == 0 && i + 4 < argc) {
            render_png = 1;
            png_w = atoi(argv[++i]);
            png_h = atoi(argv[++i]);
            png_t = atof(argv[++i]);
            png_out = argv[++i];
        }
    }

    int reduced = detect_reduced_motion(rm_arg);
    BootTheme theme = detect_theme(theme_arg);

    KainFonts fonts;
    if (init_fonts(&fonts) != 0) {
        fprintf(stderr, "kain-splash: failed to initialize embedded DejaVu fonts\n");
        return 1;
    }

    HeartbeatSchedule sched;
    init_schedule(&sched);
    GridCache gcache = {0, 0, NULL};

    /* Deterministic PNG output mode (no DRM/fbdev needed) */
    if (render_png) {
        if (png_w <= 0 || png_h <= 0 || !png_out) {
            fprintf(stderr, "Usage: kain-splash --render-png <w> <h> <t> <out.png>\n");
            return 2;
        }
        uint32_t *back = (uint32_t *)malloc((size_t)png_w * (size_t)png_h * sizeof(uint32_t));
        if (!back) return 1;
        render_frame(back, png_w, png_h, png_t, &sched, &fonts, &gcache,
                     reduced, theme, pmode, NULL, -1.0, 1.0);
        int rc = write_png_xrgb(png_out, back, png_w, png_h);
        free(back);
        free(gcache.alpha);
        if (rc != 0) {
            fprintf(stderr, "kain-splash: failed writing %s\n", png_out);
            return 1;
        }
        return 0;
    }

    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = on_signal;
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGINT, &sa, NULL);

    DisplayTarget dt;
    dt.fd = -1;
    if (open_drm_target(&dt) != 0 && open_fb_target(&dt) != 0) {
        perror("kain-splash: open DRM/fb0");
        free(gcache.alpha);
        return 1;
    }

    uint32_t *back = (uint32_t *)malloc((size_t)dt.w * (size_t)dt.h * sizeof(uint32_t));
    if (!back) {
        close_display_target(&dt);
        free(gcache.alpha);
        return 1;
    }

    if (pmode != MODE_BOOT) {
        int frames = reduced ? 1 : 20;
        for (int f = 0; f < frames; f++) {
            double fade = reduced ? 1.0 : (1.0 - (double)f / (double)(frames - 1));
            render_frame(back, dt.w, dt.h, 0.0, &sched, &fonts, &gcache,
                         reduced, theme, pmode, NULL, -1.0, fade);
            present_target(&dt, back);
            if (!reduced) sleep_us(20000);
        }
    } else if (watch) {
        double t0 = mono_sec();
        double fade_start = -1.0;
        while (!g_stop_requested) {
            double elapsed = mono_sec() - t0;
            int cur_stage = read_stage_file();
            char custom_lbl[128];
            double custom_pct = -1.0;
            read_status_file(custom_lbl, sizeof(custom_lbl), &custom_pct);

            static const char *STAGE_LABELS[5] = {
                "INITIALIZING MONITOR",
                "SECURING SYSTEM",
                "STARTING SERVICES",
                "CONNECTING NETWORK",
                "READY"
            };
            const char *lbl = custom_lbl[0] ? custom_lbl : STAGE_LABELS[cur_stage - 1];
            double prog = (custom_pct >= 0.0) ? custom_pct : (cur_stage >= 5 ? 1.0 : (cur_stage * 0.22));

            /* Advance timeline smoothly, snapping toward ignition when stage >= 4/fade */
            double anim_t = elapsed;
            if (cur_stage >= 5 && fade_start < 0.0) {
                fade_start = elapsed;
            }
            if (fade_start >= 0.0) {
                double since_fade = elapsed - fade_start;
                if (anim_t < sched.tIgn + 0.8) anim_t = sched.tIgn + 0.8 + since_fade;
                double fade_alpha = reduced ? 0.0 : clamp01(1.0 - since_fade / 0.35);
                render_frame(back, dt.w, dt.h, anim_t, &sched, &fonts, &gcache,
                             reduced, theme, MODE_BOOT, lbl, prog, fade_alpha);
                present_target(&dt, back);
                if (reduced || since_fade >= 0.35) break;
            } else {
                render_frame(back, dt.w, dt.h, anim_t, &sched, &fonts, &gcache,
                             reduced, theme, MODE_BOOT, lbl, prog, 1.0);
                present_target(&dt, back);
                if (elapsed > 12.0) break;
            }
            sleep_us(16667);
        }
    } else {
        if (stage == 0) stage = read_stage_file();
        double t_val = (stage == 1) ? 1.2 : (stage == 2) ? 2.5 : (stage == 3) ? 3.8 : (stage == 4) ? 5.6 : 7.5;
        double fade = (stage >= 5) ? clamp01((100 - anim_pct) / 100.0) : 1.0;
        render_frame(back, dt.w, dt.h, t_val, &sched, &fonts, &gcache,
                     reduced, theme, MODE_BOOT, NULL, -1.0, fade);
        present_target(&dt, back);
        printf("KAIN_SPLASH stage=%s anim_pct=%d reduced_motion=%d theme=%s drm=%d size=%dx%d\n",
               stage == 5 ? "fade" : (stage == 1 ? "1" : stage == 2 ? "2" : stage == 3 ? "3" : "4"),
               anim_pct, reduced, theme == THEME_SIMPLE ? "simple" : "heartbeat",
               dt.is_drm, dt.w, dt.h);
    }

    free(back);
    free(gcache.alpha);
    close_display_target(&dt);
    return 0;
}
