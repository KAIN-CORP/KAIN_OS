/*
 * kain_power — KAIN_OS Power, WakeLock & Cgroup Energy Accounting Daemon
 * Manages CPU governors, display backlights, battery/lid reporting,
 * wake-lock inhibitors (/run/kain/power.sock), and cgroup v2 CPU/IO energy stats.
 * SPDX-License-Identifier: MIT
 */

#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include "../ipc/kain_unix_ipc.h"

#define KAIN_POWER_VERSION "0.3.0"
#define KAIN_POWER_SOCK "/run/kain/power.sock"
#define MAX_WAKELOCKS 32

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
    char backlight_dev[256];
    char lid_state[32];
    char suspend_modes[64];
    float cpu_temp_c;
    bool cgroup2_active;
    unsigned long long cgroup_usage_usec;
    kain_power_profile_t profile;
} kain_power_state_t;

static kain_power_state_t g_power_state = {
    .battery_percentage = -1,
    .has_battery = false,
    .is_charging = false,
    .backlight_pct = -1,
    .has_backlight = false,
    .backlight_dev = "",
    .lid_state = "none",
    .suspend_modes = "none",
    .cpu_temp_c = 42.5f,
    .cgroup2_active = false,
    .cgroup_usage_usec = 0,
    .profile = POWER_PROFILE_BALANCED
};

static char g_wakelocks[MAX_WAKELOCKS][64];
static int g_wakelock_count = 0;
static volatile sig_atomic_t g_running = 1;

static void handle_sig(int sig) {
    (void)sig;
    g_running = 0;
}

static const char *profile_name(kain_power_profile_t p) {
    switch (p) {
    case POWER_PROFILE_POWER_SAVE: return "powersave";
    case POWER_PROFILE_PERFORMANCE: return "performance";
    default: return "balanced";
    }
}

