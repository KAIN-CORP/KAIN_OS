/**
 * @file pulse_pill.h
 * @brief KAIN_OS UI Interface — Dynamic Status Area ("Pulse Pill")
 * @license Apache-2.0
 */

#ifndef KAIN_UI_PULSE_PILL_H
#define KAIN_UI_PULSE_PILL_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_PILL_STATE_HAIRLINE = 0,    /**< Idle 2px glowing hairline */
    KAIN_PILL_STATE_COMPACT = 1,     /**< Standard status bar pill (clock, battery) */
    KAIN_PILL_STATE_EXPANDED_MEDIA,  /**< Music playing with album art & progress */
    KAIN_PILL_STATE_EXPANDED_CALL,   /**< Active VoIP / cellular call */
    KAIN_PILL_STATE_EXPANDED_TIMER,  /**< Running stopwatch or timer */
    KAIN_PILL_STATE_EXPANDED_FORGE   /**< KAIN Forge live preview prompt */
} kain_pill_state_t;

typedef struct {
    kain_pill_state_t state;
    char title[64];
    char subtitle[128];
    char icon_name[32];
    float progress_pct;
    uint32_t accent_color_rgb;
    bool interactive;
} kain_pill_activity_t;

/**
 * @brief Register or update an activity inside the Pulse Pill.
 */
int kain_pill_post_activity(uint32_t activity_id, const kain_pill_activity_t *activity);

/**
 * @brief Dismiss or collapse an activity from the Pulse Pill.
 */
int kain_pill_dismiss_activity(uint32_t activity_id);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_UI_PULSE_PILL_H */
