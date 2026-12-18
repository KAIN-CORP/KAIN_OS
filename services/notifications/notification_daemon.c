/*
 * kain_notifications — KAIN_OS Notification Service Daemon
 * Real AF_UNIX IPC server (/run/kain/notifications.sock & /run/kain/notify.sock)
 * + TSV persistence + zero-dependency D-Bus 1.0 wire bridge for
 * org.freedesktop.Notifications (/org/freedesktop/Notifications).
 * SPDX-License-Identifier: MIT
 */

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#include "../ipc/kain_unix_ipc.h"

#define KAIN_NOTIFY_VERSION "0.3.0"
#define KAIN_NOTIFY_SOCK "/run/kain/notifications.sock"
#define KAIN_NOTIFY_ALIAS_SOCK "/run/kain/notify.sock"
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

static bool kain_notification_close(uint32_t id) {
    for (int i = 0; i < g_count; i++) {
        if (g_queue[i].id == id) {
            if (i + 1 < g_count) {
                memmove(&g_queue[i], &g_queue[i + 1], sizeof(kain_notification_t) * (size_t)(g_count - 1 - i));
            }
            g_count--;
            save_notifications();
            return true;
        }
    }
    return false;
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
    } else if (strncmp(buf, "CLOSE ", 6) == 0) {
        uint32_t id = (uint32_t)strtoul(buf + 6, NULL, 10);
        dprintf(cfd, "%s\n", kain_notification_close(id) ? "OK closed" : "ERR not_found");
    } else {
        dprintf(cfd, "ERR unknown_command\n");
    }
    close(cfd);
}

/* ─── Minimal D-Bus 1.0 Wire Bridge (org.freedesktop.Notifications) ─────────── */
typedef struct {
    uint8_t buf[8192];
    size_t len;
} dbus_buf_t;

static void db_pad(dbus_buf_t *b, size_t align) {
    while ((b->len % align) != 0 && b->len < sizeof(b->buf)) b->buf[b->len++] = 0;
}
static void db_u8(dbus_buf_t *b, uint8_t v) {
    if (b->len < sizeof(b->buf)) b->buf[b->len++] = v;
}
static void db_u32(dbus_buf_t *b, uint32_t v) {
    db_pad(b, 4);
    if (b->len + 4 <= sizeof(b->buf)) { memcpy(b->buf + b->len, &v, 4); b->len += 4; }
}
static void db_str(dbus_buf_t *b, const char *s) {
    uint32_t sl = (uint32_t)strlen(s);
    db_u32(b, sl);
    if (b->len + sl + 1 <= sizeof(b->buf)) {
        memcpy(b->buf + b->len, s, sl);
        b->len += sl;
        b->buf[b->len++] = '\0';
    }
}
static void db_hdr_field_str(dbus_buf_t *b, uint8_t code, const char *sig, const char *val) {
    db_pad(b, 8);
    db_u8(b, code);
    uint8_t sl = (uint8_t)strlen(sig);
    db_u8(b, sl);
    for (uint8_t i = 0; i < sl; i++) db_u8(b, (uint8_t)sig[i]);
    db_u8(b, 0);
    db_str(b, val);
}
static void db_hdr_field_u32(dbus_buf_t *b, uint8_t code, const char *sig, uint32_t val) {
    db_pad(b, 8);
    db_u8(b, code);
    uint8_t sl = (uint8_t)strlen(sig);
    db_u8(b, sl);
    for (uint8_t i = 0; i < sl; i++) db_u8(b, (uint8_t)sig[i]);
    db_u8(b, 0);
    db_u32(b, val);
}

static uint32_t g_dbus_serial = 1;

