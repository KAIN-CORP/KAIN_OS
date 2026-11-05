/**
 * @file power.h
 * @brief KAIN_OS Hardware Abstraction Layer — Power & Thermal
 * @license Apache-2.0
 */

#ifndef KAIN_HAL_POWER_H
#define KAIN_HAL_POWER_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_POWER_GOV_POWERSAVE = 0,
    KAIN_POWER_GOV_BALANCED,
    KAIN_POWER_GOV_PERFORMANCE
} kain_power_gov_t;

typedef struct {
    int battery_pct;
    bool is_charging;
    float cpu_temp_c;
    float current_power_draw_w;
    kain_power_gov_t active_governor;
} kain_power_telemetry_t;

typedef struct {
    int (*get_telemetry)(kain_power_telemetry_t *out_data);
    int (*set_governor)(kain_power_gov_t governor);
    int (*request_suspend)(void);
} kain_hal_power_ops_t;

int kain_hal_power_init(const kain_hal_power_ops_t **out_ops);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_POWER_H */
