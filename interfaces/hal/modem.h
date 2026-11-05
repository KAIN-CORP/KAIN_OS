/**
 * @file modem.h
 * @brief KAIN_OS Hardware Abstraction Layer — Telephony & Cellular Modem
 * @license Apache-2.0
 */

#ifndef KAIN_HAL_MODEM_H
#define KAIN_HAL_MODEM_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    KAIN_MODEM_DISCONNECTED = 0,
    KAIN_MODEM_REGISTERING,
    KAIN_MODEM_CONNECTED_4G_LTE,
    KAIN_MODEM_CONNECTED_5G
} kain_modem_state_t;

typedef struct {
    kain_modem_state_t state;
    int signal_dbm;
    char carrier_name[32];
    bool data_roaming_enabled;
    bool is_mock;
} kain_modem_status_t;

typedef struct {
    int (*get_status)(kain_modem_status_t *out_status);
    int (*dial_voice_call)(const char *phone_number);
    int (*send_sms)(const char *recipient, const char *utf8_body);
    int (*hangup_call)(void);
} kain_hal_modem_ops_t;

int kain_hal_modem_init(const kain_hal_modem_ops_t **out_ops);

#ifdef __cplusplus
}
#endif

#endif /* KAIN_HAL_MODEM_H */
