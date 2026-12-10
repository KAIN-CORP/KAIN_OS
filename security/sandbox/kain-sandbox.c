/*
 * kain-sandbox — App sandbox enforcement for KAIN_OS
 *
 * Enforces real Linux kernel isolation per launched process:
 *   - Mount, PID, UTS, and optional Network namespaces (unshare + fork)
 *   - NoNewPrivs (PR_SET_NO_NEW_PRIVS)
 *   - Capability dropping (bounding set + capset empty sets)
 *   - Landlock LSM path-based mandatory filesystem access control
 *   - Seccomp-BPF syscall restriction via libseccomp (arch-portable)
 *
 * Usage: kain-sandbox --app-id <id> [--no-network] [--no-storage] [--gpu] -- <binary> [args...]
 *
 * SPDX-License-Identifier: MIT
 */

#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/capability.h>
#include <linux/securebits.h>
#include <sched.h>
#include <seccomp.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#if defined(__has_include) && __has_include(<linux/landlock.h>)
#include <linux/landlock.h>
#else
/* Portable Linux 5.13+ Landlock UAPI definitions (identical syscall numbers 444/445/446 on x86_64 & aarch64) */
#ifndef SYS_landlock_create_ruleset
#define SYS_landlock_create_ruleset 444
#endif
#ifndef SYS_landlock_add_rule
#define SYS_landlock_add_rule 445
#endif
#ifndef SYS_landlock_restrict_self
#define SYS_landlock_restrict_self 446
#endif
#define LANDLOCK_CREATE_RULESET_VERSION (1U << 0)
enum landlock_rule_type {
    LANDLOCK_RULE_PATH_BENEATH = 1,
};
struct landlock_ruleset_attr {
    uint64_t handled_access_fs;
};
struct landlock_path_beneath_attr {
    uint64_t allowed_access;
    int32_t parent_fd;
} __attribute__((packed));
#define LANDLOCK_ACCESS_FS_EXECUTE    (1ULL << 0)
#define LANDLOCK_ACCESS_FS_WRITE_FILE (1ULL << 1)
#define LANDLOCK_ACCESS_FS_READ_FILE  (1ULL << 2)
#define LANDLOCK_ACCESS_FS_READ_DIR   (1ULL << 3)
#define LANDLOCK_ACCESS_FS_REMOVE_DIR (1ULL << 4)
#define LANDLOCK_ACCESS_FS_REMOVE_FILE (1ULL << 5)
#define LANDLOCK_ACCESS_FS_MAKE_CHAR  (1ULL << 6)
#define LANDLOCK_ACCESS_FS_MAKE_DIR   (1ULL << 7)
#define LANDLOCK_ACCESS_FS_MAKE_REG   (1ULL << 8)
#define LANDLOCK_ACCESS_FS_MAKE_SOCK  (1ULL << 9)
#define LANDLOCK_ACCESS_FS_MAKE_FIFO  (1ULL << 10)
#define LANDLOCK_ACCESS_FS_MAKE_BLOCK (1ULL << 11)
#define LANDLOCK_ACCESS_FS_MAKE_SYM   (1ULL << 12)
#endif

#define SANDBOX_VERSION "0.2.0"

#ifndef LANDLOCK_ACCESS_FS_REFER
#define LANDLOCK_ACCESS_FS_REFER (1ULL << 13)
#endif
#ifndef LANDLOCK_ACCESS_FS_TRUNCATE
#define LANDLOCK_ACCESS_FS_TRUNCATE (1ULL << 14)
#endif

static void sandbox_log(const char *level, const char *fmt, ...)
{
    va_list ap;
    fprintf(stderr, "[kain-sandbox][%s] ", level);
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fprintf(stderr, "\n");
}

#define LOG_INFO(...)  sandbox_log("INFO",  __VA_ARGS__)
#define LOG_ERROR(...) sandbox_log("ERROR", __VA_ARGS__)
#define LOG_DEBUG(...) sandbox_log("DEBUG", __VA_ARGS__)

/* Clear bounding set and active effective/permitted/inheritable capability sets */
static int drop_all_capabilities(void)
{
    for (int cap = 0; cap <= 40; cap++) {
        if (prctl(PR_CAPBSET_DROP, cap, 0, 0, 0) < 0 && errno != EINVAL) {
            LOG_ERROR("PR_CAPBSET_DROP(%d) failed: %s", cap, strerror(errno));
            return -1;
        }
    }

    struct __user_cap_header_struct hdr = {
        .version = _LINUX_CAPABILITY_VERSION_3,
        .pid = 0,
    };
    struct __user_cap_data_struct data[2];
    memset(data, 0, sizeof(data));
    if (syscall(SYS_capset, &hdr, data) < 0) {
        LOG_ERROR("capset(0) failed: %s", strerror(errno));
        return -1;
    }

    LOG_INFO("All capabilities dropped (CapBnd=0, CapEff=0, CapPrm=0)");
    return 0;
}

