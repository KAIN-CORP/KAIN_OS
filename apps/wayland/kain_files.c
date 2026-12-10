/*
 * kain_files.c — Native KAIN_OS Files App (Wayland / Obsidian Neon)
 * Real POSIX directory browser via opendir/readdir/lstat/statvfs with live preview.
 * SPDX-License-Identifier: Apache-2.0
 */

#include <dirent.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include "kain_wl.h"

#define MAX_ENTRIES 48

typedef struct {
    char name[96];
    bool is_dir;
    bool is_link;
    unsigned long size;
    char mode_str[12];
} fs_entry_t;

typedef struct {
    char cwd[256];
    fs_entry_t entries[MAX_ENTRIES];
    int count;
    int selected;
    unsigned long total_mb;
    unsigned long free_mb;
    char preview[10][120];
    int preview_lines;
} files_state_t;

static void fmt_mode(mode_t m, char *out) {
    out[0] = S_ISDIR(m) ? 'd' : (S_ISLNK(m) ? 'l' : '-');
    out[1] = (m & S_IRUSR) ? 'r' : '-'; out[2] = (m & S_IWUSR) ? 'w' : '-'; out[3] = (m & S_IXUSR) ? 'x' : '-';
    out[4] = (m & S_IRGRP) ? 'r' : '-'; out[5] = (m & S_IWGRP) ? 'w' : '-'; out[6] = (m & S_IXGRP) ? 'x' : '-';
    out[7] = (m & S_IROTH) ? 'r' : '-'; out[8] = (m & S_IWOTH) ? 'w' : '-'; out[9] = (m & S_IXOTH) ? 'x' : '-';
    out[10] = '\0';
}

static void load_preview(files_state_t *st, const char *path) {
    st->preview_lines = 0;
    struct stat sb;
    if (stat(path, &sb) != 0) return;
    if (S_ISDIR(sb.st_mode)) {
        snprintf(st->preview[st->preview_lines++], 120, "[Directory]");
        snprintf(st->preview[st->preview_lines++], 120, "Path: %s", path);
        snprintf(st->preview[st->preview_lines++], 120, "Links: %lu", (unsigned long)sb.st_nlink);
        return;
    }
    snprintf(st->preview[st->preview_lines++], 120, "Size: %lu bytes", (unsigned long)sb.st_size);
    FILE *f = fopen(path, "r");
    if (!f) { snprintf(st->preview[st->preview_lines++], 120, "(unreadable / permission denied)"); return; }
    char line[120];
    while (st->preview_lines < 10 && fgets(line, sizeof(line), f)) {
        for (int i = 0; line[i]; i++) {
            unsigned char c = (unsigned char)line[i];
            if (c == '\n' || c == '\r') { line[i] = '\0'; break; }
            if (c < 32 || c > 126) line[i] = '.';
        }
        snprintf(st->preview[st->preview_lines++], 120, "%s", line);
    }
    fclose(f);
}

static void load_dir(files_state_t *st, const char *path) {
    snprintf(st->cwd, sizeof(st->cwd), "%s", path);
    st->count = 0;
    st->selected = 0;
    struct statvfs vfs;
    if (statvfs(path, &vfs) == 0) {
        st->total_mb = (unsigned long)((vfs.f_blocks * vfs.f_frsize) / (1024 * 1024));
        st->free_mb  = (unsigned long)((vfs.f_bavail * vfs.f_frsize) / (1024 * 1024));
    }
    DIR *d = opendir(path);
    if (!d) return;
    struct dirent *de;
    while ((de = readdir(d)) != NULL && st->count < MAX_ENTRIES) {
        if (strcmp(de->d_name, ".") == 0) continue;
        fs_entry_t *e = &st->entries[st->count++];
        snprintf(e->name, sizeof(e->name), "%s", de->d_name);
        char full[512];
        snprintf(full, sizeof(full), "%s/%s", strcmp(path, "/") == 0 ? "" : path, de->d_name);
        struct stat sb;
        if (lstat(full, &sb) == 0) {
            e->is_dir = S_ISDIR(sb.st_mode);
            e->is_link = S_ISLNK(sb.st_mode);
            e->size = (unsigned long)sb.st_size;
            fmt_mode(sb.st_mode, e->mode_str);
        } else {
            e->is_dir = false; e->is_link = false; e->size = 0;
            snprintf(e->mode_str, sizeof(e->mode_str), "----------");
        }
    }
    closedir(d);
    if (st->count > 0) {
        char first[512];
        snprintf(first, sizeof(first), "%s/%s", strcmp(path, "/") == 0 ? "" : path, st->entries[0].name);
        load_preview(st, first);
    }
}

static void on_click(struct kain_wl_app *app, int hit_id, const char *arg) {
    files_state_t *st = app->user_data;
    if (hit_id == 99) { app->running = false; return; }
    if (hit_id >= 100 && hit_id < 110 && arg[0]) { load_dir(st, arg); return; }
    if (hit_id >= 200) {
        int idx = hit_id - 200;
        if (idx >= 0 && idx < st->count) {
            fs_entry_t *e = &st->entries[idx];
            if (strcmp(e->name, "..") == 0) {
                char *sl = strrchr(st->cwd, '/');
                if (sl && sl != st->cwd) { *sl = '\0'; load_dir(st, st->cwd); }
                else load_dir(st, "/");
            } else {
                char next[512];
                snprintf(next, sizeof(next), "%s/%s", strcmp(st->cwd, "/") == 0 ? "" : st->cwd, e->name);
                if (e->is_dir) load_dir(st, next);
                else { st->selected = idx; load_preview(st, next); }
            }
        }
    }
}

