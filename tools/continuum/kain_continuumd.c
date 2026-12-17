/*
 * kain_continuumd — KAIN_OS Universal Cross-Device Continuity Daemon
 * Real TCP (:17160) + AF_UNIX (/run/kain/continuum.sock) peer sync server & client:
 *   - Paired device auth (PIN / token verification, persistent peer table)
 *   - Shared clipboard sync (/run/kain/shared_clipboard.txt)
 *   - Sandboxed file drop inbox (/var/lib/kain/continuum_inbox/<basename>)
 *   - Remote notification relay into kain-notifications
 *   - App URL / state handoff (/run/kain/handoff.txt)
 * SPDX-License-Identifier: MIT
 */

#include <arpa/inet.h>
#include <libgen.h>
#include <netdb.h>
#include <netinet/in.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#include "../../services/ipc/kain_unix_ipc.h"

#define KAIN_CONTINUUM_VERSION "0.1.0"
#define KAIN_CONTINUUM_PORT 17160
#define KAIN_CONTINUUM_SOCK "/run/kain/continuum.sock"
#define KAIN_NOTIFY_SOCK "/run/kain/notifications.sock"
#define KAIN_PEERS_FILE "/var/lib/kain/continuum_peers.tsv"
#define KAIN_INBOX_DIR "/var/lib/kain/continuum_inbox"
#define KAIN_CLIP_FILE "/run/kain/shared_clipboard.txt"
#define KAIN_HANDOFF_FILE "/run/kain/handoff.txt"
#define MAX_PEERS 32
#define MAX_DROP_BYTES (4 * 1024 * 1024)

typedef struct {
    char device_id[64];
    char pin[32];
    char last_addr[64];
    long paired_at;
} peer_entry_t;

static peer_entry_t g_peers[MAX_PEERS];
static int g_peer_count = 0;
static volatile sig_atomic_t g_running = 1;

static void handle_sig(int sig) {
    (void)sig;
    g_running = 0;
}

static bool ct_eq(const char *a, const char *b) {
    size_t la = strlen(a), lb = strlen(b);
    if (la != lb || la == 0) return false;
    unsigned char diff = 0;
    for (size_t i = 0; i < la; i++) diff |= (unsigned char)(a[i] ^ b[i]);
    return diff == 0;
}

static void save_peers(void) {
    kain_mkdir_parent(KAIN_PEERS_FILE, 0755);
    FILE *f = fopen(KAIN_PEERS_FILE, "w");
    if (!f) return;
    for (int i = 0; i < g_peer_count; i++) {
        fprintf(f, "%s\t%s\t%s\t%ld\n",
            g_peers[i].device_id, g_peers[i].pin,
            g_peers[i].last_addr, g_peers[i].paired_at);
    }
    fclose(f);
    chmod(KAIN_PEERS_FILE, 0600);
}

static void load_peers(void) {
    FILE *f = fopen(KAIN_PEERS_FILE, "r");
    if (!f) return;
    char line[256];
    while (fgets(line, sizeof(line), f) && g_peer_count < MAX_PEERS) {
        char *p = line;
        char *id = strsep(&p, "\t");
        char *pin = strsep(&p, "\t");
        char *addr = strsep(&p, "\t");
        char *ts = strsep(&p, "\t\r\n");
        if (id && pin && addr) {
            peer_entry_t *pe = &g_peers[g_peer_count++];
            kain_sanitize_field(id, pe->device_id, sizeof(pe->device_id));
            kain_sanitize_field(pin, pe->pin, sizeof(pe->pin));
            kain_sanitize_field(addr, pe->last_addr, sizeof(pe->last_addr));
            pe->paired_at = ts ? atol(ts) : 0;
        }
    }
    fclose(f);
}

static int find_peer(const char *dev) {
    for (int i = 0; i < g_peer_count; i++) {
        if (strcmp(g_peers[i].device_id, dev) == 0) return i;
    }
    return -1;
}

static bool verify_peer_pin(const char *dev, const char *pin) {
    int idx = find_peer(dev);
    if (idx < 0) return false;
    return ct_eq(g_peers[idx].pin, pin);
}

