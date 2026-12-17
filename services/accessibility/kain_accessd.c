/*
 * kain_accessd — KAIN_OS Accessibility, Screen-Reader & Live Captions Daemon
 * Manages system-wide high-contrast, UI scale (100-300%), reduced-motion,
 * color filters, TTS utterance dispatch, and live caption overlay feed.
 * SPDX-License-Identifier: MIT
 */

#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "../ipc/kain_unix_ipc.h"

#define KAIN_ACCESS_VERSION "0.1.0"
#define KAIN_ACCESS_SOCK "/run/kain/accessibility.sock"
#define KAIN_ACCESS_CONF "/var/lib/kain/accessibility.conf"
#define KAIN_ACCESS_RUN "/run/kain/accessibility.conf"
#define KAIN_TTS_LOG "/run/kain/tts_utterances.log"
#define KAIN_CAPTIONS_FILE "/run/kain/captions.txt"

typedef struct {
    int screen_reader;
    int high_contrast;
    int reduced_motion;
    int live_captions;
    int ui_scale_pct;
    char color_filter[32];
} access_cfg_t;

static access_cfg_t g_cfg = {0, 0, 0, 0, 100, "none"};
static volatile sig_atomic_t g_running = 1;

static void handle_sig(int sig) {
    (void)sig;
    g_running = 0;
}

static void save_cfg(void) {
    const char *targets[2] = {KAIN_ACCESS_RUN, KAIN_ACCESS_CONF};
    for (int i = 0; i < 2; i++) {
        kain_mkdir_parent(targets[i], 0755);
        FILE *f = fopen(targets[i], "w");
        if (!f) continue;
        fprintf(f,
            "screen_reader=%d\nhigh_contrast=%d\nreduced_motion=%d\n"
            "live_captions=%d\nui_scale_pct=%d\ncolor_filter=%s\n",
            g_cfg.screen_reader, g_cfg.high_contrast, g_cfg.reduced_motion,
            g_cfg.live_captions, g_cfg.ui_scale_pct, g_cfg.color_filter);
        fclose(f);
        chmod(targets[i], 0644);
    }
}

static void load_cfg(void) {
    FILE *f = fopen(KAIN_ACCESS_CONF, "r");
    if (!f) {
        save_cfg();
        return;
    }
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        char *eq = strchr(line, '=');
        if (!eq) continue;
        *eq = '\0';
        char *val = eq + 1;
        size_t l = strlen(val);
        while (l > 0 && (val[l - 1] == '\n' || val[l - 1] == '\r')) val[--l] = '\0';
        if (strcmp(line, "screen_reader") == 0) g_cfg.screen_reader = atoi(val) != 0;
        else if (strcmp(line, "high_contrast") == 0) g_cfg.high_contrast = atoi(val) != 0;
        else if (strcmp(line, "reduced_motion") == 0) g_cfg.reduced_motion = atoi(val) != 0;
        else if (strcmp(line, "live_captions") == 0) g_cfg.live_captions = atoi(val) != 0;
        else if (strcmp(line, "ui_scale_pct") == 0) {
            int s = atoi(val);
            if (s >= 100 && s <= 300) g_cfg.ui_scale_pct = s;
        } else if (strcmp(line, "color_filter") == 0) {
            kain_sanitize_field(val, g_cfg.color_filter, sizeof(g_cfg.color_filter));
        }
    }
    fclose(f);
    save_cfg();
}

static void dispatch_speak(const char *text) {
    char safe[256];
    kain_sanitize_field(text, safe, sizeof(safe));
    kain_mkdir_parent(KAIN_TTS_LOG, 0755);
    FILE *f = fopen(KAIN_TTS_LOG, "a");
    if (f) {
        fprintf(f, "[%ld] %s\n", (long)time(NULL), safe);
        fclose(f);
    }
    if (access("/usr/bin/espeak-ng", X_OK) == 0 && fork() == 0) {
        execl("/usr/bin/espeak-ng", "espeak-ng", safe, (char *)NULL);
        _exit(127);
    }
}

