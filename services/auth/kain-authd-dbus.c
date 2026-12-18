/* kain-authd-dbus — thin D-Bus front end for kain-authd.
 *
 * Owns dev.kain.Auth1 on the system bus and forwards calls to the local
 * AF_UNIX JSON socket. Kept small on purpose: policy stays in kain_authd.py.
 * Exposes: Unlock, VerifyFinger, Status, IsUnlocked, VaultSeal, VaultUnseal,
 *          LockdownEnter, LockdownExit.
 */
#include <dbus/dbus.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#define SOCKET_PATH "/run/kain/auth.sock"
#define BUS_NAME "dev.kain.Auth1"
#define IFACE "dev.kain.Auth1"

static void json_escape(const char *src, char *dst, size_t dst_sz) {
    if (!dst || dst_sz == 0) return;
    if (!src) { dst[0] = '\0'; return; }
    size_t j = 0;
    for (size_t i = 0; src[i] != '\0' && j + 2 < dst_sz; i++) {
        unsigned char c = (unsigned char)src[i];
        if (c == '"' || c == '\\') {
            if (j + 2 >= dst_sz) break;
            dst[j++] = '\\';
            dst[j++] = (char)c;
        } else if (c == '\n') {
            if (j + 2 >= dst_sz) break;
            dst[j++] = '\\';
            dst[j++] = 'n';
        } else if (c == '\r' || c == '\t') {
            dst[j++] = ' ';
        } else if (c >= 0x20) {
            dst[j++] = (char)c;
        }
    }
    dst[j] = '\0';
}

static int ask(const char *json, char *out, size_t outlen) {
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    struct sockaddr_un addr = {0};
    addr.sun_family = AF_UNIX;
    strncpy(addr.sun_path, SOCKET_PATH, sizeof(addr.sun_path) - 1);
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) { close(fd); return -1; }
    size_t len = strlen(json);
    size_t off = 0;
    while (off < len) {
        ssize_t w = write(fd, json + off, len - off);
        if (w <= 0) { close(fd); return -1; }
        off += (size_t)w;
    }
    size_t total = 0;
    while (total + 1 < outlen) {
        ssize_t n = read(fd, out + total, outlen - 1 - total);
        if (n <= 0) break;
        total += (size_t)n;
        if (memchr(out, '\n', total) != NULL) break;
    }
    close(fd);
    if (total == 0) return -1;
    out[total] = '\0';
    return 0;
}

static int ok_and(const char *resp, const char *field) {
    if (!strstr(resp, "\"ok\": true") && !strstr(resp, "\"ok\":true")) return 0;
    if (field && !strstr(resp, field)) return 0;
    return 1;
}

static DBusHandlerResult reply_bool(DBusConnection *conn, DBusMessage *msg, int val) {
    DBusMessage *reply = dbus_message_new_method_return(msg);
    if (!reply) return DBUS_HANDLER_RESULT_NEED_MEMORY;
    dbus_bool_t b = val ? TRUE : FALSE;
    dbus_message_append_args(reply, DBUS_TYPE_BOOLEAN, &b, DBUS_TYPE_INVALID);
    dbus_connection_send(conn, reply, NULL);
    dbus_message_unref(reply);
    return DBUS_HANDLER_RESULT_HANDLED;
}

static DBusHandlerResult reply_string(DBusConnection *conn, DBusMessage *msg, const char *text) {
    DBusMessage *reply = dbus_message_new_method_return(msg);
    if (!reply) return DBUS_HANDLER_RESULT_NEED_MEMORY;
    dbus_message_append_args(reply, DBUS_TYPE_STRING, &text, DBUS_TYPE_INVALID);
    dbus_connection_send(conn, reply, NULL);
    dbus_message_unref(reply);
    return DBUS_HANDLER_RESULT_HANDLED;
}

