#define _GNU_SOURCE
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int read_first_line(const char *path, char *buf, size_t sz)
{
    FILE *f = fopen(path, "r");
    if (!f) {
        return -1;
    }
    if (!fgets(buf, (int)sz, f)) {
        fclose(f);
        return -1;
    }
    fclose(f);
    size_t n = strlen(buf);
    while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\r')) {
        buf[--n] = '\0';
    }
    return 0;
}

int main(void)
{
    char buf[512];
    int failures = 0;

    printf("==============================================\n");
    printf("  KAIN_OS Runtime Boot & Security Verifier\n");
    printf("==============================================\n");

    /* 1. Kernel cmdline */
    if (read_first_line("/proc/cmdline", buf, sizeof(buf)) == 0) {
        printf("[PASS] /proc/cmdline: %s\n", buf);
    } else {
        printf("[FAIL] Cannot read /proc/cmdline\n");
        failures++;
    }

    /* 2. Active LSMs */
    if (read_first_line("/sys/kernel/security/lsm", buf, sizeof(buf)) == 0) {
        bool has_landlock = (strstr(buf, "landlock") != NULL);
        printf("[%s] Kernel LSMs: %s\n", has_landlock ? "PASS" : "FAIL", buf);
        if (!has_landlock) failures++;
    } else {
        printf("[FAIL] /sys/kernel/security/lsm unavailable\n");
        failures++;
    }

    /* 3. PID 1 check */
    char init_target[256] = {0};
    ssize_t rl = readlink("/sbin/init", init_target, sizeof(init_target) - 1);
    if (rl > 0 && strstr(init_target, "kain-init") != NULL) {
        printf("[PASS] PID 1 /sbin/init -> %s\n", init_target);
    } else {
        printf("[FAIL] /sbin/init target unexpected (%s)\n", rl > 0 ? init_target : "unreadable");
        failures++;
    }

    /* 4. nftables kain_shield check */
    int nft_rc = system("/usr/sbin/nft list table inet kain_shield >/dev/null 2>&1");
    if (nft_rc == 0) {
        printf("[PASS] Kernel netfilter table 'inet kain_shield' active\n");
    } else {
        printf("[FAIL] Kernel netfilter table 'inet kain_shield' inactive (rc=%d)\n", nft_rc);
        failures++;
    }

    /* 5. Hardware RoT / Secure Boot honest probe */
    struct stat st;
    if (stat("/dev/tpmrm0", &st) == 0 && stat("/sys/firmware/efi/efivars", &st) == 0) {
        printf("[PASS] Hardware TPM2 (/dev/tpmrm0) + EFI vars present\n");
    } else {
        printf("[WARN] No hardware TPM2/UEFI efivars (QEMU virtio dev mode — UNVERIFIED-ON-HARDWARE)\n");
    }

    return failures == 0 ? 0 : 1;
}