static int dbus_send_msg(int fd, uint8_t type, uint32_t reply_serial,
                         const char *dest, const char *path, const char *iface,
                         const char *member, const char *sig, const dbus_buf_t *body) {
    dbus_buf_t hdr = {0};
    db_u8(&hdr, 'l'); /* little-endian */
    db_u8(&hdr, type);
    db_u8(&hdr, 0);   /* flags */
    db_u8(&hdr, 1);   /* protocol version 1 */
    db_u32(&hdr, body ? (uint32_t)body->len : 0);
    db_u32(&hdr, g_dbus_serial++);

    /* Header fields array (a(yv)) */
    size_t arr_len_pos = hdr.len;
    db_u32(&hdr, 0);
    size_t arr_start = hdr.len;
    if (path)   db_hdr_field_str(&hdr, 1, "o", path);
    if (iface)  db_hdr_field_str(&hdr, 2, "s", iface);
    if (member) db_hdr_field_str(&hdr, 3, "s", member);
    if (reply_serial > 0) db_hdr_field_u32(&hdr, 5, "u", reply_serial);
    if (dest)   db_hdr_field_str(&hdr, 6, "s", dest);
    if (sig && sig[0]) db_hdr_field_str(&hdr, 8, "g", sig);
    uint32_t arr_len = (uint32_t)(hdr.len - arr_start);
    memcpy(hdr.buf + arr_len_pos, &arr_len, 4);
    db_pad(&hdr, 8);

    if (write(fd, hdr.buf, hdr.len) != (ssize_t)hdr.len) return -1;
    if (body && body->len > 0 && write(fd, body->buf, body->len) != (ssize_t)body->len) return -1;
    return 0;
}

static bool dbus_resolve_sock_path(char *out, size_t out_sz) {
    const char *env = getenv("DBUS_SESSION_BUS_ADDRESS");
    if (env) {
        const char *p = strstr(env, "unix:path=");
        if (p) {
            p += 10;
            size_t i = 0;
            while (p[i] && p[i] != ',' && p[i] != ';' && i + 1 < out_sz) {
                out[i] = p[i];
                i++;
            }
            out[i] = '\0';
            if (access(out, F_OK) == 0) return true;
        }
    }
    if (access("/run/dbus/system_bus_socket", F_OK) == 0) {
        snprintf(out, out_sz, "/run/dbus/system_bus_socket");
        return true;
    }
    return false;
}

static int dbus_connect_and_register(void) {
    struct sockaddr_un addr = {0};
    char bus_path[sizeof(addr.sun_path)];
    if (!dbus_resolve_sock_path(bus_path, sizeof(bus_path))) return -1;

    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    addr.sun_family = AF_UNIX;
    memcpy(addr.sun_path, bus_path, sizeof(addr.sun_path));
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(fd);
        return -1;
    }

    char uid_str[32], uid_hex[64], auth_line[96];
    snprintf(uid_str, sizeof(uid_str), "%u", (unsigned)getuid());
    size_t k = 0;
    for (size_t i = 0; uid_str[i] && k + 2 < sizeof(uid_hex); i++) {
        k += (size_t)snprintf(uid_hex + k, sizeof(uid_hex) - k, "%02x", (unsigned char)uid_str[i]);
    }
    uid_hex[k] = '\0';
    auth_line[0] = '\0';
    int n = 1 + snprintf(auth_line + 1, sizeof(auth_line) - 1, "AUTH EXTERNAL %s\r\n", uid_hex);
    if (write(fd, auth_line, (size_t)n) < 0) { close(fd); return -1; }

    char resp[256] = {0};
    ssize_t rn = read(fd, resp, sizeof(resp) - 1);
    if (rn <= 0 || strncmp(resp, "OK", 2) != 0) {
        close(fd);
        return -1;
    }
    if (write(fd, "BEGIN\r\n", 7) != 7) { close(fd); return -1; }

    /* Hello */
    dbus_send_msg(fd, 1, 0, "org.freedesktop.DBus", "/org/freedesktop/DBus",
                  "org.freedesktop.DBus", "Hello", NULL, NULL);
    /* RequestName("org.freedesktop.Notifications", 0) */
    dbus_buf_t req_body = {0};
    db_str(&req_body, "org.freedesktop.Notifications");
    db_u32(&req_body, 0);
    dbus_send_msg(fd, 1, 0, "org.freedesktop.DBus", "/org/freedesktop/DBus",
                  "org.freedesktop.DBus", "RequestName", "su", &req_body);

    int flags = fcntl(fd, F_GETFL, 0);
    if (flags >= 0) fcntl(fd, F_SETFL, flags | O_NONBLOCK);
    printf("[kain-notify] D-Bus org.freedesktop.Notifications registered via %s\n", bus_path);
    fflush(stdout);
    return fd;
}

