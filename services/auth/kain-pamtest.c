/* kain-pamtest — non-interactive PAM check used by the in-VM auth test.
 * Usage: kain-pamtest <service> <user> <secret>
 * Exit 0 only when pam_authenticate returns PAM_SUCCESS.
 */
#include <security/pam_appl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char *g_secret;

static int converse(int n, const struct pam_message **msg,
                    struct pam_response **resp, void *data) {
    (void)data;
    struct pam_response *out = calloc((size_t)n, sizeof(*out));
    if (!out) return PAM_BUF_ERR;
    for (int i = 0; i < n; i++) {
        if (msg[i]->msg_style == PAM_PROMPT_ECHO_OFF ||
            msg[i]->msg_style == PAM_PROMPT_ECHO_ON) {
            out[i].resp = strdup(g_secret ? g_secret : "");
            if (!out[i].resp) { free(out); return PAM_BUF_ERR; }
        }
    }
    *resp = out;
    return PAM_SUCCESS;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: %s <service> <user> <secret>\n", argv[0]);
        return 2;
    }
    g_secret = argv[3];
    struct pam_conv conv = { converse, NULL };
    pam_handle_t *pamh = NULL;
    int rc = pam_start(argv[1], argv[2], &conv, &pamh);
    if (rc != PAM_SUCCESS) {
        printf("KAIN-PAM START_FAIL %s\n", pam_strerror(pamh, rc));
        return 2;
    }
    rc = pam_authenticate(pamh, 0);
    printf("KAIN-PAM service=%s user=%s result=%s (%d)\n",
           argv[1], argv[2], rc == PAM_SUCCESS ? "ACCEPT" : "REFUSE", rc);
    pam_end(pamh, rc);
    return rc == PAM_SUCCESS ? 0 : 1;
}
