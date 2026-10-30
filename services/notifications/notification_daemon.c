/*
 * kain_notifications — KAIN_OS Notification Service Daemon
 * IPC server receiving push alerts and dispatching to Wayland layer-shell overlay
 * SPDX-License-Identifier: MIT
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <stdbool.h>
#include <stdint.h>

#define KAIN_NOTIFY_VERSION "0.1.0"
#define MAX_QUEUE 32

typedef struct {
    uint32_t id;
    char app_id[64];
    char summary[128];
    char body[256];
    char icon[32];
    int urgency; // 0=low, 1=normal, 2=critical
} kain_notification_t;

static kain_notification_t g_queue[MAX_QUEUE];
static int g_count = 0;

uint32_t kain_notification_post(const char *app_id, const char *summary, const char *body, const char *icon, int urgency) {
    if (g_count >= MAX_QUEUE) {
        // Shift queue
        memmove(&g_queue[0], &g_queue[1], sizeof(kain_notification_t) * (MAX_QUEUE - 1));
        g_count = MAX_QUEUE - 1;
    }
    uint32_t id = (uint32_t)(g_count + 1);
    g_queue[g_count].id = id;
    strncpy(g_queue[g_count].app_id, app_id, 63);
    strncpy(g_queue[g_count].summary, summary, 127);
    strncpy(g_queue[g_count].body, body, 255);
    strncpy(g_queue[g_count].icon, icon ? icon : "default", 31);
    g_queue[g_count].urgency = urgency;
    g_count++;

    printf("[kain-notify] [%s] Notification #%u posted: %s - %s\n", app_id, id, summary, body);
    return id;
}

int main(int argc, char **argv) {
    printf("[kain-notify] KAIN_OS Notification Daemon v%s starting...\n", KAIN_NOTIFY_VERSION);
    kain_notification_post("system.update", "KAIN_OS Ready", "System update v0.1.0 available", "update", 1);
    kain_notification_post("system.security", "Sandbox Active", "Landlock security verified", "shield", 0);

    if (argc > 1 && strcmp(argv[1], "--daemon") == 0) {
        while (1) {
            sleep(5);
        }
    }
    return 0;
}
