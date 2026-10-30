/*
 * KAIN_OS Hardware Abstraction Layer — Display Interface
 * Common API across x86_64, ARM64 (virt, rpi4, rpi5), and Zephyr
 * SPDX-License-Identifier: MIT
 */

#ifndef KAIN_HAL_DISPLAY_H
#define KAIN_HAL_DISPLAY_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_HAL_PIXEL_FORMAT_ARGB8888,
    KAIN_HAL_PIXEL_FORMAT_XRGB8888,
    KAIN_HAL_PIXEL_FORMAT_RGB565,
} kain_hal_pixel_format_t;

typedef struct {
    uint32_t width;
    uint32_t height;
    uint32_t refresh_rate_mhz; // e.g. 60000 or 120000
    kain_hal_pixel_format_t format;
    bool is_connected;
    char name[32];
} kain_hal_display_info_t;

typedef struct kain_hal_display_device {
    int (*init)(struct kain_hal_display_device *dev);
    int (*get_info)(struct kain_hal_display_device *dev, kain_hal_display_info_t *info);
    int (*set_mode)(struct kain_hal_display_device *dev, uint32_t width, uint32_t height, uint32_t refresh_rate_mhz);
    int (*swap_buffers)(struct kain_hal_display_device *dev, void *framebuffer);
    int (*set_backlight)(struct kain_hal_display_device *dev, float level); // 0.0 - 1.0
    void (*deinit)(struct kain_hal_display_device *dev);
    void *priv;
} kain_hal_display_device_t;

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_DISPLAY_H */