static DBusHandlerResult handle(DBusConnection *conn, DBusMessage *msg, void *data) {
    (void)data;
    const char *member = dbus_message_get_member(msg);
    if (!member) return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;

    char json[4096] = {0};
    char resp[8192] = {0};
    const char *pin = "";
    const char *finger = "right_index";

    if (!strcmp(member, "Unlock")) {
        if (!dbus_message_get_args(msg, NULL, DBUS_TYPE_STRING, &pin, DBUS_TYPE_INVALID))
            return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
        char epin[512];
        json_escape(pin, epin, sizeof(epin));
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"authenticate\",\"args\":{\"user\":\"kain\",\"secret\":\"%s\"}}\n", epin);
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        if (ok && strstr(resp, "\"ok\": false")) ok = 0;
        return reply_bool(conn, msg, ok);
    }

    if (!strcmp(member, "VerifyFinger")) {
        if (!dbus_message_get_args(msg, NULL, DBUS_TYPE_STRING, &finger, DBUS_TYPE_INVALID))
            finger = "right_index";
        char efinger[256];
        json_escape(finger, efinger, sizeof(efinger));
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"verify_finger\",\"args\":{\"user\":\"kain\",\"finger_id\":\"%s\"}}\n", efinger);
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        if (ok && strstr(resp, "\"ok\": false")) ok = 0;
        return reply_bool(conn, msg, ok);
    }

    if (!strcmp(member, "Status")) {
        snprintf(json, sizeof(json), "{\"cmd\":\"status\",\"args\":{\"user\":\"kain\"}}\n");
        int ok = ask(json, resp, sizeof(resp)) == 0;
        return reply_string(conn, msg, ok ? resp : "{\"ok\":false,\"error\":\"service unavailable\"}");
    }

    if (!strcmp(member, "IsUnlocked")) {
        snprintf(json, sizeof(json), "{\"cmd\":\"is_unlocked\",\"args\":{\"user\":\"kain\"}}\n");
        int ok = ask(json, resp, sizeof(resp)) == 0 &&
                 ok_and(resp, "\"unlocked\": true");
        return reply_bool(conn, msg, ok);
    }

    if (!strcmp(member, "VaultSeal")) {
        const char *name = "", *plaintext = "";
        if (!dbus_message_get_args(msg, NULL,
                DBUS_TYPE_STRING, &name,
                DBUS_TYPE_STRING, &plaintext,
                DBUS_TYPE_INVALID))
            return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
        char ename[256], ept[2048];
        json_escape(name, ename, sizeof(ename));
        json_escape(plaintext, ept, sizeof(ept));
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"vault_seal\",\"args\":{\"user\":\"kain\",\"name\":\"%s\",\"plaintext\":\"%s\"}}\n",
                 ename, ept);
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        return reply_bool(conn, msg, ok);
    }

    if (!strcmp(member, "VaultUnseal")) {
        const char *name = "";
        if (!dbus_message_get_args(msg, NULL, DBUS_TYPE_STRING, &name, DBUS_TYPE_INVALID))
            return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
        char ename[256];
        json_escape(name, ename, sizeof(ename));
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"vault_unseal\",\"args\":{\"user\":\"kain\",\"name\":\"%s\"}}\n", ename);
        int ok = ask(json, resp, sizeof(resp)) == 0;
        return reply_string(conn, msg, ok ? resp : "{\"ok\":false,\"error\":\"service unavailable\"}");
    }

    if (!strcmp(member, "LockdownEnter")) {
        snprintf(json, sizeof(json), "{\"cmd\":\"lockdown_enter\",\"args\":{\"trigger\":\"dbus\"}}\n");
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        return reply_bool(conn, msg, ok);
    }

    if (!strcmp(member, "LockdownExit")) {
        if (!dbus_message_get_args(msg, NULL, DBUS_TYPE_STRING, &pin, DBUS_TYPE_INVALID))
            return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
        char epin[512];
        json_escape(pin, epin, sizeof(epin));
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"lockdown_exit\",\"args\":{\"user\":\"kain\",\"pin\":\"%s\"}}\n", epin);
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        return reply_bool(conn, msg, ok);
    }

    return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
}

static DBusObjectPathVTable vtable = { NULL, handle, NULL, NULL, NULL, NULL };

int main(void) {
    DBusError err;
    dbus_error_init(&err);
    DBusConnection *conn = dbus_bus_get(DBUS_BUS_SYSTEM, &err);
    if (!conn) {
        fprintf(stderr, "kain-authd-dbus: bus: %s\n", err.message);
        return 1;
    }
    if (dbus_bus_request_name(conn, BUS_NAME, DBUS_NAME_FLAG_REPLACE_EXISTING, &err) < 0) {
        fprintf(stderr, "kain-authd-dbus: name: %s\n", err.message);
        return 1;
    }
    if (!dbus_connection_register_object_path(conn, "/dev/kain/Auth1", &vtable, NULL)) {
        fprintf(stderr, "kain-authd-dbus: register path failed\n");
        return 1;
    }
    printf("kain-authd-dbus: %s on /dev/kain/Auth1\n", BUS_NAME);
    fflush(stdout);
    while (dbus_connection_read_write_dispatch(conn, -1)) { }
    return 0;
}