static void safe_basename(const char *in, char *out, size_t out_sz) {
    const char *slash = strrchr(in, '/');
    const char *bslash = strrchr(in, '\\');
    const char *base = in;
    if (slash && slash + 1 > base) base = slash + 1;
    if (bslash && bslash + 1 > base) base = bslash + 1;
    char tmp[128];
    kain_sanitize_field(base, tmp, sizeof(tmp));
    if (tmp[0] == '\0' || strcmp(tmp, ".") == 0 || strcmp(tmp, "..") == 0) {
        snprintf(out, out_sz, "drop.bin");
    } else {
        snprintf(out, out_sz, "%s", tmp);
    }
}

static void handle_line(int cfd, const char *peer_ip, bool local_trusted) {
    char header[1024];
    size_t hlen = 0;
    while (hlen + 1 < sizeof(header)) {
        char c;
        ssize_t n = read(cfd, &c, 1);
        if (n <= 0) break;
        if (c == '\n') break;
        if (c != '\r') header[hlen++] = c;
    }
    header[hlen] = '\0';
    if (hlen == 0) return;

    char *p = header;
    char *cmd = strsep(&p, "\t");

    if (strcmp(cmd, "PING") == 0) {
        dprintf(cfd, "PONG KAIN_CONTINUUM %s peers=%d\n", KAIN_CONTINUUM_VERSION, g_peer_count);
    } else if (strcmp(cmd, "LIST") == 0 && local_trusted) {
        for (int i = 0; i < g_peer_count; i++) {
            dprintf(cfd, "%s\t%s\t%ld\n", g_peers[i].device_id, g_peers[i].last_addr, g_peers[i].paired_at);
        }
        dprintf(cfd, "END peers=%d\n", g_peer_count);
    } else if (strcmp(cmd, "PAIR") == 0) {
        char *dev = strsep(&p, "\t");
        char *pin = strsep(&p, "\t");
        if (!dev || !pin || strlen(pin) < 4) {
            dprintf(cfd, "ERR usage: PAIR\\t<device_id>\\t<pin>=4+chars\n");
        } else {
            int idx = find_peer(dev);
            if (idx < 0 && g_peer_count < MAX_PEERS) idx = g_peer_count++;
            if (idx >= 0) {
                kain_sanitize_field(dev, g_peers[idx].device_id, sizeof(g_peers[idx].device_id));
                kain_sanitize_field(pin, g_peers[idx].pin, sizeof(g_peers[idx].pin));
                kain_sanitize_field(peer_ip ? peer_ip : "local", g_peers[idx].last_addr, sizeof(g_peers[idx].last_addr));
                g_peers[idx].paired_at = (long)time(NULL);
                save_peers();
                dprintf(cfd, "OK PAIRED %s\n", g_peers[idx].device_id);
            } else {
                dprintf(cfd, "ERR peer_table_full\n");
            }
        }
    } else if (strcmp(cmd, "CLIP") == 0) {
        char *dev = strsep(&p, "\t");
        char *pin = strsep(&p, "\t");
        char *text = p;
        if (!dev || !pin || !text) {
            dprintf(cfd, "ERR usage: CLIP\\t<dev>\\t<pin>\\t<text>\n");
        } else if (!verify_peer_pin(dev, pin)) {
            dprintf(cfd, "DENY auth_failed\n");
        } else {
            kain_mkdir_parent(KAIN_CLIP_FILE, 0755);
            FILE *f = fopen(KAIN_CLIP_FILE, "w");
            if (f) {
                fprintf(f, "%s", text);
                fclose(f);
            }
            dprintf(cfd, "OK CLIP %zu\n", strlen(text));
        }
    } else if (strcmp(cmd, "DROP") == 0) {
        char *dev = strsep(&p, "\t");
        char *pin = strsep(&p, "\t");
        char *fname = strsep(&p, "\t");
        char *sz_s = strsep(&p, "\t");
        long sz = sz_s ? atol(sz_s) : -1;
        if (!dev || !pin || !fname || sz < 0 || sz > MAX_DROP_BYTES) {
            dprintf(cfd, "ERR invalid_drop\n");
        } else if (!verify_peer_pin(dev, pin)) {
            dprintf(cfd, "DENY auth_failed\n");
        } else {
            char safe_name[128];
            safe_basename(fname, safe_name, sizeof(safe_name));
            kain_mkdir_p(KAIN_INBOX_DIR, 0755);
            char dst[256];
            snprintf(dst, sizeof(dst), "%s/%s", KAIN_INBOX_DIR, safe_name);
            FILE *out = fopen(dst, "wb");
            if (!out) {
                dprintf(cfd, "ERR open_failed\n");
            } else {
                char buf[4096];
                long rem = sz;
                while (rem > 0) {
                    size_t chunk = rem > (long)sizeof(buf) ? sizeof(buf) : (size_t)rem;
                    ssize_t r = read(cfd, buf, chunk);
                    if (r <= 0) break;
                    fwrite(buf, 1, (size_t)r, out);
                    rem -= (long)r;
                }
                fclose(out);
                if (rem == 0) {
                    char nreq[512];
                    snprintf(nreq, sizeof(nreq), "POST continuum\t1\tFile Received (%s)\tSaved %s (%ld bytes)",
                        dev, safe_name, sz);
                    kain_unix_request(KAIN_NOTIFY_SOCK, nreq, NULL, 0);
                    dprintf(cfd, "OK DROP %s %ld\n", dst, sz);
                } else {
                    unlink(dst);
                    dprintf(cfd, "ERR truncated\n");
                }
            }
        }
    } else if (strcmp(cmd, "NOTIFY") == 0) {
        char *dev = strsep(&p, "\t");
        char *pin = strsep(&p, "\t");
        char *summary = strsep(&p, "\t");
        char *body = p ? p : "";
        if (!dev || !pin || !summary) {
            dprintf(cfd, "ERR invalid_notify\n");
        } else if (!verify_peer_pin(dev, pin)) {
            dprintf(cfd, "DENY auth_failed\n");
        } else {
            char nreq[512], nresp[128];
            snprintf(nreq, sizeof(nreq), "POST continuum.%s\t1\t%s\t%s", dev, summary, body);
            if (kain_unix_request(KAIN_NOTIFY_SOCK, nreq, nresp, sizeof(nresp)) == 0) {
                dprintf(cfd, "OK RELAYED %s", nresp);
            } else {
                dprintf(cfd, "OK ACCEPTED (notify_offline)\n");
            }
        }
    } else if (strcmp(cmd, "HANDOFF") == 0) {
        char *dev = strsep(&p, "\t");
        char *pin = strsep(&p, "\t");
        char *uri = p;
        if (!dev || !pin || !uri || !verify_peer_pin(dev, pin)) {
            dprintf(cfd, "DENY auth_failed\n");
        } else {
            kain_mkdir_parent(KAIN_HANDOFF_FILE, 0755);
            FILE *f = fopen(KAIN_HANDOFF_FILE, "w");
            if (f) {
                fprintf(f, "%s\t%s\n", dev, uri);
                fclose(f);
            }
            dprintf(cfd, "OK HANDOFF %s\n", uri);
        }
    } else {
        dprintf(cfd, "ERR unknown_command\n");
    }
}