static void handle_client(int cfd) {
    char buf[512];
    ssize_t n = read(cfd, buf, sizeof(buf) - 1);
    if (n <= 0) {
        close(cfd);
        return;
    }
    buf[n] = '\0';
    size_t len = strlen(buf);
    while (len > 0 && (buf[len - 1] == '\n' || buf[len - 1] == '\r')) buf[--len] = '\0';

    if (strcmp(buf, "GET") == 0) {
        dprintf(cfd, "screen_reader=%d high_contrast=%d reduced_motion=%d live_captions=%d ui_scale_pct=%d color_filter=%s\n",
            g_cfg.screen_reader, g_cfg.high_contrast, g_cfg.reduced_motion,
            g_cfg.live_captions, g_cfg.ui_scale_pct, g_cfg.color_filter);
    } else if (strncmp(buf, "SET ", 4) == 0) {
        char *p = buf + 4;
        char *k = strsep(&p, "= \t");
        char *v = strsep(&p, " \t");
        if (!k || !v) {
            dprintf(cfd, "ERR usage: SET <key> <val>\n");
        } else {
            if (strcmp(k, "screen_reader") == 0) g_cfg.screen_reader = atoi(v) != 0;
            else if (strcmp(k, "high_contrast") == 0) g_cfg.high_contrast = atoi(v) != 0;
            else if (strcmp(k, "reduced_motion") == 0) g_cfg.reduced_motion = atoi(v) != 0;
            else if (strcmp(k, "live_captions") == 0) g_cfg.live_captions = atoi(v) != 0;
            else if (strcmp(k, "ui_scale_pct") == 0) {
                int s = atoi(v);
                if (s < 100) s = 100;
                if (s > 300) s = 300;
                g_cfg.ui_scale_pct = s;
            } else if (strcmp(k, "color_filter") == 0) {
                kain_sanitize_field(v, g_cfg.color_filter, sizeof(g_cfg.color_filter));
            }
            save_cfg();
            dprintf(cfd, "OK %s=%s\n", k, v);
        }
    } else if (strncmp(buf, "SPEAK ", 6) == 0) {
        dispatch_speak(buf + 6);
        dprintf(cfd, "OK spoken\n");
    } else if (strncmp(buf, "CAPTION ", 8) == 0) {
        char safe[256];
        kain_sanitize_field(buf + 8, safe, sizeof(safe));
        kain_mkdir_parent(KAIN_CAPTIONS_FILE, 0755);
        FILE *f = fopen(KAIN_CAPTIONS_FILE, "w");
        if (f) {
            fprintf(f, "%s\n", safe);
            fclose(f);
        }
        dprintf(cfd, "OK captioned\n");
    } else {
        dprintf(cfd, "ERR unknown_command\n");
    }
    close(cfd);
}

int main(int argc, char **argv) {
    const char *sock_path = getenv("KAIN_ACCESS_SOCK");
    if (!sock_path || !sock_path[0]) sock_path = KAIN_ACCESS_SOCK;

    if (argc >= 2 && strcmp(argv[1], "--get") == 0) {
        char resp[512];
        if (kain_unix_request(sock_path, "GET", resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }
    if (argc >= 4 && strcmp(argv[1], "--set") == 0) {
        char req[256], resp[256];
        snprintf(req, sizeof(req), "SET %s %s", argv[2], argv[3]);
        if (kain_unix_request(sock_path, req, resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }
    if (argc >= 3 && strcmp(argv[1], "--speak") == 0) {
        char req[300], resp[128];
        snprintf(req, sizeof(req), "SPEAK %s", argv[2]);
        if (kain_unix_request(sock_path, req, resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }

    load_cfg();
    printf("[kain-access] KAIN_OS Accessibility Daemon v%s starting (scale=%d%% high_contrast=%d)\n",
        KAIN_ACCESS_VERSION, g_cfg.ui_scale_pct, g_cfg.high_contrast);
    fflush(stdout);

    if (argc > 1 && strcmp(argv[1], "--daemon") == 0) {
        signal(SIGTERM, handle_sig);
        signal(SIGINT, handle_sig);
        signal(SIGCHLD, SIG_IGN);
        signal(SIGPIPE, SIG_IGN);

        int sfd = kain_unix_listen(sock_path, 0666);
        if (sfd < 0) {
            fprintf(stderr, "[kain-access] Failed to listen on %s\n", sock_path);
            return 1;
        }
        printf("[kain-access] Listening on %s\n", sock_path);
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
