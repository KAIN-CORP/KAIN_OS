/*
 * kain_splash.c — KAIN_OS Native 4-Stage Obsidian Neon Framebuffer Splash Daemon
 * Renders straight to /dev/fb0 (simpledrm / efifb / virtiofb) tied to real boot progress
 * via /run/kain-boot-stage (stages 1..4) or --stage=<1..4> for deterministic inspection.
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

/* Minimal 5x7 uppercase + digit + punctuation bitmap font (scaled crisp 2x/3x) */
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

static void fill_rect(uint32_t *fb, int stride_px, int w, int h, int x, int y, int rw, int rh, uint32_t col) {
    int x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y;
    int x1 = (x + rw > w) ? w : x + rw, y1 = (y + rh > h) ? h : y + rh;
    for (int py = y0; py < y1; py++) {
        uint32_t *row = fb + py * stride_px;
        for (int px = x0; px < x1; px++) row[px] = col;
    }
}

static void draw_str(uint32_t *fb, int stride_px, int w, int h, int x, int y, int scale, uint32_t col, const char *s) {
    int cx = x;
    while (*s) {
        const uint8_t *g = FONT5X7[glyph_idx(*s++)];
        for (int c = 0; c < 5; c++) {
            for (int r = 0; r < 7; r++) {
                if (g[c] & (1 << r)) fill_rect(fb, stride_px, w, h, cx + c * scale, y + r * scale, scale, scale, col);
            }
        }
        cx += 6 * scale;
    }
}

static void render_stage(uint32_t *fb, int stride_px, int w, int h, int stage) {
    if (stage < 1) stage = 1;
    if (stage > 4) stage = 4;
    const uint32_t bg = 0xFF070A12, panel = 0xFF0E1424, track = 0xFF1A243D;
    const uint32_t cyan = 0xFF00F0FF, green = 0xFF2DFF9E, violet = 0xFFA855F7, amber = 0xFFF59E0B;
    const uint32_t txt = 0xFFF1F5FF, muted = 0xFF94A3B8;

    uint32_t accent = (stage == 1) ? cyan : (stage == 2) ? violet : (stage == 3) ? amber : green;
    const char *titles[4] = {
        "STAGE 1/4: KERNEL & LIVE OVERLAYFS ROOT",
        "STAGE 2/4: KERNEL SECURITY (LANDLOCK & NFTABLES)",
        "STAGE 3/4: HARDWARE DAEMONS (DBUS / IWD / PIPEWIRE)",
        "STAGE 4/4: WAYLAND COMPOSITOR & KAIN SHELL READY"
    };
    const char *subs[4] = {
        "INITRAMFS MOUNTING READ-ONLY MEDIA + RAM OVERLAY",
        "ENFORCING MANDATORY SANDBOXING AND ZERO TELEMETRY",
        "STARTING WI-FI 7 / BLUETOOTH / AUDIO / POWER HAL",
        "HANDING OFF DISPLAY TO WLROOTS DRM/KMS + SLINT"
    };

    fill_rect(fb, stride_px, w, h, 0, 0, w, h, bg);

    int cw = w > 760 ? 680 : w - 40;
    int ch = 260;
    int cx = (w - cw) / 2, cy = (h - ch) / 2;

    fill_rect(fb, stride_px, w, h, cx - 2, cy - 2, cw + 4, ch + 4, accent);
    fill_rect(fb, stride_px, w, h, cx, cy, cw, ch, panel);
    fill_rect(fb, stride_px, w, h, cx, cy, cw, 4, accent);

    draw_str(fb, stride_px, w, h, cx + 28, cy + 28, 4, cyan, "KAIN_OS");
    draw_str(fb, stride_px, w, h, cx + 28, cy + 78, 2, txt, titles[stage - 1]);
    draw_str(fb, stride_px, w, h, cx + 28, cy + 108, 1, muted, subs[stage - 1]);

    /* 4 segmented stage pills */
    int pill_w = (cw - 56 - 24) / 4;
    for (int i = 0; i < 4; i++) {
        uint32_t pc = (i < stage) ? ((i == 0) ? cyan : (i == 1) ? violet : (i == 2) ? amber : green) : track;
        fill_rect(fb, stride_px, w, h, cx + 28 + i * (pill_w + 8), cy + 148, pill_w, 16, pc);
    }

    char pct_msg[64];
    snprintf(pct_msg, sizeof(pct_msg), "BOOT PROGRESS: %d PERCENT", stage * 25);
    draw_str(fb, stride_px, w, h, cx + 28, cy + 188, 2, green, pct_msg);
    draw_str(fb, stride_px, w, h, cx + 28, cy + 222, 1, muted, "OBSIDIAN NEON 4-STAGE BOOT SEQUENCE");
}

static int read_stage_file(void) {
    FILE *f = fopen("/run/kain-boot-stage", "r");
    if (!f) return 1;
    int s = 1;
    if (fscanf(f, "%d", &s) != 1) s = 1;
    fclose(f);
    return s;
}

int main(int argc, char **argv) {
    int stage = 0;
    int watch = 0;
    for (int i = 1; i < argc; i++) {
        if (strncmp(argv[i], "--stage=", 8) == 0) stage = atoi(argv[i] + 8);
        else if (strcmp(argv[i], "--watch") == 0) watch = 1;
    }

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

    if (watch) {
        int last = -1;
        for (int i = 0; i < 200; i++) {
            int cur = read_stage_file();
            if (cur != last) {
                render_stage(fb, stride_px, w, h, cur);
                last = cur;
            }
            if (cur >= 4) break;
            usleep(100000);
        }
    } else {
        if (stage == 0) stage = read_stage_file();
        render_stage(fb, stride_px, w, h, stage);
        printf("KAIN_SPLASH stage=%d size=%dx%d\n", stage, w, h);
    }

    munmap(fb, sz);
    close(fd);
    return 0;
}
