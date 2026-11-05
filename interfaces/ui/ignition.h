/**
 * @file ignition.h
 * @brief KAIN_OS Ignition Boot Splash & Handoff Daemon Interface
 * @license Apache-2.0
 */

#ifndef KAIN_UI_IGNITION_H
#define KAIN_UI_IGNITION_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    IGNITION_STAGE_PURE_BLACK = 0,   /**< 0.0s: Pure black screen */
    IGNITION_STAGE_SPARK_FADE_IN,    /**< 0.0-0.4s: Single white point of light at center */
    IGNITION_STAGE_RING_DRAW_K,      /**< 0.4-1.6s: Stretches into thin ring, draws glowing 'K' in Nova */
    IGNITION_STAGE_BREATHING_K,      /**< 1.6s+: Breathing K (70-100% opacity, 1.4s cycle) if boot continues */
    IGNITION_STAGE_HANDOFF,          /**< Under 400ms: K dissolves into light, lockscreen fades in */
    IGNITION_STAGE_SHUTDOWN,         /**< Reverse collapse to point of light */
    IGNITION_STAGE_UPDATE,           /**< K with accent progress arc ("Updating, do not power off") */
    IGNITION_STAGE_ROLLBACK          /**< Amber K ("Restoring previous version") */
} ignition_stage_t;

typedef struct {
    ignition_stage_t stage;
    uint32_t progress_pct;
    uint32_t added_boot_time_ms;     /**< Hard budget: under 50ms added boot time */
    bool reduced_motion;
    bool animation_enabled;
} ignition_status_t;

int kain_ignition_start(void);
int kain_ignition_advance_stage(ignition_stage_t stage, uint32_t progress_pct);
int kain_ignition_handoff_to_compositor(void);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_UI_IGNITION_H */
