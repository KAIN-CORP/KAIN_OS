/**
 * @file input.h
 * @brief KAIN_OS Hardware Abstraction Layer — Multi-Touch, Gestures & Keyboard
 * @license Apache-2.0
 */

#ifndef KAIN_HAL_INPUT_H
#define KAIN_HAL_INPUT_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_GESTURE_NONE = 0,
    KAIN_GESTURE_TAP,
    KAIN_GESTURE_DOUBLE_TAP,
    KAIN_GESTURE_LONG_PRESS,
    KAIN_GESTURE_SWIPE_UP,
    KAIN_GESTURE_SWIPE_DOWN,
    KAIN_GESTURE_SWIPE_LEFT,
    KAIN_GESTURE_SWIPE_RIGHT,
    KAIN_GESTURE_PINCH,
    KAIN_GESTURE_EDGE_PULL_LEFT,
    KAIN_GESTURE_EDGE_PULL_RIGHT
} kain_gesture_type_t;

typedef struct {
    kain_gesture_type_t type;
    float start_x;
    float start_y;
    float current_x;
    float current_y;
    float velocity_px_ms;
    float scale;
    uint32_t duration_ms;
} kain_gesture_event_t;

typedef void (*kain_gesture_callback_t)(const kain_gesture_event_t *event, void *user_data);

typedef struct {
    int (*register_gesture_handler)(kain_gesture_callback_t cb, void *user_data);
    int (*inject_synthetic_input)(int device_type, int code, int value);
    int (*set_haptic_feedback)(uint32_t effect_id, uint32_t intensity_pct);
} kain_hal_input_ops_t;

int kain_hal_input_init(const kain_hal_input_ops_t **out_ops);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_INPUT_H */
