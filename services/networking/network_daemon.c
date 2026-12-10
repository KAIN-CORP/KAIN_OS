/*
 * kain-network — Real Linux /sys/class/net + getifaddrs() Network Daemon
 * Replaces hardcoded mock interfaces with kernel netlink/sysfs telemetry.
 */

#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <ifaddrs.h>
#include <netdb.h>
#include <net/if.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

static volatile sig_atomic_t g_running = 1;

static void handle_sig(int sig)
{
    (void)sig;
    g_running = 0;
}

static void read_sysfs_str(const char *path, char *out, size_t out_sz, const char *fallback)
{
    FILE *f = fopen(path, "r");
    if (!f) {
        snprintf(out, out_sz, "%s", fallback);
        return;
    }
    if (!fgets(out, (int)out_sz, f)) {
        snprintf(out, out_sz, "%s", fallback);
    } else {
        size_t len = strlen(out);
        while (len > 0 && (out[len - 1] == '\n' || out[len - 1] == '\r')) {
            out[--len] = '\0';
        }
    }
    fclose(f);
}

static void find_ip_for_iface(const struct ifaddrs *ifap, const char *ifname, char *ip_out, size_t ip_sz)
{
    snprintf(ip_out, ip_sz, "unassigned");
    for (const struct ifaddrs *ifa = ifap; ifa != NULL; ifa = ifa->ifa_next) {
        if (!ifa->ifa_addr || !ifa->ifa_name || strcmp(ifa->ifa_name, ifname) != 0) {
            continue;
        }
        int fam = ifa->ifa_addr->sa_family;
        if (fam == AF_INET) {
            char host[NI_MAXHOST];
            if (getnameinfo(ifa->ifa_addr, sizeof(struct sockaddr_in),
                            host, sizeof(host), NULL, 0, NI_NUMERICHOST) == 0) {
                snprintf(ip_out, ip_sz, "%s", host);
                return;
            }
        }
    }
}

static void bring_up_wired_ifaces(void)
{
    DIR *dir = opendir("/sys/class/net");
    if (!dir) {
        return;
    }
    struct dirent *ent;
    while ((ent = readdir(dir)) != NULL) {
        if (ent->d_name[0] == '.' || strcmp(ent->d_name, "lo") == 0) {
            continue;
        }
        if (strncmp(ent->d_name, "eth", 3) != 0 && strncmp(ent->d_name, "en", 2) != 0) {
            continue;
        }
        char state_path[300];
        char operstate[32];
        snprintf(state_path, sizeof(state_path), "/sys/class/net/%s/operstate", ent->d_name);
        read_sysfs_str(state_path, operstate, sizeof(operstate), "unknown");
        if (strcmp(operstate, "up") != 0) {
            char cmd[512];
            snprintf(cmd, sizeof(cmd), "/sbin/ip link set %.64s up >/dev/null 2>&1 || true", ent->d_name);
            int rc1 = system(cmd);
            (void)rc1;
            snprintf(cmd, sizeof(cmd), "/sbin/udhcpc -i %.64s -n -q -t 3 >/dev/null 2>&1 || true", ent->d_name);
            int rc2 = system(cmd);
            (void)rc2;
        }
    }
    closedir(dir);
}

static int scan_kernel_interfaces(void)
{
    DIR *dir = opendir("/sys/class/net");
    if (!dir) {
        perror("[KAIN_NETWORK] opendir(/sys/class/net)");
        return 1;
    }

    struct ifaddrs *ifap = NULL;
    getifaddrs(&ifap);

    printf("[KAIN_NETWORK] Kernel network interfaces (/sys/class/net + getifaddrs):\n");
    struct dirent *ent;
    int count = 0;
    while ((ent = readdir(dir)) != NULL) {
        if (ent->d_name[0] == '.') {
            continue;
        }
        char state_path[300], addr_path[300], wifi_path[300];
        char operstate[32], mac[32], ip[64];
        struct stat st;

        snprintf(state_path, sizeof(state_path), "/sys/class/net/%s/operstate", ent->d_name);
        snprintf(addr_path, sizeof(addr_path), "/sys/class/net/%s/address", ent->d_name);
        snprintf(wifi_path, sizeof(wifi_path), "/sys/class/net/%s/wireless", ent->d_name);

        read_sysfs_str(state_path, operstate, sizeof(operstate), "unknown");
        read_sysfs_str(addr_path, mac, sizeof(mac), "00:00:00:00:00:00");
        bool is_wifi = (stat(wifi_path, &st) == 0);
        find_ip_for_iface(ifap, ent->d_name, ip, sizeof(ip));

        printf("  - %-8s type=%-5s state=%-7s mac=%-17s ip=%s\n",
               ent->d_name, is_wifi ? "wifi" : (strcmp(ent->d_name, "lo") == 0 ? "loop" : "wired"),
               operstate, mac, ip);
        count++;
    }
    fflush(stdout);

    if (ifap) {
        freeifaddrs(ifap);
    }
    closedir(dir);
    return (count > 0) ? 0 : 1;
}

int main(int argc, char *argv[])
{
    bool daemon_mode = true;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--once") == 0 || strcmp(argv[i], "status") == 0) {
            daemon_mode = false;
        }
    }

    if (!daemon_mode) {
        return scan_kernel_interfaces();
    }

    signal(SIGINT, handle_sig);
    signal(SIGTERM, handle_sig);
    printf("[KAIN_NETWORK] Starting real kernel netlink/sysfs network daemon...\n");
    fflush(stdout);

    bring_up_wired_ifaces();
    scan_kernel_interfaces();

    while (g_running) {
        sleep(30);
    }
    return 0;
}