static void on_render(struct kain_wl_app *app, uint32_t *px, int w, int h) {
    files_state_t *st = app->user_data;
    kwl_backdrop(px, w, h);
    kwl_reset_layout(app);

    int pad = 12;
    kwl_round_rect(px, w, h, pad, 10, w - 2 * pad, 42, 10, KCOL_PANEL, KCOL_BORDER);
    kwl_track_rect(app, "header", pad, 10, w - 2 * pad, 42);
    char hdr[128];
    snprintf(hdr, sizeof(hdr), "KAIN FILES  |  %s", st->cwd);
    kwl_text_fit(px, w, h, pad + 14, 24, 2, KCOL_CYAN, hdr, w - 130);
    kwl_round_rect(px, w, h, w - pad - 80, 16, 68, 30, 8, KCOL_PANEL_ALT, KCOL_RED);
    kwl_text_fit(px, w, h, w - pad - 68, 24, 2, KCOL_RED, "CLOSE", 56);
    kwl_add_hit(app, 99, "", w - pad - 80, 16, 68, 30);

    int body_y = 62;
    int body_h = h - body_y - 12;
    int side_w = (w >= 680) ? 165 : 0;
    int prev_w = (w >= 760) ? 240 : 0;
    int list_x = pad + (side_w > 0 ? side_w + 10 : 0);
    int list_w = w - 2 * pad - (side_w > 0 ? side_w + 10 : 0) - (prev_w > 0 ? prev_w + 10 : 0);

    if (side_w > 0) {
        kwl_round_rect(px, w, h, pad, body_y, side_w, body_h, 12, KCOL_PANEL, KCOL_BORDER);
        kwl_track_rect(app, "places", pad, body_y, side_w, body_h);
        kwl_text_fit(px, w, h, pad + 12, body_y + 14, 2, KCOL_SKY, "PLACES", side_w - 24);
        const char *places[5] = {"/", "/etc/kain", "/usr/bin", "/var/kain-update", "/tmp"};
        for (int i = 0; i < 5; i++) {
            int py = body_y + 44 + i * 38;
            bool act = (strcmp(st->cwd, places[i]) == 0);
            kwl_round_rect(px, w, h, pad + 8, py, side_w - 16, 30, 6, KCOL_PANEL_ALT, act ? KCOL_CYAN : KCOL_BORDER);
            kwl_text_fit(px, w, h, pad + 16, py + 9, 2, act ? KCOL_CYAN : KCOL_TEXT, places[i], side_w - 28);
            kwl_add_hit(app, 100 + i, places[i], pad + 8, py, side_w - 16, 30);
        }
        char df[64];
        snprintf(df, sizeof(df), "Free %lu/%luM", st->free_mb, st->total_mb);
        kwl_text_fit(px, w, h, pad + 12, body_y + body_h - 28, 1, KCOL_GREEN, df, side_w - 24);
    }

    kwl_round_rect(px, w, h, list_x, body_y, list_w, body_h, 12, KCOL_PANEL, KCOL_BORDER);
    kwl_track_rect(app, "filelist", list_x, body_y, list_w, body_h);
    int max_rows = (body_h - 24) / 30;
    for (int i = 0; i < st->count && i < max_rows; i++) {
        fs_entry_t *e = &st->entries[i];
        int ry = body_y + 12 + i * 30;
        bool sel = (i == st->selected);
        kwl_round_rect(px, w, h, list_x + 10, ry, list_w - 20, 26, 6, KCOL_PANEL_ALT, sel ? KCOL_CYAN : KCOL_BORDER);
        uint32_t col = e->is_dir ? KCOL_CYAN : (e->is_link ? KCOL_PURPLE : KCOL_TEXT);
        char row[128];
        snprintf(row, sizeof(row), "%s  %-18s %luB", e->mode_str, e->name, e->size);
        kwl_text_fit(px, w, h, list_x + 18, ry + 7, 2, col, row, list_w - 36);
        kwl_add_hit(app, 200 + i, e->name, list_x + 10, ry, list_w - 20, 26);
    }

    if (prev_w > 0) {
        int px_x = list_x + list_w + 10;
        kwl_round_rect(px, w, h, px_x, body_y, prev_w, body_h, 12, KCOL_PANEL, KCOL_BORDER);
        kwl_track_rect(app, "preview", px_x, body_y, prev_w, body_h);
        kwl_text_fit(px, w, h, px_x + 12, body_y + 14, 2, KCOL_PURPLE, "INSPECTOR", prev_w - 24);
        for (int i = 0; i < st->preview_lines && i < 12; i++) {
            kwl_text_fit(px, w, h, px_x + 12, body_y + 44 + i * 20, 1, KCOL_TEXT, st->preview[i], prev_w - 24);
        }
    }

    char ext[96];
    snprintf(ext, sizeof(ext), "path=%s entries=%d", st->cwd, st->count);
    kwl_verify_layout(app, "/tmp/kain-files.report", ext);
}

int main(int argc, char *argv[]) {
    files_state_t st = { .count = 0, .selected = 0 };
    load_dir(&st, (argc > 1 && argv[1][0]) ? argv[1] : "/etc/kain");
    struct kain_wl_app app = {
        .app_id = "org.kainos.files",
        .title = "KAIN Files",
        .user_data = &st,
        .on_render = on_render,
        .on_click = on_click,
    };
    return kwl_run(&app, 860, 540);
}