void kain_power_set_profile(kain_power_profile_t profile) {
    g_power_state.profile = profile;
    const char *gov = "schedutil";
    if (profile == POWER_PROFILE_POWER_SAVE) gov = "powersave";
    else if (profile == POWER_PROFILE_PERFORMANCE) gov = "performance";

    printf("[kain-power] Applying governor: %s\n", gov);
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
        char max_p[512], br_p[512];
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

static void poll_cgroup_and_acpi(void) {
    FILE *fcg = fopen("/sys/fs/cgroup/cpu.stat", "r");
    if (fcg) {
        g_power_state.cgroup2_active = true;
        char line[128];
        while (fgets(line, sizeof(line), fcg)) {
            unsigned long long v = 0;
            if (sscanf(line, "usage_usec %llu", &v) == 1) {
                g_power_state.cgroup_usage_usec = v;
                break;
            }
        }
        fclose(fcg);
    }
    FILE *fps = fopen("/sys/power/state", "r");
    if (fps) {
        char buf[64] = {0};
        if (fgets(buf, sizeof(buf), fps)) {
            kain_sanitize_field(buf, g_power_state.suspend_modes, sizeof(g_power_state.suspend_modes));
        }
        fclose(fps);
    }
    FILE *flid = fopen("/proc/acpi/button/lid/LID0/state", "r");
    if (!flid) flid = fopen("/proc/acpi/button/lid/LID/state", "r");
    if (flid) {
        char buf[64] = {0};
        if (fgets(buf, sizeof(buf), flid)) {
            if (strstr(buf, "closed")) snprintf(g_power_state.lid_state, sizeof(g_power_state.lid_state), "closed");
            else if (strstr(buf, "open")) snprintf(g_power_state.lid_state, sizeof(g_power_state.lid_state), "open");
        }
        fclose(flid);
    }
}

void kain_power_poll(void) {
    DIR *ps = opendir("/sys/class/power_supply");
    if (ps) {
        struct dirent *ent;
        while ((ent = readdir(ps)) != NULL) {
            if (strncmp(ent->d_name, "BAT", 3) != 0) continue;
            char cap_p[512], st_p[512];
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
            char cur_p[512], max_p[512];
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

    poll_cgroup_and_acpi();

    if (g_power_state.cpu_temp_c > 85.0f && g_power_state.profile == POWER_PROFILE_PERFORMANCE) {
        printf("[kain-power] Thermal threshold exceeded (%.1f C) -> Throttling to BALANCED\n", g_power_state.cpu_temp_c);
        kain_power_set_profile(POWER_PROFILE_BALANCED);
    }

    FILE *status = fopen("/run/kain-power.status", "w");
    if (status) {
        char bat_pct_str[16], bl_pct_str[16];
        if (g_power_state.has_battery && g_power_state.battery_percentage >= 0) {
            snprintf(bat_pct_str, sizeof(bat_pct_str), "%d", g_power_state.battery_percentage);
        } else {
            snprintf(bat_pct_str, sizeof(bat_pct_str), "not_present");
        }
        if (g_power_state.has_backlight && g_power_state.backlight_pct >= 0) {
            snprintf(bl_pct_str, sizeof(bl_pct_str), "%d", g_power_state.backlight_pct);
        } else {
            snprintf(bl_pct_str, sizeof(bl_pct_str), "not_present");
        }
        const char *bat_status = !g_power_state.has_battery ? "not_present"
            : (g_power_state.is_charging ? "charging" : "discharging");
        const char *bl_status = g_power_state.has_backlight ? "available" : "not_present";
        const char *bl_dev = (g_power_state.has_backlight && g_power_state.backlight_dev[0])
            ? g_power_state.backlight_dev : "none";

        fprintf(status,
            "battery_present=%d\nbattery_pct=%s\nbattery_status=%s\ncharging=%d\n"
            "backlight_present=%d\nbacklight_dev=%s\nbacklight_pct=%s\nbacklight_status=%s\n"
            "cpu_temp_c=%.1f\nlid_state=%s\nsuspend_modes=%s\n"
            "wakelocks=%d\ncgroup2_active=%d\ncgroup_usage_usec=%llu\nprofile=%s\n",
            g_power_state.has_battery ? 1 : 0,
            bat_pct_str,
            bat_status,
            g_power_state.is_charging ? 1 : 0,
            g_power_state.has_backlight ? 1 : 0,
            bl_dev,
            bl_pct_str,
            bl_status,
            g_power_state.cpu_temp_c,
            g_power_state.lid_state,
            g_power_state.suspend_modes,
            g_wakelock_count,
            g_power_state.cgroup2_active ? 1 : 0,
            g_power_state.cgroup_usage_usec,
            profile_name(g_power_state.profile));
        fclose(status);
    }
}

static int find_wakelock(const char *name) {
    for (int i = 0; i < g_wakelock_count; i++) {
        if (strcmp(g_wakelocks[i], name) == 0) return i;
    }
    return -1;
}

static void handle_client(int cfd) {
    char buf[256];
    ssize_t n = read(cfd, buf, sizeof(buf) - 1);
    if (n <= 0) {
        close(cfd);
        return;
    }
    buf[n] = '\0';
    size_t len = strlen(buf);
    while (len > 0 && (buf[len - 1] == '\n' || buf[len - 1] == '\r')) buf[--len] = '\0';

    if (strcmp(buf, "STATUS") == 0) {
        kain_power_poll();
        dprintf(cfd, "profile=%s wakelocks=%d cgroup2=%d temp=%.1f suspend=%s\n",
            profile_name(g_power_state.profile), g_wakelock_count,
            g_power_state.cgroup2_active ? 1 : 0, g_power_state.cpu_temp_c, g_power_state.suspend_modes);
    } else if (strncmp(buf, "WAKELOCK_ACQUIRE ", 17) == 0) {
        char safe[64];
        kain_sanitize_field(buf + 17, safe, sizeof(safe));
        if (find_wakelock(safe) < 0 && g_wakelock_count < MAX_WAKELOCKS) {
            snprintf(g_wakelocks[g_wakelock_count++], 64, "%s", safe);
        }
        kain_power_poll();
        dprintf(cfd, "OK wakelocks=%d\n", g_wakelock_count);
    } else if (strncmp(buf, "WAKELOCK_RELEASE ", 17) == 0) {
        int idx = find_wakelock(buf + 17);
        if (idx >= 0) {
            for (int i = idx; i + 1 < g_wakelock_count; i++) {
                memcpy(g_wakelocks[i], g_wakelocks[i + 1], 64);
            }
            g_wakelock_count--;
        }
        kain_power_poll();
        dprintf(cfd, "OK wakelocks=%d\n", g_wakelock_count);
    } else if (strncmp(buf, "SET_PROFILE ", 12) == 0) {
        const char *p = buf + 12;
        if (strcmp(p, "powersave") == 0) kain_power_set_profile(POWER_PROFILE_POWER_SAVE);
        else if (strcmp(p, "performance") == 0) kain_power_set_profile(POWER_PROFILE_PERFORMANCE);
        else kain_power_set_profile(POWER_PROFILE_BALANCED);
        kain_power_poll();
        dprintf(cfd, "OK profile=%s\n", profile_name(g_power_state.profile));
    } else if (strcmp(buf, "SUSPEND_PROBE") == 0) {
        if (g_wakelock_count > 0) {
            dprintf(cfd, "INHIBITED wakelocks=%d\n", g_wakelock_count);
        } else if (strstr(g_power_state.suspend_modes, "mem") || strstr(g_power_state.suspend_modes, "freeze")) {
            dprintf(cfd, "READY modes=%s\n", g_power_state.suspend_modes);
        } else {
            dprintf(cfd, "UNSUPPORTED modes=%s\n", g_power_state.suspend_modes);
        }
    } else {
        dprintf(cfd, "ERR unknown_command\n");
    }
    close(cfd);
}

int main(int argc, char **argv) {
    const char *sock_path = getenv("KAIN_POWER_SOCK");
    if (!sock_path || !sock_path[0]) sock_path = KAIN_POWER_SOCK;

    if (argc >= 3 && strcmp(argv[1], "--set-brightness") == 0) {
        int pct = atoi(argv[2]);
        bool ok = kain_power_set_brightness(pct);
        printf("[kain-power] Brightness %d%%: %s\n", pct, ok ? "OK" : "NO_BACKLIGHT");
        return ok ? 0 : 1;
    }
    if (argc >= 2 && strcmp(argv[1], "--status") == 0) {
        char resp[512];
        if (kain_unix_request(sock_path, "STATUS", resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
    }
    if (argc >= 4 && strcmp(argv[1], "--wakelock") == 0) {
        char req[128], resp[128];
        const char *cmd = strcmp(argv[2], "release") == 0 ? "WAKELOCK_RELEASE" : "WAKELOCK_ACQUIRE";
        snprintf(req, sizeof(req), "%s %s", cmd, argv[3]);
        if (kain_unix_request(sock_path, req, resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }

    printf("[kain-power] KAIN_OS Power Daemon v%s starting...\n", KAIN_POWER_VERSION);
    kain_power_set_profile(POWER_PROFILE_BALANCED);

    bool daemon_mode = (argc > 1 && strcmp(argv[1], "--daemon") == 0);
    if (!daemon_mode) {
        kain_power_poll();
        char bat_disp[24], bl_disp[24];
        if (g_power_state.has_battery && g_power_state.battery_percentage >= 0) {
            snprintf(bat_disp, sizeof(bat_disp), "%d%%", g_power_state.battery_percentage);
        } else {
            snprintf(bat_disp, sizeof(bat_disp), "Not present");
        }
        if (g_power_state.has_backlight && g_power_state.backlight_pct >= 0) {
            snprintf(bl_disp, sizeof(bl_disp), "%d%%", g_power_state.backlight_pct);
        } else {
            snprintf(bl_disp, sizeof(bl_disp), "Not available");
        }
        printf("[kain-power] Battery: %s (present=%s) | Backlight: %s (%s) | CPU Temp: %.1f C | cgroup2=%s\n",
            bat_disp,
            g_power_state.has_battery ? "yes" : "no",
            bl_disp,
            g_power_state.has_backlight ? g_power_state.backlight_dev : "none",
            g_power_state.cpu_temp_c,
            g_power_state.cgroup2_active ? "yes" : "no");
        return 0;
    }

    signal(SIGTERM, handle_sig);
    signal(SIGINT, handle_sig);
    signal(SIGPIPE, SIG_IGN);

    int sfd = kain_unix_listen(sock_path, 0666);
    if (sfd >= 0) {
        printf("[kain-power] Control IPC listening on %s\n", sock_path);
        fflush(stdout);
    }

    kain_power_poll();
    while (g_running) {
        if (sfd >= 0) {
            struct pollfd pfd = {.fd = sfd, .events = POLLIN};
            int rc = poll(&pfd, 1, 5000);
            if (rc > 0 && (pfd.revents & POLLIN)) {
                int cfd = accept(sfd, NULL, NULL);
                if (cfd >= 0) handle_client(cfd);
            }
        } else {
            sleep(5);
        }
        kain_power_poll();
    }
    if (sfd >= 0) {
        close(sfd);
        unlink(sock_path);
    }
    return 0;
}