static int set_no_new_privs(void)
{
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) < 0) {
        LOG_ERROR("Failed to set no_new_privs: %s", strerror(errno));
        return -1;
    }
    LOG_INFO("no_new_privs set");
    return 0;
}

/* Arch-portable Seccomp-BPF filter blocking kernel-escape, mount, and debug syscalls */
static int install_seccomp_filter(void)
{
    scmp_filter_ctx ctx = seccomp_init(SCMP_ACT_ALLOW);
    if (!ctx) {
        LOG_ERROR("seccomp_init failed");
        return -1;
    }

    static const int blocked_syscalls[] = {
        SCMP_SYS(ptrace),
        SCMP_SYS(process_vm_readv),
        SCMP_SYS(process_vm_writev),
        SCMP_SYS(bpf),
        SCMP_SYS(kexec_load),
        SCMP_SYS(kexec_file_load),
        SCMP_SYS(init_module),
        SCMP_SYS(finit_module),
        SCMP_SYS(delete_module),
        SCMP_SYS(mount),
        SCMP_SYS(umount2),
        SCMP_SYS(chroot),
        SCMP_SYS(pivot_root),
        SCMP_SYS(reboot),
        SCMP_SYS(swapon),
        SCMP_SYS(swapoff),
        SCMP_SYS(perf_event_open),
        SCMP_SYS(settimeofday),
        SCMP_SYS(clock_settime),
        SCMP_SYS(open_by_handle_at),
        SCMP_SYS(userfaultfd),
        SCMP_SYS(keyctl),
        SCMP_SYS(add_key),
        SCMP_SYS(request_key),
    };

    size_t count = sizeof(blocked_syscalls) / sizeof(blocked_syscalls[0]);
    for (size_t i = 0; i < count; i++) {
        if (seccomp_rule_add(ctx, SCMP_ACT_ERRNO(EPERM), blocked_syscalls[i], 0) < 0) {
            LOG_ERROR("seccomp_rule_add failed for index %zu", i);
            seccomp_release(ctx);
            return -1;
        }
    }

    if (seccomp_load(ctx) < 0) {
        LOG_ERROR("seccomp_load failed: %s", strerror(errno));
        seccomp_release(ctx);
        return -1;
    }

    seccomp_release(ctx);
    LOG_INFO("Seccomp BPF filter loaded (%zu dangerous syscalls blocked with EPERM)", count);
    return 0;
}

static uint64_t landlock_handled_mask(int abi)
{
    uint64_t mask =
        LANDLOCK_ACCESS_FS_EXECUTE |
        LANDLOCK_ACCESS_FS_WRITE_FILE |
        LANDLOCK_ACCESS_FS_READ_FILE |
        LANDLOCK_ACCESS_FS_READ_DIR |
        LANDLOCK_ACCESS_FS_REMOVE_DIR |
        LANDLOCK_ACCESS_FS_REMOVE_FILE |
        LANDLOCK_ACCESS_FS_MAKE_CHAR |
        LANDLOCK_ACCESS_FS_MAKE_DIR |
        LANDLOCK_ACCESS_FS_MAKE_REG |
        LANDLOCK_ACCESS_FS_MAKE_SOCK |
        LANDLOCK_ACCESS_FS_MAKE_FIFO |
        LANDLOCK_ACCESS_FS_MAKE_BLOCK |
        LANDLOCK_ACCESS_FS_MAKE_SYM;

    if (abi >= 2) {
        mask |= LANDLOCK_ACCESS_FS_REFER;
    }
    if (abi >= 3) {
        mask |= LANDLOCK_ACCESS_FS_TRUNCATE;
    }
    return mask;
}

