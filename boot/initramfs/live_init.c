/*
 * live_init.c — KAIN_OS Minimal Live USB / ISO Initramfs PID 1
 *
 * Locates either:
 *   1. An ext4 partition with filesystem label "KAIN_LIVE_ROOT" (GPT USB stick / disk), OR
 *   2. An ISO9660 volume containing /live/rootfs.squashfs (hybrid live ISO)
 * Mounts it read-only under /mnt/ro, layers a writable RAM tmpfs via overlayfs at /newroot,
 * never touches internal disks, and switch_roots cleanly into /sbin/kain-init.
 *
 * SPDX-License-Identifier: MIT
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#ifndef LOOP_SET_FD
#define LOOP_SET_FD        0x4C00
#define LOOP_SET_STATUS64  0x4C04
#define LOOP_CTL_GET_FREE  0x4C82
#define LO_NAME_SIZE       64
#define LO_KEY_SIZE        32
#define LO_FLAGS_READ_ONLY 1
struct loop_info64 {
    uint64_t lo_device;
    uint64_t lo_inode;
    uint64_t lo_rdevice;
    uint64_t lo_offset;
    uint64_t lo_sizelimit;
    uint32_t lo_number;
    uint32_t lo_encrypt_type;
    uint32_t lo_encrypt_key_size;
    uint32_t lo_flags;
    uint8_t  lo_file_name[LO_NAME_SIZE];
    uint8_t  lo_crypt_name[LO_NAME_SIZE];
    uint8_t  lo_encrypt_key[LO_KEY_SIZE];
    uint64_t lo_init[2];
};
#endif

static void log_msg(const char *msg) {
    fprintf(stderr, "[KAIN-LIVE-INIT] %s\n", msg);
    fflush(stderr);
}

static uint16_t read_le16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static int probe_ext4_label(const char *dev, const char *target_label) {
    int fd = open(dev, O_RDONLY);
    if (fd < 0) return 0;
    uint8_t sb[256];
    if (lseek(fd, 1024, SEEK_SET) != 1024 || read(fd, sb, sizeof(sb)) != (ssize_t)sizeof(sb)) {
        close(fd);
        return 0;
    }
    close(fd);
    uint16_t magic = read_le16(sb + 0x38);
    if (magic != 0xEF53) return 0;
    char label[17];
    memcpy(label, sb + 0x78, 16);
    label[16] = '\0';
    return strcmp(label, target_label) == 0;
}

static int probe_fat32_label(const char *dev, const char *target_label) {
    int fd = open(dev, O_RDONLY);
    if (fd < 0) return 0;
    uint8_t bs[512];
    if (read(fd, bs, sizeof(bs)) != (ssize_t)sizeof(bs)) {
        close(fd);
        return 0;
    }
    close(fd);
    if (bs[510] != 0x55 || bs[511] != 0xAA) return 0;
    char label[12];
    memcpy(label, bs + 0x47, 11);
    label[11] = '\0';
    for (int i = 10; i >= 0 && label[i] == ' '; i--) label[i] = '\0';
    return strcmp(label, target_label) == 0;
}

static char g_efi_dev[300] = "";
static int g_persistent_ab = 0;

static const char *requested_slot(void) {
    static char slot_buf[8] = "";
    int fd = open("/proc/cmdline", O_RDONLY);
    if (fd < 0) return "";
    char cmd[1024];
    ssize_t n = read(fd, cmd, sizeof(cmd) - 1);
    close(fd);
    if (n <= 0) return "";
    cmd[n] = '\0';
    char *p = strstr(cmd, "kain.slot=");
    if (p) {
        if (p[10] == 'b') { snprintf(slot_buf, sizeof(slot_buf), "b"); return slot_buf; }
        if (p[10] == 'a') { snprintf(slot_buf, sizeof(slot_buf), "a"); return slot_buf; }
    }
    return "";
}

static int probe_iso9660(const char *dev) {
    int fd = open(dev, O_RDONLY);
    if (fd < 0) return 0;
    uint8_t pvd[8];
    if (lseek(fd, 32768, SEEK_SET) != 32768 || read(fd, pvd, sizeof(pvd)) != (ssize_t)sizeof(pvd)) {
        close(fd);
        return 0;
    }
    close(fd);
    return pvd[0] == 1 && memcmp(pvd + 1, "CD001", 5) == 0;
}

static int attach_loop(const char *file_path, char *loop_dev_out, size_t out_sz) {
    int ctl = open("/dev/loop-control", O_RDWR);
    int devnum = -1;
    if (ctl >= 0) {
        devnum = ioctl(ctl, LOOP_CTL_GET_FREE);
        close(ctl);
    }
    if (devnum < 0) devnum = 0;
    snprintf(loop_dev_out, out_sz, "/dev/loop%d", devnum);

    int lfd = open(loop_dev_out, O_RDWR);
    if (lfd < 0) {
        lfd = open(loop_dev_out, O_RDONLY);
        if (lfd < 0) return -1;
    }
    int ffd = open(file_path, O_RDONLY);
    if (ffd < 0) {
        close(lfd);
        return -1;
    }
    if (ioctl(lfd, LOOP_SET_FD, ffd) < 0) {
        close(ffd);
        close(lfd);
        return -1;
    }
    struct loop_info64 li;
    memset(&li, 0, sizeof(li));
    li.lo_flags = LO_FLAGS_READ_ONLY;
    strncpy((char *)li.lo_file_name, file_path, LO_NAME_SIZE - 1);
    ioctl(lfd, LOOP_SET_STATUS64, &li);
    close(ffd);
    close(lfd);
    return 0;
}

static int should_skip_block(const char *name) {
    return strncmp(name, "loop", 4) == 0 ||
           strncmp(name, "ram", 3) == 0 ||
           strncmp(name, "zram", 4) == 0;
}

static int try_mount_live_candidate(const char *devpath) {
    const char *slot = requested_slot();
    if (probe_fat32_label(devpath, "KAIN_EFI") && g_efi_dev[0] == '\0') {
        snprintf(g_efi_dev, sizeof(g_efi_dev), "%s", devpath);
    }
    if (strcmp(slot, "b") == 0 && probe_ext4_label(devpath, "KAIN_ROOT_B")) {
        if (mount(devpath, "/newroot", "ext4", 0, NULL) == 0) {
            g_persistent_ab = 1;
            fprintf(stderr, "[KAIN-LIVE-INIT] Mounted installed A/B KAIN_ROOT_B from %s\n", devpath);
            return 1;
        }
    }
    if (strcmp(slot, "a") == 0 && probe_ext4_label(devpath, "KAIN_ROOT_A")) {
        if (mount(devpath, "/newroot", "ext4", 0, NULL) == 0) {
            g_persistent_ab = 1;
            fprintf(stderr, "[KAIN-LIVE-INIT] Mounted installed A/B KAIN_ROOT_A from %s\n", devpath);
            return 1;
        }
    }
    if (probe_ext4_label(devpath, "KAIN_LIVE_ROOT")) {
        if (mount(devpath, "/mnt/ro", "ext4", MS_RDONLY, NULL) == 0) {
            fprintf(stderr, "[KAIN-LIVE-INIT] Mounted ext4 KAIN_LIVE_ROOT from %s\n", devpath);
            return 1;
        }
    }
    if (probe_ext4_label(devpath, "KAIN_ROOT_A")) {
        if (mount(devpath, "/newroot", "ext4", 0, NULL) == 0) {
            g_persistent_ab = 1;
            fprintf(stderr, "[KAIN-LIVE-INIT] Mounted installed A/B KAIN_ROOT_A fallback from %s\n", devpath);
            return 1;
        }
    }
    if (probe_iso9660(devpath)) {
        if (mount(devpath, "/mnt/iso", "iso9660", MS_RDONLY, NULL) == 0) {
            if (access("/mnt/iso/live/rootfs.squashfs", R_OK) == 0) {
                char loopdev[64];
                if (attach_loop("/mnt/iso/live/rootfs.squashfs", loopdev, sizeof(loopdev)) == 0 &&
                    mount(loopdev, "/mnt/ro", "squashfs", MS_RDONLY, NULL) == 0) {
                    fprintf(stderr, "[KAIN-LIVE-INIT] Mounted squashfs live root from ISO %s (%s)\n", devpath, loopdev);
                    return 1;
                }
            }
            umount("/mnt/iso");
        }
    }
    return 0;
}

static int scan_and_mount_root(void) {
    DIR *sb = opendir("/sys/block");
    if (!sb) return 0;
    struct dirent *b;
    while ((b = readdir(sb)) != NULL) {
        if (b->d_name[0] == '.' || should_skip_block(b->d_name)) continue;

        /* Check partitions first (e.g. /sys/block/sda/sda2, nvme0n1/nvme0n1p2) */
        char sys_dev_dir[300];
        snprintf(sys_dev_dir, sizeof(sys_dev_dir), "/sys/block/%s", b->d_name);
        DIR *pd = opendir(sys_dev_dir);
        if (pd) {
            struct dirent *p;
            while ((p = readdir(pd)) != NULL) {
                if (p->d_name[0] == '.') continue;
                size_t blen = strlen(b->d_name);
                if (strncmp(p->d_name, b->d_name, blen) != 0) continue;
                char ppath[560];
                snprintf(ppath, sizeof(ppath), "/sys/block/%s/%s/partition", b->d_name, p->d_name);
                if (access(ppath, F_OK) != 0) continue;
                char devnode[300];
                snprintf(devnode, sizeof(devnode), "/dev/%s", p->d_name);
                if (try_mount_live_candidate(devnode)) {
                    closedir(pd);
                    closedir(sb);
                    return 1;
                }
            }
            closedir(pd);
        }

        /* Check whole block device (CD-ROM /dev/sr0 or ISO written raw to USB) */
        char devnode[300];
        snprintf(devnode, sizeof(devnode), "/dev/%s", b->d_name);
        if (try_mount_live_candidate(devnode)) {
            closedir(sb);
            return 1;
        }
    }
    closedir(sb);
    return 0;
}