static int tcp_connect(const char *host, int port) {
    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    char port_s[16];
    snprintf(port_s, sizeof(port_s), "%d", port);
    if (getaddrinfo(host, port_s, &hints, &res) != 0) return -1;
    int fd = -1;
    for (struct addrinfo *it = res; it; it = it->ai_next) {
        fd = socket(it->ai_family, it->ai_socktype, it->ai_protocol);
        if (fd < 0) continue;
        if (connect(fd, it->ai_addr, it->ai_addrlen) == 0) break;
        close(fd);
        fd = -1;
    }
    freeaddrinfo(res);
    return fd;
}

static int send_tcp_cmd(const char *host, int port, const char *line, const char *file_path) {
    int fd = tcp_connect(host, port);
    if (fd < 0) {
        fprintf(stderr, "[kain-continuum] Failed to connect to %s:%d\n", host, port);
        return 1;
    }
    dprintf(fd, "%s\n", line);
    if (file_path) {
        FILE *f = fopen(file_path, "rb");
        if (f) {
            char buf[4096];
            size_t r;
            while ((r = fread(buf, 1, sizeof(buf), f)) > 0) {
                if (write(fd, buf, r) < 0) break;
            }
            fclose(f);
        }
    }
    char resp[1024];
    ssize_t n = read(fd, resp, sizeof(resp) - 1);
    if (n > 0) {
        resp[n] = '\0';
        printf("%s", resp);
    }
    close(fd);
    return (n > 0 && (strncmp(resp, "OK", 2) == 0 || strncmp(resp, "PONG", 4) == 0)) ? 0 : 1;
}

