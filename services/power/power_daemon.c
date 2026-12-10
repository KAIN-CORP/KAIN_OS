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
#include <dirent.h>

#define KAIN_POWER_VERSION "0.2.0"

typedef enum {
    POWER_PROFILE_POWER_SAVE,
    POWER_PROFILE_BALANCED,
    POWER_PROFILE_PERFORMANCE
} kain_power_profile_t;

typedef struct {
    int battery_percentage;
    bool has_battery;
    bool is_charging;
    int backlight_pct;
    bool has_backlight;
    char backlight_dev[64];
    float cpu_temp_c;
    kain_power_profile_t profile;
} kain_power_state_t;

static kain_power_state_t g_power_state = {
    .battery_percentage = -1,
    .has_battery = false,
    .is_charging = false,
    .backlight_pct = -1,
    .has_backlight = false,
    .backlight_dev = "",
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

static int read_int_file(const char *path, int *out) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    int rc = (fscanf(f, "%d", out) == 1) ? 0 : -1;
    fclose(f);
    return rc;
}

static bool kain_power_set_brightness(int pct) {
    if (pct < 1) pct = 1;
    if (pct > 100) pct = 100;
    DIR *d = opendir("/sys/class/backlight");
    if (!d) return false;
    struct dirent *ent;
    bool ok = false;
    while ((ent = readdir(d)) != NULL) {
        if (ent->d_name[0] == '.') continue;
        char max_p[256], br_p[256];
        snprintf(max_p, sizeof(max_p), "/sys/class/backlight/%s/max_brightness", ent->d_name);
        snprintf(br_p, sizeof(br_p), "/sys/class/backlight/%s/brightness", ent->d_name);
        int max_v = 0;
        if (read_int_file(max_p, &max_v) == 0 && max_v > 0) {
            int target = (max_v * pct) / 100;
            if (target < 1) target = 1;
            FILE *f = fopen(br_p, "w");
            if (f) {
                fprintf(f, "%d\n", target);
                fclose(f);
                g_power_state.backlight_pct = pct;
                g_power_state.has_backlight = true;
                snprintf(g_power_state.backlight_dev, sizeof(g_power_state.backlight_dev), "%s", ent->d_name);
                ok = true;
                break;
            }
        }
    }
    closedir(d);
    return ok;
}

void kain_power_poll(void) {
    DIR *ps = opendir("/sys/class/power_supply");
    if (ps) {
        struct dirent *ent;
        while ((ent = readdir(ps)) != NULL) {
            if (strncmp(ent->d_name, "BAT", 3) != 0) continue;
            char cap_p[256], st_p[256];
            snprintf(cap_p, sizeof(cap_p), "/sys/class/power_supply/%s/capacity", ent->d_name);
            snprintf(st_p, sizeof(st_p), "/sys/class/power_supply/%s/status", ent->d_name);
            int cap = 0;
            if (read_int_file(cap_p, &cap) == 0) {
                g_power_state.battery_percentage = cap;
                g_power_state.has_battery = true;
            }
            FILE *fst = fopen(st_p, "r");
            if (fst) {
                char st[64] = {0};
                if (fscanf(fst, "%63s", st) == 1) {
                    g_power_state.is_charging = (strcmp(st, "Charging") == 0 || strcmp(st, "Full") == 0);
                }
                fclose(fst);
            }
            break;
        }
        closedir(ps);
    }

    DIR *bl = opendir("/sys/class/backlight");
    if (bl) {
        struct dirent *ent;
        while ((ent = readdir(bl)) != NULL) {
            if (ent->d_name[0] == '.') continue;
            char cur_p[256], max_p[256];
            snprintf(cur_p, sizeof(cur_p), "/sys/class/backlight/%s/brightness", ent->d_name);
            snprintf(max_p, sizeof(max_p), "/sys/class/backlight/%s/max_brightness", ent->d_name);
            int cur_v = 0, max_v = 0;
            if (read_int_file(cur_p, &cur_v) == 0 && read_int_file(max_p, &max_v) == 0 && max_v > 0) {
                g_power_state.backlight_pct = (cur_v * 100) / max_v;
                g_power_state.has_backlight = true;
                snprintf(g_power_state.backlight_dev, sizeof(g_power_state.backlight_dev), "%s", ent->d_name);
                break;
            }
        }
        closedir(bl);
    }

    FILE *f_temp = fopen("/sys/class/thermal/thermal_zone0/temp", "r");
    if (f_temp) {
        int m_celsius = 0;
        if (fscanf(f_temp, "%d", &m_celsius) == 1) {
            g_power_state.cpu_temp_c = m_celsius / 1000.0f;
        }
        fclose(f_temp);
    }

    if (g_power_state.cpu_temp_c > 85.0f && g_power_state.profile == POWER_PROFILE_PERFORMANCE) {
        printf("[kain-power] Thermal threshold exceeded (%.1f C) -> Throttling to BALANCED\n", g_power_state.cpu_temp_c);
        kain_power_set_profile(POWER_PROFILE_BALANCED);
    }

    FILE *status = fopen("/run/kain-power.status", "w");
    if (status) {
        fprintf(status, "battery_present=%d\nbattery_pct=%d\ncharging=%d\nbacklight_present=%d\nbacklight_dev=%s\nbacklight_pct=%d\ncpu_temp_c=%.1f\n",
            g_power_state.has_battery ? 1 : 0,
            g_power_state.battery_percentage,
            g_power_state.is_charging ? 1 : 0,
            g_power_state.has_backlight ? 1 : 0,
            g_power_state.backlight_dev,
            g_power_state.backlight_pct,
            g_power_state.cpu_temp_c);
        fclose(status);
    }
}

int main(int argc, char **argv) {
    printf("[kain-power] KAIN_OS Power Daemon v%s starting...\n", KAIN_POWER_VERSION);
    if (argc >= 3 && strcmp(argv[1], "--set-brightness") == 0) {
        int pct = atoi(argv[2]);
        bool ok = kain_power_set_brightness(pct);
        printf("[kain-power] Brightness %d%%: %s\n", pct, ok ? "OK" : "NO_BACKLIGHT");
        return ok ? 0 : 1;
    }

    kain_power_set_profile(POWER_PROFILE_BALANCED);

    bool daemon_mode = (argc > 1 && strcmp(argv[1], "--daemon") == 0);
    if (!daemon_mode) {
        kain_power_poll();
        printf("[kain-power] Battery: %d%% (present=%s) | Charging: %s | Backlight: %d%% (%s) | CPU Temp: %.1f C\n",
            g_power_state.battery_percentage,
            g_power_state.has_battery ? "yes" : "no",
            g_power_state.is_charging ? "yes" : "no",
            g_power_state.backlight_pct,
            g_power_state.has_backlight ? g_power_state.backlight_dev : "none",
            g_power_state.cpu_temp_c);
        return 0;
    }

    while (1) {
        kain_power_poll();
        sleep(5);
    }
    return 0;
}
