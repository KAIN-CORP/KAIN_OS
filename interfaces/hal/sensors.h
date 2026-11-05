/**
 * @file sensors.h
 * @brief KAIN_OS Hardware Abstraction Layer — Sensors & Biometrics
 * @license Apache-2.0
 */

#ifndef KAIN_HAL_SENSORS_H
#define KAIN_HAL_SENSORS_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    float accel_x, accel_y, accel_z;
    float gyro_x, gyro_y, gyro_z;
    float ambient_lux;
    int heart_rate_bpm;
    uint32_t step_count;
    bool is_mock;
} kain_sensor_sample_t;

typedef struct {
    int (*read_sample)(kain_sensor_sample_t *out_sample);
    int (*enable_biometric_ppg)(bool enable);
    int (*set_mock_data)(const kain_sensor_sample_t *mock_sample);
} kain_hal_sensor_ops_t;

int kain_hal_sensors_init(const kain_hal_sensor_ops_t **out_ops);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_SENSORS_H */