static int tcp_listen(int port) {
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    int opt = 1;
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons((uint16_t)port);
    if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0 || listen(fd, 16) < 0) {
        close(fd);
        return -1;
    }
    return fd;
}

int main(int argc, char **argv) {
    int port = KAIN_CONTINUUM_PORT;
    const char *env_port = getenv("KAIN_CONTINUUM_PORT");
    if (env_port && atoi(env_port) > 0) port = atoi(env_port);

    if (argc >= 5 && strcmp(argv[1], "--pair") == 0) {
        char line[256];
        snprintf(line, sizeof(line), "PAIR\t%s\t%s", argv[3], argv[4]);
        return send_tcp_cmd(argv[2], port, line, NULL);
    }
    if (argc >= 6 && strcmp(argv[1], "--send-clip") == 0) {
        char line[1024];
        snprintf(line, sizeof(line), "CLIP\t%s\t%s\t%s", argv[3], argv[4], argv[5]);
        return send_tcp_cmd(argv[2], port, line, NULL);
    }
    if (argc >= 6 && strcmp(argv[1], "--send-file") == 0) {
        struct stat st;
        if (stat(argv[5], &st) != 0) return 1;
        char base[128], line[512];
        safe_basename(argv[5], base, sizeof(base));
        snprintf(line, sizeof(line), "DROP\t%s\t%s\t%s\t%ld", argv[3], argv[4], base, (long)st.st_size);
        return send_tcp_cmd(argv[2], port, line, argv[5]);
    }
    if (argc >= 2 && strcmp(argv[1], "--list-peers") == 0) {
        char resp[4096];
        if (kain_unix_request(KAIN_CONTINUUM_SOCK, "LIST", resp, sizeof(resp)) == 0) {
            printf("%s", resp);
            return 0;
        }
        return 1;
    }

    load_peers();
    printf("[kain-continuum] KAIN_OS Continuity Daemon v%s (port=%d peers=%d)\n",
        KAIN_CONTINUUM_VERSION, port, g_peer_count);
    fflush(stdout);

    if (argc > 1 && strcmp(argv[1], "--daemon") == 0) {
        signal(SIGTERM, handle_sig);
        signal(SIGINT, handle_sig);
        signal(SIGPIPE, SIG_IGN);

        int ufd = kain_unix_listen(KAIN_CONTINUUM_SOCK, 0666);
        int tfd = tcp_listen(port);
        if (ufd < 0 && tfd < 0) return 1;
        printf("[kain-continuum] Listening on %s and TCP :%d\n", KAIN_CONTINUUM_SOCK, port);
        fflush(stdout);

        while (g_running) {
            struct pollfd pfds[2];
            int nfds = 0;
            int uidx = -1, tidx = -1;
            if (ufd >= 0) {
                uidx = nfds;
                pfds[nfds].fd = ufd;
                pfds[nfds].events = POLLIN;
                nfds++;
            }
            if (tfd >= 0) {
                tidx = nfds;
                pfds[nfds].fd = tfd;
                pfds[nfds].events = POLLIN;
                nfds++;
            }
            int rc = poll(pfds, (nfds_t)nfds, 2000);
            if (rc > 0) {
                if (uidx >= 0 && (pfds[uidx].revents & POLLIN)) {
                    int cfd = accept(ufd, NULL, NULL);
                    if (cfd >= 0) {
                        handle_line(cfd, "local", true);
                        close(cfd);
                    }
                }
                if (tidx >= 0 && (pfds[tidx].revents & POLLIN)) {
                    struct sockaddr_in ca;
                    socklen_t cl = sizeof(ca);
                    int cfd = accept(tfd, (struct sockaddr *)&ca, &cl);
                    if (cfd >= 0) {
                        char ip[64] = "peer";
                        inet_ntop(AF_INET, &ca.sin_addr, ip, sizeof(ip));
                        handle_line(cfd, ip, false);
                        close(cfd);
                    }
                }
            }
        }
        if (ufd >= 0) {
            close(ufd);
            unlink(KAIN_CONTINUUM_SOCK);
        }
        if (tfd >= 0) close(tfd);
    }
    return 0;
}