static int apply_landlock(const char *app_id, bool has_storage, bool has_gpu)
{
    int abi = syscall(SYS_landlock_create_ruleset, NULL, 0,
                      LANDLOCK_CREATE_RULESET_VERSION);
    if (abi < 0) {
        LOG_ERROR("Landlock unavailable (errno=%d: %s)", errno, strerror(errno));
        return -1;
    }
    LOG_INFO("Landlock ABI version: %d", abi);

    uint64_t handled = landlock_handled_mask(abi);
    struct landlock_ruleset_attr rs_attr = {
        .handled_access_fs = handled,
    };

    int ruleset_fd = syscall(SYS_landlock_create_ruleset,
                             &rs_attr, sizeof(rs_attr), 0);
    if (ruleset_fd < 0) {
        LOG_ERROR("landlock_create_ruleset failed: %s", strerror(errno));
        return -1;
    }

    #define ADD_PATH_RULE(path, access_mask) do { \
        int pfd = open((path), O_PATH | O_CLOEXEC); \
        if (pfd < 0) { \
            LOG_DEBUG("Skipping absent path: %s", (path)); \
        } else { \
            uint64_t eff = (access_mask) & handled; \
            struct landlock_path_beneath_attr pa = { \
                .allowed_access = eff, \
                .parent_fd = pfd, \
            }; \
            if (syscall(SYS_landlock_add_rule, ruleset_fd, \
                        LANDLOCK_RULE_PATH_BENEATH, &pa, 0) < 0) { \
                LOG_ERROR("landlock_add_rule(%s): %s", (path), strerror(errno)); \
            } \
            close(pfd); \
        } \
    } while (0)

    const uint64_t ro_dir =
        LANDLOCK_ACCESS_FS_READ_FILE |
        LANDLOCK_ACCESS_FS_READ_DIR |
        LANDLOCK_ACCESS_FS_EXECUTE;
    const uint64_t ro_file =
        LANDLOCK_ACCESS_FS_READ_FILE |
        LANDLOCK_ACCESS_FS_EXECUTE;
    const uint64_t rw_dir =
        ro_dir |
        LANDLOCK_ACCESS_FS_WRITE_FILE |
        LANDLOCK_ACCESS_FS_MAKE_REG |
        LANDLOCK_ACCESS_FS_MAKE_DIR |
        LANDLOCK_ACCESS_FS_MAKE_SOCK |
        LANDLOCK_ACCESS_FS_MAKE_FIFO |
        LANDLOCK_ACCESS_FS_MAKE_SYM |
        LANDLOCK_ACCESS_FS_REMOVE_FILE |
        LANDLOCK_ACCESS_FS_REMOVE_DIR |
        LANDLOCK_ACCESS_FS_TRUNCATE;
    const uint64_t rw_file =
        LANDLOCK_ACCESS_FS_READ_FILE |
        LANDLOCK_ACCESS_FS_WRITE_FILE |
        LANDLOCK_ACCESS_FS_TRUNCATE;

    /* System binaries and libraries (read-only) */
    ADD_PATH_RULE("/bin",   ro_dir);
    ADD_PATH_RULE("/usr",   ro_dir);
    ADD_PATH_RULE("/lib",   ro_dir);
    ADD_PATH_RULE("/lib64", ro_dir);

    /* Explicit safe /etc subset: NEVER expose /etc/shadow, /etc/gshadow, or /etc/kain/keys */
    ADD_PATH_RULE("/etc/ld.so.cache", ro_file);
    ADD_PATH_RULE("/etc/ld.so.conf",  ro_file);
    ADD_PATH_RULE("/etc/ld.so.conf.d", ro_dir);
    ADD_PATH_RULE("/etc/nsswitch.conf", ro_file);
    ADD_PATH_RULE("/etc/passwd",      ro_file);
    ADD_PATH_RULE("/etc/group",       ro_file);
    ADD_PATH_RULE("/etc/hosts",       ro_file);
    ADD_PATH_RULE("/etc/resolv.conf", ro_file);
    ADD_PATH_RULE("/etc/ssl",         ro_dir);
    ADD_PATH_RULE("/etc/fonts",       ro_dir);

    /* Safe /proc (isolated to sandbox CLONE_NEWPID) + /dev subset */
    ADD_PATH_RULE("/proc",         ro_dir);
    ADD_PATH_RULE("/dev/null",     rw_file);
    ADD_PATH_RULE("/dev/zero",     ro_file);
    ADD_PATH_RULE("/dev/urandom",  ro_file);
    ADD_PATH_RULE("/dev/random",   ro_file);

    /* Wayland runtime + scratch tmp */
    ADD_PATH_RULE("/run/user",     rw_dir);
    ADD_PATH_RULE("/tmp",          rw_dir);

    if (has_gpu) {
        ADD_PATH_RULE("/dev/dri", rw_dir);
    }

    if (has_storage) {
        char app_data[256];
        snprintf(app_data, sizeof(app_data), "/data/apps/%s", app_id);
        ADD_PATH_RULE(app_data, rw_dir);
    }

    #undef ADD_PATH_RULE

    if (syscall(SYS_landlock_restrict_self, ruleset_fd, 0) < 0) {
        LOG_ERROR("landlock_restrict_self failed: %s", strerror(errno));
        close(ruleset_fd);
        return -1;
    }
    close(ruleset_fd);

    LOG_INFO("Landlock FS restrictions enforced for app '%s'", app_id);
    return 0;
}