static void delete_initramfs_dir(const char *path, dev_t root_dev) {
    DIR *d = opendir(path);
    if (!d) return;
    struct dirent *ent;
    while ((ent = readdir(d)) != NULL) {
        if (strcmp(ent->d_name, ".") == 0 || strcmp(ent->d_name, "..") == 0) continue;
        char full[512];
        if (strcmp(path, "/") == 0) {
            if (strcmp(ent->d_name, "newroot") == 0) continue;
            snprintf(full, sizeof(full), "/%s", ent->d_name);
        } else {
            snprintf(full, sizeof(full), "%s/%s", path, ent->d_name);
        }
        struct stat st;
        if (lstat(full, &st) != 0) continue;
        if (st.st_dev != root_dev) continue;
        if (S_ISDIR(st.st_mode)) {
            delete_initramfs_dir(full, root_dev);
            rmdir(full);
        } else {
            unlink(full);
        }
    }
    closedir(d);
}

int main(int argc, char **argv) {
    (void)argc;
    log_msg("Starting KAIN_OS Live USB/ISO initramfs...");

    mkdir("/proc", 0755);
    mkdir("/sys", 0755);
    mkdir("/dev", 0755);
    mkdir("/mnt", 0755);
    mkdir("/mnt/ro", 0755);
    mkdir("/mnt/rw", 0755);
    mkdir("/mnt/iso", 0755);
    mkdir("/newroot", 0755);

    mount("proc", "/proc", "proc", MS_NOEXEC | MS_NOSUID | MS_NODEV, NULL);
    mount("sysfs", "/sys", "sysfs", MS_NOEXEC | MS_NOSUID | MS_NODEV, NULL);
    mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, NULL);

    int mounted = 0;
    for (int i = 0; i < 150; i++) {
        if (scan_and_mount_root()) {
            mounted = 1;
            break;
        }
        usleep(100000);
    }

    if (!mounted) {
        log_msg("ERROR: Could not find KAIN_LIVE_ROOT ext4 or live/rootfs.squashfs after 15s!");
        DIR *sb = opendir("/sys/block");
        if (sb) {
            struct dirent *b;
            while ((b = readdir(sb)) != NULL) {
                if (b->d_name[0] != '.') fprintf(stderr, "  block: %s\n", b->d_name);
            }
            closedir(sb);
        }
        for (;;) sleep(60);
    }

    if (!g_persistent_ab) {
        if (mount("tmpfs", "/mnt/rw", "tmpfs", MS_NOATIME, "size=75%,mode=0755") != 0) {
            fprintf(stderr, "[KAIN-LIVE-INIT] tmpfs mount failed: %s\n", strerror(errno));
            for (;;) sleep(60);
        }
        mkdir("/mnt/rw/upper", 0755);
        mkdir("/mnt/rw/work", 0755);

        if (mount("overlay", "/newroot", "overlay", 0,
                  "lowerdir=/mnt/ro,upperdir=/mnt/rw/upper,workdir=/mnt/rw/work") != 0) {
            fprintf(stderr, "[KAIN-LIVE-INIT] overlayfs mount failed: %s\n", strerror(errno));
            for (;;) sleep(60);
        }
        log_msg("OverlayFS mounted on /newroot (internal disks untouched). Switching root...");
    } else {
        log_msg("Installed A/B ext4 root mounted read-write on /newroot. Switching root...");
    }

    if (g_efi_dev[0] != '\0') {
        mkdir("/newroot/mnt", 0755);
        mkdir("/newroot/mnt/live_efi", 0755);
        mount(g_efi_dev, "/newroot/mnt/live_efi", "vfat", g_persistent_ab ? 0 : MS_RDONLY, NULL);
        if (g_persistent_ab) {
            mkdir("/newroot/boot", 0755);
            mkdir("/newroot/boot/efi", 0755);
            mount(g_efi_dev, "/newroot/boot/efi", "vfat", 0, NULL);
        }
    }

    mkdir("/newroot/dev", 0755);
    mkdir("/newroot/proc", 0755);
    mkdir("/newroot/sys", 0755);
    mount("/dev", "/newroot/dev", NULL, MS_MOVE, NULL);
    mount("/proc", "/newroot/proc", NULL, MS_MOVE, NULL);
    mount("/sys", "/newroot/sys", NULL, MS_MOVE, NULL);

    struct stat root_st;
    if (stat("/", &root_st) == 0) {
        delete_initramfs_dir("/", root_st.st_dev);
    }

    if (chdir("/newroot") != 0 ||
        mount("/newroot", "/", NULL, MS_MOVE, NULL) != 0 ||
        chroot(".") != 0 ||
        chdir("/") != 0) {
        fprintf(stderr, "[KAIN-LIVE-INIT] switch_root failed: %s\n", strerror(errno));
        for (;;) sleep(60);
    }

    const char *init_bin = (access("/sbin/kain-init", X_OK) == 0) ? "/sbin/kain-init" : "/sbin/init";
    char *const init_argv[] = {(char *)init_bin, NULL};
    (void)argv;
    execv(init_bin, init_argv);
    fprintf(stderr, "[KAIN-LIVE-INIT] execv(%s) failed: %s\n", init_bin, strerror(errno));
    for (;;) sleep(60);
    return 1;
}
