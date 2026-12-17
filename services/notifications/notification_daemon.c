/*
 * kain_notifications — KAIN_OS Notification Service Daemon
 * Real AF_UNIX IPC server (/run/kain/notifications.sock) + TSV persistence
 * for Wayland shell notification center, toast banner, and Continuity relay.
 * SPDX-License-Identifier: MIT
 */

#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include "../ipc/kain_unix_ipc.h"

#define KAIN_NOTIFY_VERSION "0.2.0"
#define KAIN_NOTIFY_SOCK "/run/kain/notifications.sock"
#define KAIN_NOTIFY_STORE "/var/lib/kain/notifications.tsv"
#define KAIN_NOTIFY_RUN_STORE "/run/kain/notifications.tsv"
#define MAX_QUEUE 64

typedef struct {
    uint32_t id;
    long timestamp;
    char app_id[64];
    char summary[128];
    char body[256];
    char icon[32];
    int urgency; /* 0=low, 1=normal, 2=critical */
} kain_notification_t;

static kain_notification_t g_queue[MAX_QUEUE];
static int g_count = 0;
static uint32_t g_next_id = 1;
static volatile sig_atomic_t g_running = 1;

static void handle_sig(int sig) {
    (void)sig;
    g_running = 0;
}

static void save_notifications(void) {
    const char *targets[2] = {KAIN_NOTIFY_RUN_STORE, KAIN_NOTIFY_STORE};
    for (int t = 0; t < 2; t++) {
        kain_mkdir_parent(targets[t], 0755);
        FILE *f = fopen(targets[t], "w");
        if (!f) continue;
        for (int i = 0; i < g_count; i++) {
            fprintf(f, "%u\t%ld\t%d\t%s\t%s\t%s\t%s\n",
                g_queue[i].id,
                g_queue[i].timestamp,
                g_queue[i].urgency,
                g_queue[i].app_id,
                g_queue[i].icon,
                g_queue[i].summary,
                g_queue[i].body);
        }
        fclose(f);
        chmod(targets[t], 0644);
    }
}

uint32_t kain_notification_post(const char *app_id, const char *summary, const char *body, const char *icon, int urgency) {
    if (g_count >= MAX_QUEUE) {
        memmove(&g_queue[0], &g_queue[1], sizeof(kain_notification_t) * (MAX_QUEUE - 1));
        g_count = MAX_QUEUE - 1;
    }
    uint32_t id = g_next_id++;
    kain_notification_t *n = &g_queue[g_count++];
    n->id = id;
    n->timestamp = (long)time(NULL);
    n->urgency = urgency < 0 ? 0 : (urgency > 2 ? 2 : urgency);
    kain_sanitize_field(app_id ? app_id : "system", n->app_id, sizeof(n->app_id));
    kain_sanitize_field(summary ? summary : "", n->summary, sizeof(n->summary));
    kain_sanitize_field(body ? body : "", n->body, sizeof(n->body));
    kain_sanitize_field(icon ? icon : "bell", n->icon, sizeof(n->icon));

    save_notifications();
    printf("[kain-notify] [%s] #%u (%d): %s - %s\n", n->app_id, id, n->urgency, n->summary, n->body);
    fflush(stdout);
    return id;
}

static void handle_client(int cfd) {
    char buf[1024];
    ssize_t n = read(cfd, buf, sizeof(buf) - 1);
    if (n <= 0) {
        close(cfd);
        return;
    }
    buf[n] = '\0';
    size_t len = strlen(buf);
    while (len > 0 && (buf[len - 1] == '\n' || buf[len - 1] == '\r')) {
        buf[--len] = '\0';
    }

    if (strncmp(buf, "POST ", 5) == 0) {
        char *p = buf + 5;
        char *app = strsep(&p, "\t|");
        char *urg_s = strsep(&p, "\t|");
        char *summary = strsep(&p, "\t|");
        char *body = strsep(&p, "\t|");
        char *icon = strsep(&p, "\t|");
        int urg = urg_s ? atoi(urg_s) : 1;
        uint32_t id = kain_notification_post(app, summary, body, icon, urg);
        dprintf(cfd, "OK %u\n", id);
    } else if (strcmp(buf, "LIST") == 0) {
        for (int i = 0; i < g_count; i++) {
            dprintf(cfd, "%u\t%ld\t%d\t%s\t%s\t%s\t%s\n",
                g_queue[i].id, g_queue[i].timestamp, g_queue[i].urgency,
                g_queue[i].app_id, g_queue[i].icon, g_queue[i].summary, g_queue[i].body);
        }
    } else if (strcmp(buf, "CLEAR") == 0) {
        g_count = 0;
        save_notifications();
        dprintf(cfd, "OK cleared\n");
    } else if (strcmp(buf, "COUNT") == 0) {
        dprintf(cfd, "%d\n", g_count);
    } else {
        dprintf(cfd, "ERR unknown_command\n");
    }
    close(cfd);
}

int main(int argc, char **argv) {
    const char *sock_path = getenv("KAIN_NOTIFY_SOCK");
    if (!sock_path || !sock_path[0]) sock_path = KAIN_NOTIFY_SOCK;

    if (argc >= 4 && strcmp(argv[1], "--post") == 0) {
        char req[1024], resp[256];
        snprintf(req, sizeof(req), "POST %s\t1\t%s\t%s\tbell",
            argv[2], argv[3], argc >= 5 ? argv[4] : "");
        if (kain_unix_request(sock_path, req, resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }
    if (argc >= 2 && strcmp(argv[1], "--list") == 0) {
        char resp[4096];
        if (kain_unix_request(sock_path, "LIST", resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }
    if (argc >= 2 && strcmp(argv[1], "--clear") == 0) {
        char resp[128];
        if (kain_unix_request(sock_path, "CLEAR", resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }

    printf("[kain-notify] KAIN_OS Notification Daemon v%s starting...\n", KAIN_NOTIFY_VERSION);
    kain_notification_post("system.boot", "KAIN_OS Ready", "Wayland session & IPC notifications active", "shield", 1);
    kain_notification_post("system.security", "Kernel Security Active", "Landlock + Seccomp + nftables enforced", "shield", 0);

    if (argc > 1 && strcmp(argv[1], "--daemon") == 0) {
        signal(SIGTERM, handle_sig);
        signal(SIGINT, handle_sig);
        signal(SIGPIPE, SIG_IGN);

        int sfd = kain_unix_listen(sock_path, 0666);
        if (sfd < 0) {
            fprintf(stderr, "[kain-notify] Failed to listen on %s\n", sock_path);
            return 1;
        }
        printf("[kain-notify] Listening on %s\n", sock_path);
        fflush(stdout);

        while (g_running) {
            struct pollfd pfd = {.fd = sfd, .events = POLLIN};
            int rc = poll(&pfd, 1, 2000);
            if (rc > 0 && (pfd.revents & POLLIN)) {
                int cfd = accept(sfd, NULL, NULL);
                if (cfd >= 0) handle_client(cfd);
            }
        }
        close(sfd);
        unlink(sock_path);
    }
    return 0;
}
