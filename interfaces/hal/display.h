/**
 * @file display.h
 * @brief KAIN_OS Hardware Abstraction Layer — Display & Frame Pacing Interface
 * @license Apache-2.0
 */

#ifndef KAIN_HAL_DISPLAY_H
#define KAIN_HAL_DISPLAY_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_DISPLAY_FORM_WATCH = 0,
    KAIN_DISPLAY_FORM_PHONE = 1,
    KAIN_DISPLAY_FORM_TABLET = 2,
    KAIN_DISPLAY_FORM_LAPTOP = 3,
    KAIN_DISPLAY_FORM_DESKTOP = 4,
    KAIN_DISPLAY_FORM_TV = 5
} kain_form_factor_t;

typedef struct {
    uint32_t width;
    uint32_t height;
    uint32_t refresh_rate_hz;
    uint32_t dpi;
    kain_form_factor_t form_factor;
    bool hdr_supported;
    bool vrr_supported;
} kain_display_mode_t;

typedef struct {
    int (*get_primary_mode)(kain_display_mode_t *out_mode);
    int (*set_refresh_rate)(uint32_t target_hz);
    int (*queue_buffer_flip)(uint32_t buffer_id, uint64_t target_vblank_ns);
    int (*wait_vsync)(uint64_t *out_timestamp_ns);
    int (*set_backlight_nits)(float nits);
} kain_hal_display_ops_t;

int kain_hal_display_init(const kain_hal_display_ops_t **out_ops);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_DISPLAY_H */
