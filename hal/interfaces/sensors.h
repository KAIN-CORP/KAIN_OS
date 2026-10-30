/*
 * KAIN_OS Hardware Abstraction Layer — Sensors Interface
 * Accelerometer, Gyroscope, Heart Rate (smartwatch), Ambient Light
 * SPDX-License-Identifier: MIT
 */

#ifndef KAIN_HAL_SENSORS_H
#define KAIN_HAL_SENSORS_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_HAL_SENSOR_ACCELEROMETER,
    KAIN_HAL_SENSOR_GYROSCOPE,
    KAIN_HAL_SENSOR_HEART_RATE,
    KAIN_HAL_SENSOR_LIGHT
} kain_hal_sensor_type_t;

typedef struct {
    kain_hal_sensor_type_t type;
    uint64_t timestamp_ns;
    union {
        struct { float x, y, z; } accel; // m/s^2
        struct { float x, y, z; } gyro;  // rad/s
        struct { float bpm; float confidence; } heart_rate;
        struct { float lux; } light;
    } values;
} kain_hal_sensor_data_t;

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_SENSORS_H */