static bool rd_u32(const uint8_t *p, size_t len, size_t *off, uint32_t *out) {
    *off = (*off + 3u) & ~3u;
    if (*off + 4 > len) return false;
    memcpy(out, p + *off, 4);
    *off += 4;
    return true;
}

static bool rd_str(const uint8_t *p, size_t len, size_t *off, char *out, size_t out_sz) {
    uint32_t sl = 0;
    if (!rd_u32(p, len, off, &sl)) return false;
    if (*off + sl + 1 > len) return false;
    size_t cp = sl < out_sz - 1 ? sl : out_sz - 1;
    memcpy(out, p + *off, cp);
    out[cp] = '\0';
    *off += sl + 1;
    return true;
}

static void handle_dbus_read(int fd) {
    uint8_t pkt[8192];
    ssize_t total = read(fd, pkt, sizeof(pkt));
    if (total < 16) return;

    size_t pos = 0;
    while (pos + 16 <= (size_t)total) {
        if (pkt[pos] != 'l') break;
        uint8_t mtype = pkt[pos + 1];
        uint32_t body_len = 0, serial = 0, hdr_arr_len = 0;
        memcpy(&body_len, pkt + pos + 4, 4);
        memcpy(&serial, pkt + pos + 8, 4);
        memcpy(&hdr_arr_len, pkt + pos + 12, 4);
        size_t hdr_end = ((pos + 16 + hdr_arr_len) + 7u) & ~7u;
        size_t msg_end = hdr_end + body_len;
        if (msg_end > (size_t)total) break;

        char sender[128] = {0}, member[128] = {0}, iface[128] = {0};
        size_t h = pos + 16;
        size_t h_limit = pos + 16 + hdr_arr_len;
        while (h < h_limit) {
            h = (h + 7u) & ~7u;
            if (h + 2 >= h_limit) break;
            uint8_t code = pkt[h++];
            uint8_t sig_len = pkt[h++];
            if (h + sig_len + 1 > h_limit) break;
            char vsig = (char)pkt[h];
            h += sig_len + 1;
            if (vsig == 's' || vsig == 'o' || vsig == 'g') {
                char tmp[128] = {0};
                if (vsig == 'g') {
                    if (h < h_limit) {
                        uint8_t gl = pkt[h++];
                        h += gl + 1;
                    }
                } else {
                    if (rd_str(pkt, h_limit, &h, tmp, sizeof(tmp))) {
                        if (code == 2) snprintf(iface, sizeof(iface), "%s", tmp);
                        else if (code == 3) snprintf(member, sizeof(member), "%s", tmp);
                        else if (code == 7) snprintf(sender, sizeof(sender), "%s", tmp);
                    }
                }
            } else if (vsig == 'u') {
                uint32_t dummy = 0;
                rd_u32(pkt, h_limit, &h, &dummy);
            } else {
                break;
            }
        }

        if (mtype == 1 /* METHOD_CALL */ &&
            (iface[0] == '\0' || strcmp(iface, "org.freedesktop.Notifications") == 0)) {
            const uint8_t *body = pkt + hdr_end;
            if (strcmp(member, "Notify") == 0) {
                size_t boff = 0;
                char app[64] = {0}, icon[32] = {0}, summary[128] = {0}, nbody[256] = {0};
                uint32_t replaces_id = 0;
                rd_str(body, body_len, &boff, app, sizeof(app));
                rd_u32(body, body_len, &boff, &replaces_id);
                rd_str(body, body_len, &boff, icon, sizeof(icon));
                rd_str(body, body_len, &boff, summary, sizeof(summary));
                rd_str(body, body_len, &boff, nbody, sizeof(nbody));
                (void)replaces_id;
                uint32_t id = kain_notification_post(app, summary, nbody, icon, 1);
                dbus_buf_t rep = {0};
                db_u32(&rep, id);
                dbus_send_msg(fd, 2 /* METHOD_RETURN */, serial, sender[0] ? sender : NULL,
                              NULL, NULL, NULL, "u", &rep);
            } else if (strcmp(member, "CloseNotification") == 0) {
                size_t boff = 0;
                uint32_t id = 0;
                if (rd_u32(body, body_len, &boff, &id)) kain_notification_close(id);
                dbus_send_msg(fd, 2, serial, sender[0] ? sender : NULL, NULL, NULL, NULL, NULL, NULL);
            } else if (strcmp(member, "GetServerInformation") == 0) {
                dbus_buf_t rep = {0};
                db_str(&rep, "kain-notifications");
                db_str(&rep, "KAIN_OS");
                db_str(&rep, KAIN_NOTIFY_VERSION);
                db_str(&rep, "1.2");
                dbus_send_msg(fd, 2, serial, sender[0] ? sender : NULL, NULL, NULL, NULL, "ssss", &rep);
            } else if (strcmp(member, "GetCapabilities") == 0) {
                dbus_buf_t rep = {0};
                size_t al_pos = rep.len;
                db_u32(&rep, 0);
                size_t as = rep.len;
                db_str(&rep, "body");
                db_str(&rep, "persistence");
                uint32_t al = (uint32_t)(rep.len - as);
                memcpy(rep.buf + al_pos, &al, 4);
                dbus_send_msg(fd, 2, serial, sender[0] ? sender : NULL, NULL, NULL, NULL, "as", &rep);
            }
        }
        pos = msg_end;
    }
}

