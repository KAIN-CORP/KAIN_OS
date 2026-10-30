/*
 * KAIN_OS Hardware Abstraction Layer — Input Interface
 * Unified touch, mouse, keyboard, and gesture events
 * SPDX-License-Identifier: MIT
 */

#ifndef KAIN_HAL_INPUT_H
#define KAIN_HAL_INPUT_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_HAL_INPUT_TOUCH_DOWN,
    KAIN_HAL_INPUT_TOUCH_UP,
    KAIN_HAL_INPUT_TOUCH_MOVE,
    KAIN_HAL_INPUT_KEY_DOWN,
    KAIN_HAL_INPUT_KEY_UP,
    KAIN_HAL_INPUT_POINTER_MOTION,
    KAIN_HAL_INPUT_POINTER_BUTTON,
    KAIN_HAL_INPUT_SCROLL
} kain_hal_input_type_t;

typedef struct {
    kain_hal_input_type_t type;
    uint64_t timestamp_ns;
    union {
        struct {
            int32_t slot;
            float x, y;
            float pressure;
        } touch;
        struct {
            uint32_t keycode;
            uint32_t modifiers;
        } key;
        struct {
            float dx, dy;
            uint32_t button_mask;
        } pointer;
    } data;
} kain_hal_input_event_t;

typedef struct kain_hal_input_device {
    int (*init)(struct kain_hal_input_device *dev);
    int (*poll_event)(struct kain_hal_input_device *dev, kain_hal_input_event_t *event);
    void (*deinit)(struct kain_hal_input_device *dev);
    void *priv;
} kain_hal_input_device_t;

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_INPUT_H */
