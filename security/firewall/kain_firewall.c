#define _GNU_SOURCE
#include <errno.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#define NFT_BIN "/usr/sbin/nft"
#define NFT_CONF "/etc/kain/firewall.nft"

static volatile sig_atomic_t g_running = 1;

static void handle_sig(int sig)
{
    (void)sig;
    g_running = 0;
}

static int run_nft(char *const argv[])
{
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return -1;
    }
    if (pid == 0) {
        execv(NFT_BIN, argv);
        perror("execv nft");
        _exit(127);
    }
    int status = 0;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return -1;
    }
    if (WIFEXITED(status)) {
        return WEXITSTATUS(status);
    }
    return -1;
}

static int cmd_apply(void)
{
    char *const argv[] = { NFT_BIN, "-f", NFT_CONF, NULL };
    int rc = run_nft(argv);
    if (rc == 0) {
        printf("[KAIN_FIREWALL] Loaded kernel nftables stealth ruleset (%s)\n", NFT_CONF);
        fflush(stdout);
    } else {
        fprintf(stderr, "[KAIN_FIREWALL] Failed to load %s (rc=%d)\n", NFT_CONF, rc);
    }
    return rc;
}

static int cmd_status(void)
{
    char *const argv[] = { NFT_BIN, "list", "table", "inet", "kain_shield", NULL };
    return run_nft(argv);
}

static int cmd_lock_dns(void)
{
    char *const argv_udp[] = {
        NFT_BIN, "add", "rule", "inet", "kain_shield", "output",
        "oifname", "!=", "lo", "udp", "dport", "53", "counter", "drop", NULL
    };
    char *const argv_tcp[] = {
        NFT_BIN, "add", "rule", "inet", "kain_shield", "output",
        "oifname", "!=", "lo", "tcp", "dport", "53", "counter", "drop", NULL
    };
    int rc = run_nft(argv_udp);
    if (rc == 0) {
        rc = run_nft(argv_tcp);
    }
    if (rc == 0) {
        printf("[KAIN_FIREWALL] Plain UDP/TCP port 53 egress blocked in kernel\n");
    }
    return rc;
}

static int cmd_block_uid(const char *uid)
{
    char *end = NULL;
    unsigned long val = strtoul(uid, &end, 10);
    if (!uid[0] || !end || *end != '\0' || val > 65534) {
        fprintf(stderr, "Invalid UID: %s\n", uid);
        return 1;
    }
    char *const argv[] = {
        NFT_BIN, "add", "rule", "inet", "kain_shield", "output",
        "meta", "skuid", (char *)uid, "counter", "drop", NULL
    };
    int rc = run_nft(argv);
    if (rc == 0) {
        printf("[KAIN_FIREWALL] Blocked egress for UID %s in inet kain_shield\n", uid);
    }
    return rc;
}

int main(int argc, char *argv[])
{
    const char *cmd = (argc > 1) ? argv[1] : "status";

    if (strcmp(cmd, "apply") == 0) {
        return cmd_apply();
    } else if (strcmp(cmd, "status") == 0) {
        return cmd_status();
    } else if (strcmp(cmd, "lock-dns") == 0) {
        return cmd_lock_dns();
    } else if (strcmp(cmd, "block-uid") == 0 && argc > 2) {
        return cmd_block_uid(argv[2]);
    } else if (strcmp(cmd, "--daemon") == 0 || strcmp(cmd, "daemon") == 0) {
        signal(SIGINT, handle_sig);
        signal(SIGTERM, handle_sig);
        int rc = cmd_apply();
        if (rc != 0) {
            return rc;
        }
        while (g_running) {
            sleep(30);
        }
        return 0;
    }

    fprintf(stderr, "Usage: %s <apply|status|lock-dns|block-uid <uid>|--daemon>\n", argv[0]);
    return 1;
}