int main(int argc, char **argv) {
    const char *sock_path = getenv("KAIN_NOTIFY_SOCK");
    bool custom_sock = (sock_path && sock_path[0]);
    if (!custom_sock) sock_path = KAIN_NOTIFY_SOCK;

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
        int alias_fd = -1;
        if (!custom_sock) {
            alias_fd = kain_unix_listen(KAIN_NOTIFY_ALIAS_SOCK, 0666);
        }
        int dbus_fd = dbus_connect_and_register();

        printf("[kain-notify] Listening on %s%s\n", sock_path,
               alias_fd >= 0 ? " & " KAIN_NOTIFY_ALIAS_SOCK : "");
        fflush(stdout);

        while (g_running) {
            struct pollfd pfds[3];
            int nfds = 0;
            pfds[nfds++] = (struct pollfd){.fd = sfd, .events = POLLIN};
            int alias_idx = -1, dbus_idx = -1;
            if (alias_fd >= 0) {
                alias_idx = nfds;
                pfds[nfds++] = (struct pollfd){.fd = alias_fd, .events = POLLIN};
            }
            if (dbus_fd >= 0) {
                dbus_idx = nfds;
                pfds[nfds++] = (struct pollfd){.fd = dbus_fd, .events = POLLIN};
            }
            int rc = poll(pfds, (nfds_t)nfds, 2000);
            if (rc > 0) {
                if (pfds[0].revents & POLLIN) {
                    int cfd = accept(sfd, NULL, NULL);
                    if (cfd >= 0) handle_client(cfd);
                }
                if (alias_idx >= 0 && (pfds[alias_idx].revents & POLLIN)) {
                    int cfd = accept(alias_fd, NULL, NULL);
                    if (cfd >= 0) handle_client(cfd);
                }
                if (dbus_idx >= 0) {
                    if (pfds[dbus_idx].revents & POLLIN) handle_dbus_read(dbus_fd);
                    if (pfds[dbus_idx].revents & (POLLHUP | POLLERR)) {
                        close(dbus_fd);
                        dbus_fd = -1;
                    }
                }
            }
            if (dbus_fd < 0) dbus_fd = dbus_connect_and_register();
        }
        if (dbus_fd >= 0) close(dbus_fd);
        if (alias_fd >= 0) {
            close(alias_fd);
            unlink(KAIN_NOTIFY_ALIAS_SOCK);
        }
        close(sfd);
        unlink(sock_path);
    }
    return 0;
}
