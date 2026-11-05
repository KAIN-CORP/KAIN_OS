/**
 * @file lockdown.h
 * @brief KAIN_OS Security Interface — One-Gesture Lockdown & Panic Mode
 * @license Apache-2.0
 */

#ifndef KAIN_SECURITY_LOCKDOWN_H
#define KAIN_SECURITY_LOCKDOWN_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_LOCKDOWN_INACTIVE = 0,
    KAIN_LOCKDOWN_ACTIVE_DISARMED = 1,
    KAIN_LOCKDOWN_EMERGENCY_WIPED = 2
} kain_lockdown_state_t;

typedef struct {
    kain_lockdown_state_t state;
    bool biometrics_disabled;
    bool usb_data_disabled;
    bool network_killed;
    bool volatile_keys_erased;
    uint64_t triggered_at_timestamp;
} kain_lockdown_status_t;

/**
 * @brief Trigger immediate emergency lockdown.
 * Disables fingerprint/face auth, severs background socket connections,
 * places USB ports into charge-only mode, and clears master encryption keys from kernel RAM.
 */
int kain_security_trigger_lockdown(void);

/**
 * @brief Query current lockdown status.
 */
int kain_security_get_lockdown_status(kain_lockdown_status_t *out_status);

/**
 * @brief Disarm lockdown with primary user passphrase.
 */
int kain_security_disarm_lockdown(const char *passphrase);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_SECURITY_LOCKDOWN_H */
