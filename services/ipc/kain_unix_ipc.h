/*
 * kain_unix_ipc.h — Shared non-duplicating AF_UNIX IPC and path helpers for KAIN_OS daemons.
 * SPDX-License-Identifier: MIT
 */
#ifndef KAIN_UNIX_IPC_H
#define KAIN_UNIX_IPC_H

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/un.h>
#include <unistd.h>

static inline void kain_mkdir_p(const char *path, mode_t mode) {
    char tmp[512];
    snprintf(tmp, sizeof(tmp), "%s", path);
    size_t len = strlen(tmp);
    if (len == 0) return;
    if (tmp[len - 1] == '/') tmp[len - 1] = '\0';
    for (char *p = tmp + 1; *p; p++) {
        if (*p == '/') {
            *p = '\0';
            mkdir(tmp, mode);
            *p = '/';
        }
    }
    mkdir(tmp, mode);
}

static inline void kain_mkdir_parent(const char *file_path, mode_t mode) {
    char tmp[512];
    snprintf(tmp, sizeof(tmp), "%s", file_path);
    char *slash = strrchr(tmp, '/');
    if (slash && slash != tmp) {
        *slash = '\0';
        kain_mkdir_p(tmp, mode);
    }
}

static inline void kain_sanitize_field(const char *in, char *out, size_t out_sz) {
    if (!out || out_sz == 0) return;
    if (!in) {
        out[0] = '\0';
        return;
    }
    size_t j = 0;
    for (size_t i = 0; in[i] != '\0' && j + 1 < out_sz; i++) {
        unsigned char c = (unsigned char)in[i];
        if (c == '\n' || c == '\r' || c == '\t') {
            out[j++] = ' ';
        } else if (c >= 0x20 || c >= 0x80) {
            out[j++] = (char)c;
        }
    }
    out[j] = '\0';
}

static inline int kain_unix_listen(const char *sock_path, mode_t mode) {
    kain_mkdir_parent(sock_path, 0755);
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    if (strlen(sock_path) >= sizeof(addr.sun_path)) {
        close(fd);
        errno = ENAMETOOLONG;
        return -1;
    }
    snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", sock_path);
    unlink(sock_path);

    if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(fd);
        return -1;
    }
    chmod(sock_path, mode);
    if (listen(fd, 16) < 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static inline int kain_unix_request(const char *sock_path, const char *req, char *resp, size_t resp_sz) {
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", sock_path);

    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(fd);
        return -1;
    }

    size_t rlen = strlen(req);
    if (write(fd, req, rlen) < 0 || (rlen > 0 && req[rlen - 1] != '\n' && write(fd, "\n", 1) < 0)) {
        close(fd);
        return -1;
    }

    if (resp && resp_sz > 0) {
        size_t total = 0;
        while (total + 1 < resp_sz) {
            ssize_t n = read(fd, resp + total, resp_sz - 1 - total);
            if (n <= 0) break;
            total += (size_t)n;
        }
        resp[total] = '\0';
    }
    close(fd);
    return 0;
}

#endif