static int setup_namespaces(bool network_allowed)
{
    int flags = CLONE_NEWNS | CLONE_NEWPID | CLONE_NEWUTS;
    if (!network_allowed) {
        flags |= CLONE_NEWNET;
        LOG_INFO("Network namespace: isolated (CLONE_NEWNET)");
    } else {
        LOG_INFO("Network namespace: shared");
    }

    if (unshare(flags) < 0) {
        LOG_ERROR("unshare(namespaces) failed: %s", strerror(errno));
        return -1;
    }

    sethostname("kain-app", 8);
    if (mount("", "/", NULL, MS_PRIVATE | MS_REC, NULL) < 0) {
        LOG_DEBUG("MS_PRIVATE mount notice: %s", strerror(errno));
    }

    LOG_INFO("Mount/PID/UTS namespaces active");
    return 0;
}

static void usage(const char *prog)
{
    fprintf(stderr,
        "Usage: %s --app-id <id> [--no-network] [--no-storage] [--gpu] -- <binary> [args...]\n",
        prog);
}

int main(int argc, char *argv[])
{
    const char *app_id = NULL;
    bool network_allowed = true;
    bool storage_allowed = true;
    bool gpu_allowed = false;
    int binary_idx = -1;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--app-id") == 0 && i + 1 < argc) {
            app_id = argv[++i];
        } else if (strcmp(argv[i], "--no-network") == 0) {
            network_allowed = false;
        } else if (strcmp(argv[i], "--no-storage") == 0) {
            storage_allowed = false;
        } else if (strcmp(argv[i], "--gpu") == 0) {
            gpu_allowed = true;
        } else if (strcmp(argv[i], "--") == 0) {
            binary_idx = i + 1;
            break;
        } else if (strcmp(argv[i], "--help") == 0) {
            usage(argv[0]);
            return 0;
        }
    }

    if (!app_id || binary_idx < 0 || binary_idx >= argc) {
        usage(argv[0]);
        return 1;
    }

    LOG_INFO("kain-sandbox v%s launching app='%s' net=%s storage=%s gpu=%s",
             SANDBOX_VERSION, app_id,
             network_allowed ? "yes" : "no",
             storage_allowed ? "yes" : "no",
             gpu_allowed ? "yes" : "no");

    /* 1. Enter mount/PID/UTS/(optional net) namespaces while privileged */
    if (setup_namespaces(network_allowed) < 0) {
        return 1;
    }

    /* 2. Fork so the child becomes PID 1 inside CLONE_NEWPID */
    pid_t pid = fork();
    if (pid < 0) {
        LOG_ERROR("fork failed: %s", strerror(errno));
        return 1;
    }

    if (pid == 0) {
        /* Mount sandbox-private /proc so only sandbox processes are visible */
        if (mount("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) < 0) {
            LOG_DEBUG("private /proc mount skipped: %s", strerror(errno));
        }

        /* 3. Set no_new_privs before dropping caps and loading LSM/seccomp */
        if (set_no_new_privs() < 0) {
            _exit(1);
        }

        /* 4. Drop all kernel capabilities */
        if (drop_all_capabilities() < 0) {
            _exit(1);
        }

        /* 5. Enforce Landlock FS rules (fail closed) */
        if (apply_landlock(app_id, storage_allowed, gpu_allowed) < 0) {
            _exit(1);
        }

        /* 6. Load Seccomp-BPF filter LAST before exec */
        if (install_seccomp_filter() < 0) {
            _exit(1);
        }

        LOG_INFO("Executing sandboxed binary: %s", argv[binary_idx]);
        execvp(argv[binary_idx], &argv[binary_idx]);
        LOG_ERROR("execvp(%s) failed: %s", argv[binary_idx], strerror(errno));
        _exit(127);
    }

    int status = 0;
    if (waitpid(pid, &status, 0) < 0) {
        LOG_ERROR("waitpid failed: %s", strerror(errno));
        return 1;
    }
    if (WIFEXITED(status)) {
        return WEXITSTATUS(status);
    }
    if (WIFSIGNALED(status)) {
        return 128 + WTERMSIG(status);
    }
    return 1;
}
