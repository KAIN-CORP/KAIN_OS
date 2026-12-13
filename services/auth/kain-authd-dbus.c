/* kain-authd-dbus — thin D-Bus front end for kain-authd.
 *
 * Owns dev.kain.Auth1 on the system bus and forwards calls to the local
 * AF_UNIX JSON socket. Kept small on purpose: policy stays in kain_authd.py.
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

static int ask(const char *json, char *out, size_t outlen) {
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    struct sockaddr_un addr = {0};
    addr.sun_family = AF_UNIX;
    strncpy(addr.sun_path, SOCKET_PATH, sizeof(addr.sun_path) - 1);
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) { close(fd); return -1; }
    if (write(fd, json, strlen(json)) < 0) { close(fd); return -1; }
    ssize_t n = read(fd, out, outlen - 1);
    close(fd);
    if (n <= 0) return -1;
    out[n] = 0;
    return 0;
}

static int ok_and(const char *resp, const char *field) {
    if (!strstr(resp, "\"ok\": true")) return 0;
    if (field && !strstr(resp, field)) return 0;
    return 1;
}

static DBusHandlerResult handle(DBusConnection *conn, DBusMessage *msg, void *data) {
    (void)data;
    const char *member = dbus_message_get_member(msg);
    if (!member) return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;

    char json[1024] = {0};
    char resp[8192] = {0};
    const char *pin = "";
    const char *finger = "right_index";

    if (!strcmp(member, "Unlock")) {
        if (!dbus_message_get_args(msg, NULL, DBUS_TYPE_STRING, &pin, DBUS_TYPE_INVALID))
            return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"authenticate\",\"args\":{\"user\":\"kain\",\"secret\":\"%s\"}}\n", pin);
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        DBusMessage *reply = dbus_message_new_method_return(msg);
        dbus_bool_t value = ok ? TRUE : FALSE;
        dbus_message_append_args(reply, DBUS_TYPE_BOOLEAN, &value, DBUS_TYPE_INVALID);
        dbus_connection_send(conn, reply, NULL);
        dbus_message_unref(reply);
        return DBUS_HANDLER_RESULT_HANDLED;
    }

    if (!strcmp(member, "VerifyFinger")) {
        dbus_message_get_args(msg, NULL, DBUS_TYPE_STRING, &finger, DBUS_TYPE_INVALID);
        snprintf(json, sizeof(json),
                 "{\"cmd\":\"verify_finger\",\"args\":{\"user\":\"kain\",\"finger_id\":\"%s\"}}\n", finger);
        int ok = ask(json, resp, sizeof(resp)) == 0 && ok_and(resp, NULL);
        DBusMessage *reply = dbus_message_new_method_return(msg);
        dbus_bool_t value = ok ? TRUE : FALSE;
        dbus_message_append_args(reply, DBUS_TYPE_BOOLEAN, &value, DBUS_TYPE_INVALID);
        dbus_connection_send(conn, reply, NULL);
        dbus_message_unref(reply);
        return DBUS_HANDLER_RESULT_HANDLED;
    }

    if (!strcmp(member, "Status")) {
        snprintf(json, sizeof(json), "{\"cmd\":\"status\",\"args\":{\"user\":\"kain\"}}\n");
        int ok = ask(json, resp, sizeof(resp)) == 0;
        DBusMessage *reply = dbus_message_new_method_return(msg);
        const char *text = ok ? resp : "{\"ok\":false,\"error\":\"service unavailable\"}";
        dbus_message_append_args(reply, DBUS_TYPE_STRING, &text, DBUS_TYPE_INVALID);
        dbus_connection_send(conn, reply, NULL);
        dbus_message_unref(reply);
        return DBUS_HANDLER_RESULT_HANDLED;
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
