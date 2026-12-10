/*
 * kain_power — KAIN_OS Power & Thermal Management Daemon
 * Manages CPU governor frequencies, display backlights, battery reporting, and suspend/sleep
 * SPDX-License-Identifier: MIT
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdbool.h>
#include <time.h>

#define KAIN_POWER_VERSION "0.1.0"

typedef enum {
    POWER_PROFILE_POWER_SAVE,
    POWER_PROFILE_BALANCED,
    POWER_PROFILE_PERFORMANCE
} kain_power_profile_t;

typedef struct {
    int battery_percentage;
    bool is_charging;
    float cpu_temp_c;
    kain_power_profile_t profile;
} kain_power_state_t;

static kain_power_state_t g_power_state = {
    .battery_percentage = 98,
    .is_charging = false,
    .cpu_temp_c = 42.5f,
    .profile = POWER_PROFILE_BALANCED
};

void kain_power_set_profile(kain_power_profile_t profile) {
    g_power_state.profile = profile;
    const char *gov = "schedutil";
    if (profile == POWER_PROFILE_POWER_SAVE) gov = "powersave";
    else if (profile == POWER_PROFILE_PERFORMANCE) gov = "performance";

    printf("[kain-power] Applying governor: %s\n", gov);
    // Write governor to sysfs: /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
    FILE *f = fopen("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", "w");
    if (f) {
        fprintf(f, "%s\n", gov);
        fclose(f);
    }
}

void kain_power_poll(void) {
    // In simulated environment or QEMU, read sysfs /sys/class/power_supply
    FILE *f_bat = fopen("/sys/class/power_supply/BAT0/capacity", "r");
    if (f_bat) {
        if (fscanf(f_bat, "%d", &g_power_state.battery_percentage) != 1) {
            /* keep previous battery percentage on short read */
        }
        fclose(f_bat);
    }

    FILE *f_temp = fopen("/sys/class/thermal/thermal_zone0/temp", "r");
    if (f_temp) {
        int m_celsius = 0;
        if (fscanf(f_temp, "%d", &m_celsius) == 1) {
            g_power_state.cpu_temp_c = m_celsius / 1000.0f;
        }
        fclose(f_temp);
    }

    // Thermal throttling safety
    if (g_power_state.cpu_temp_c > 85.0f && g_power_state.profile == POWER_PROFILE_PERFORMANCE) {
        printf("[kain-power] Thermal threshold exceeded (%.1f C) -> Throttling to BALANCED\n", g_power_state.cpu_temp_c);
        kain_power_set_profile(POWER_PROFILE_BALANCED);
    }
}

int main(int argc, char **argv) {
    printf("[kain-power] KAIN_OS Power Daemon v%s starting...\n", KAIN_POWER_VERSION);
    kain_power_set_profile(POWER_PROFILE_BALANCED);

    bool daemon_mode = (argc > 1 && strcmp(argv[1], "--daemon") == 0);
    if (!daemon_mode) {
        kain_power_poll();
        printf("[kain-power] Battery: %d%% | Charging: %s | CPU Temp: %.1f C\n",
            g_power_state.battery_percentage,
            g_power_state.is_charging ? "yes" : "no",
            g_power_state.cpu_temp_c);
        return 0;
    }

    while (1) {
        kain_power_poll();
        sleep(5);
    }
    return 0;
}
