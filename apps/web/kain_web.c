/*
 * kain_web.c — KAIN_OS Web Browser (GTK3 Wayland + WebKitGTK 2.44)
 * Real sandboxed WebKit2GTK multi-tab browser with Obsidian Neon dark CSS,
 * real GtkAllocation layout telemetry, SQLite persistence (bookmarks, history,
 * downloads + SHA-256, settings), WebKitUserContentFilterStore ad/tracker blocking,
 * HTTPS-first + DoH config, kain-portal permissions, kain-authd credential vault,
 * Reader Mode, Find-in-page, Zoom, Print, PWA desktop install, and crash recovery.
 * SPDX-License-Identifier: MIT
 */
#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <errno.h>
#include <gtk/gtk.h>
#include <pango/pango.h>
#include <sqlite3.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>
#include <webkit2/webkit2.h>

#define KAIN_WEB_TITLE "KAIN Web"
#define KAIN_WEB_APP_ID "org.kainos.web"
#define KAIN_WEB_UI_DIR "/usr/share/kain/web"
#define KAIN_PORTAL_SOCK_DEFAULT "/run/kain/portal.sock"
#define KAIN_AUTH_SOCK_DEFAULT "/run/kain/auth.sock"
#define KAIN_LOCKDOWN_FLAG "/run/kain/lockdown"
#define MAX_HTTP_ALLOW 64
#define MAX_WIDGET_RECTS 256

/* ── Global State ──────────────────────────────────────────────────────── */

typedef struct {
    GtkWidget *win;
    GtkWidget *vbox;
    GtkWidget *bar;
    GtkWidget *btn_back;
    GtkWidget *btn_fwd;
    GtkWidget *btn_rel;
    GtkWidget *btn_home;
    GtkWidget *entry;
    GtkWidget *btn_bookmark;
    GtkWidget *btn_shield;
    GtkWidget *btn_reader;
    GtkWidget *btn_vault;
    GtkWidget *btn_private;
    GtkWidget *btn_tab;
    GtkWidget *btn_menu;
    GtkWidget *progress;

    GtkWidget *find_bar;
    GtkWidget *find_entry;

    GtkWidget *infobar;
    GtkWidget *infobar_lbl;
    GtkWidget *infobar_btn_primary;
    GtkWidget *infobar_btn_secondary;

    GtkNotebook *notebook;

    WebKitWebContext *ctx_default;
    WebKitWebContext *ctx_ephemeral;
    WebKitUserContentManager *ucm_default;
    WebKitUserContentFilterStore *filter_store;
    WebKitUserContentFilter *active_filter;

    sqlite3 *db;
    char db_path[512];
    char downloads_dir[512];

    bool https_first;
    bool tracker_block;
    bool reader_dark;
    bool private_mode;
    bool app_mode;
    char doh_endpoint[256];
    char spellcheck_langs[128];

    char http_allow_hosts[MAX_HTTP_ALLOW][128];
    int http_allow_count;

    /* Pending callbacks for InfoBar */
    WebKitPermissionRequest *pending_perm_req;
    char pending_perm_cap[32];
    char pending_https_fallback_uri[1024];
    WebKitWebView *pending_crashed_wv;
} KainWebApp;

static KainWebApp g_app = {0};

typedef struct {
    WebKitWebView *wv;
    GtkWidget *tab_box;
    GtkWidget *tab_lbl;
    GtkWidget *close_btn;
    bool is_private;
    bool gesture_unlocked;
} TabMeta;

typedef struct {
    int x, y, w, h;
    int depth;
    const char *role;
} RectItem;

/* Forward declarations */
static void add_tab(const char *initial_url, bool is_private);
static void load_target(WebKitWebView *wv, const char *input);
static void show_infobar_message(const char *msg, const char *primary_lbl, const char *secondary_lbl);
static void hide_infobar(void);

/* ── Filesystem & JSON Helpers ─────────────────────────────────────────── */

static void mkdir_p(const char *path, mode_t mode) {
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

static const char *resolve_asset_path(const char *rel, char *out, size_t out_sz) {
    const char *candidates[] = {
        KAIN_WEB_UI_DIR,
        "apps/web/ui",
        "apps/web",
        "ui",
        "."
    };
    for (size_t i = 0; i < sizeof(candidates) / sizeof(candidates[0]); i++) {
        snprintf(out, out_sz, "%s/%s", candidates[i], rel);
        if (access(out, R_OK) == 0) return out;
    }
    return NULL;
}

static char *read_file_alloc(const char *path, gsize *len_out) {
    gchar *contents = NULL;
    gsize len = 0;
    if (!path) return NULL;
    if (!g_file_get_contents(path, &contents, &len, NULL)) return NULL;
    if (len_out) *len_out = len;
    return contents;
}

static char *html_escape(const char *src) {
    if (!src) return g_strdup("");
    return g_markup_escape_text(src, -1);
}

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

/* ── AF_UNIX IPC Helpers (kain-portal & kain-authd) ────────────────────── */

static int unix_sock_exchange(const char *sock_path, const char *req, char *resp, size_t resp_sz) {
    if (!sock_path || !req || !resp || resp_sz == 0) return -1;
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;

    struct timeval tv = { .tv_sec = 1, .tv_usec = 500000 };
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));

    struct sockaddr_un addr = {0};
    addr.sun_family = AF_UNIX;
    snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", sock_path);
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(fd);
        return -1;
    }

    size_t len = strlen(req);
    size_t off = 0;
    while (off < len) {
        ssize_t w = write(fd, req + off, len - off);
        if (w <= 0) { close(fd); return -1; }
        off += (size_t)w;
    }

    size_t total = 0;
    while (total + 1 < resp_sz) {
        ssize_t r = read(fd, resp + total, resp_sz - 1 - total);
        if (r <= 0) break;
        total += (size_t)r;
        if (memchr(resp, '\n', total) != NULL) break;
    }
    close(fd);
    resp[total] = '\0';
    return total > 0 ? 0 : -1;
}

static const char *portal_sock_path(void) {
    const char *env = getenv("KAIN_PORTAL_SOCK");
    return (env && env[0]) ? env : KAIN_PORTAL_SOCK_DEFAULT;
}

static const char *auth_sock_path(void) {
    const char *env = getenv("KAIN_AUTH_SOCK");
    return (env && env[0]) ? env : KAIN_AUTH_SOCK_DEFAULT;
}

static bool is_lockdown_active(void) {
    return access(KAIN_LOCKDOWN_FLAG, F_OK) == 0;
}

static bool authd_is_unlocked(void) {
    if (is_lockdown_active()) return false;
    char resp[1024] = {0};
    if (unix_sock_exchange(auth_sock_path(),
            "{\"cmd\":\"is_unlocked\",\"args\":{\"user\":\"kain\"}}\n",
            resp, sizeof(resp)) != 0) {
        return false;
    }
    return (strstr(resp, "\"unlocked\": true") != NULL || strstr(resp, "\"unlocked\":true") != NULL) &&
           (strstr(resp, "\"ok\": true") != NULL || strstr(resp, "\"ok\":true") != NULL);
}

static bool authd_vault_seal(const char *name, const char *plaintext) {
    if (!authd_is_unlocked()) return false;
    char ename[256], ept[1024], req[2048], resp[1024];
    json_escape(name, ename, sizeof(ename));
    json_escape(plaintext, ept, sizeof(ept));
    snprintf(req, sizeof(req),
        "{\"cmd\":\"vault_seal\",\"args\":{\"user\":\"kain\",\"name\":\"%s\",\"plaintext\":\"%s\"}}\n",
        ename, ept);
    if (unix_sock_exchange(auth_sock_path(), req, resp, sizeof(resp)) != 0) return false;
    return strstr(resp, "\"ok\": true") != NULL || strstr(resp, "\"ok\":true") != NULL;
}

static bool authd_vault_unseal(const char *name, char *out_buf, size_t out_sz) {
    if (!authd_is_unlocked()) return false;
    char ename[256], req[512], resp[2048];
    json_escape(name, ename, sizeof(ename));
    snprintf(req, sizeof(req),
        "{\"cmd\":\"vault_unseal\",\"args\":{\"user\":\"kain\",\"name\":\"%s\"}}\n", ename);
    if (unix_sock_exchange(auth_sock_path(), req, resp, sizeof(resp)) != 0) return false;
    if (strstr(resp, "\"ok\": true") == NULL && strstr(resp, "\"ok\":true") == NULL) return false;
    const char *p = strstr(resp, "\"plaintext\"");
    if (!p) return false;
    p = strchr(p + 11, '"');
    if (!p) return false;
    p++;
    size_t i = 0;
    while (*p && *p != '"' && i + 1 < out_sz) {
        if (*p == '\\' && *(p + 1)) p++;
        out_buf[i++] = *p++;
    }
    out_buf[i] = '\0';
    return i > 0;
}

/* ── SQLite Persistence ────────────────────────────────────────────────── */

static void db_set_setting(const char *key, const char *val) {
    if (!g_app.db || !key || !val) return;
    sqlite3_stmt *st = NULL;
    if (sqlite3_prepare_v2(g_app.db,
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            -1, &st, NULL) == SQLITE_OK) {
        sqlite3_bind_text(st, 1, key, -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 2, val, -1, SQLITE_TRANSIENT);
        sqlite3_step(st);
        sqlite3_finalize(st);
    }
}

static bool db_get_setting(const char *key, char *out, size_t out_sz) {
    if (!g_app.db || !key) return false;
    sqlite3_stmt *st = NULL;
    bool found = false;
    if (sqlite3_prepare_v2(g_app.db, "SELECT value FROM settings WHERE key=?", -1, &st, NULL) == SQLITE_OK) {
        sqlite3_bind_text(st, 1, key, -1, SQLITE_TRANSIENT);
        if (sqlite3_step(st) == SQLITE_ROW) {
            const unsigned char *txt = sqlite3_column_text(st, 0);
            if (txt) {
                snprintf(out, out_sz, "%s", (const char *)txt);
                found = true;
            }
        }
        sqlite3_finalize(st);
    }
    return found;
}

static void db_init(void) {
    const char *home = getenv("HOME");
    if (!home || !home[0]) home = "/tmp";

    char data_dir[384];
    snprintf(data_dir, sizeof(data_dir), "%s/.local/share/kain/web", home);
    mkdir_p(data_dir, 0755);
    snprintf(g_app.db_path, sizeof(g_app.db_path), "%s/browser.db", data_dir);

    if (sqlite3_open(g_app.db_path, &g_app.db) != SQLITE_OK) {
        mkdir_p("/tmp/kain/web", 0755);
        snprintf(g_app.db_path, sizeof(g_app.db_path), "/tmp/kain/web/browser.db");
        if (sqlite3_open(g_app.db_path, &g_app.db) != SQLITE_OK) {
            fprintf(stderr, "[KAIN_WEB] SQLite open failed: %s\n", sqlite3_errmsg(g_app.db));
            g_app.db = NULL;
            return;
        }
    }

    snprintf(g_app.downloads_dir, sizeof(g_app.downloads_dir), "%s/Downloads", home);
    mkdir_p(g_app.downloads_dir, 0755);
    if (access(g_app.downloads_dir, W_OK) != 0) {
        snprintf(g_app.downloads_dir, sizeof(g_app.downloads_dir), "/tmp/kain/Downloads");
        mkdir_p(g_app.downloads_dir, 0755);
    }

    const char *ddl =
        "CREATE TABLE IF NOT EXISTS bookmarks("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "  url TEXT UNIQUE NOT NULL,"
        "  title TEXT NOT NULL,"
        "  created_at INTEGER NOT NULL);"
        "CREATE TABLE IF NOT EXISTS history("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "  url TEXT NOT NULL,"
        "  title TEXT NOT NULL,"
        "  visited_at INTEGER NOT NULL);"
        "CREATE TABLE IF NOT EXISTS downloads("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "  url TEXT NOT NULL,"
        "  filename TEXT NOT NULL,"
        "  path TEXT NOT NULL,"
        "  bytes INTEGER NOT NULL DEFAULT 0,"
        "  sha256 TEXT NOT NULL DEFAULT '',"
        "  status TEXT NOT NULL,"
        "  created_at INTEGER NOT NULL);"
        "CREATE TABLE IF NOT EXISTS settings("
        "  key TEXT PRIMARY KEY,"
        "  value TEXT NOT NULL);";
    sqlite3_exec(g_app.db, ddl, NULL, NULL, NULL);

    /* Load defaults & saved preferences */
    g_app.https_first = true;
    g_app.tracker_block = true;
    g_app.reader_dark = true;
    snprintf(g_app.doh_endpoint, sizeof(g_app.doh_endpoint), "https://dns.quad9.net/dns-query");
    snprintf(g_app.spellcheck_langs, sizeof(g_app.spellcheck_langs), "en_US,ta_IN,hi_IN");

    char buf[256];
    if (db_get_setting("https_first", buf, sizeof(buf))) g_app.https_first = atoi(buf) != 0;
    else db_set_setting("https_first", "1");

    if (db_get_setting("tracker_block", buf, sizeof(buf))) g_app.tracker_block = atoi(buf) != 0;
    else db_set_setting("tracker_block", "1");

    if (db_get_setting("reader_dark", buf, sizeof(buf))) g_app.reader_dark = atoi(buf) != 0;
    else db_set_setting("reader_dark", "1");

    if (db_get_setting("doh_endpoint", buf, sizeof(buf))) snprintf(g_app.doh_endpoint, sizeof(g_app.doh_endpoint), "%s", buf);
    else db_set_setting("doh_endpoint", g_app.doh_endpoint);

    char sbuf[128];
    if (db_get_setting("spellcheck_langs", sbuf, sizeof(sbuf))) snprintf(g_app.spellcheck_langs, sizeof(g_app.spellcheck_langs), "%s", sbuf);
    else db_set_setting("spellcheck_langs", g_app.spellcheck_langs);
}

static void db_add_bookmark(const char *url, const char *title) {
    if (!g_app.db || !url || !*url) return;
    sqlite3_stmt *st = NULL;
    if (sqlite3_prepare_v2(g_app.db,
            "INSERT INTO bookmarks(url, title, created_at) VALUES(?, ?, ?) "
            "ON CONFLICT(url) DO UPDATE SET title=excluded.title",
            -1, &st, NULL) == SQLITE_OK) {
        sqlite3_bind_text(st, 1, url, -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 2, (title && *title) ? title : url, -1, SQLITE_TRANSIENT);
        sqlite3_bind_int64(st, 3, (sqlite3_int64)time(NULL));
        sqlite3_step(st);
        sqlite3_finalize(st);
    }
}

static void db_add_history(const char *url, const char *title) {
    if (!g_app.db || !url || !*url) return;
    if (strncmp(url, "about:", 6) == 0 || strncmp(url, "kain://", 7) == 0) return;
    sqlite3_stmt *st = NULL;
    if (sqlite3_prepare_v2(g_app.db,
            "INSERT INTO history(url, title, visited_at) VALUES(?, ?, ?)",
            -1, &st, NULL) == SQLITE_OK) {
        sqlite3_bind_text(st, 1, url, -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 2, (title && *title) ? title : url, -1, SQLITE_TRANSIENT);
        sqlite3_bind_int64(st, 3, (sqlite3_int64)time(NULL));
        sqlite3_step(st);
        sqlite3_finalize(st);
    }
}

static void db_add_download(const char *url, const char *filename, const char *path,
                            gint64 bytes, const char *sha256, const char *status) {
    if (!g_app.db) return;
    sqlite3_stmt *st = NULL;
    if (sqlite3_prepare_v2(g_app.db,
            "INSERT INTO downloads(url, filename, path, bytes, sha256, status, created_at) "
            "VALUES(?, ?, ?, ?, ?, ?, ?)",
            -1, &st, NULL) == SQLITE_OK) {
        sqlite3_bind_text(st, 1, url ? url : "", -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 2, filename ? filename : "", -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 3, path ? path : "", -1, SQLITE_TRANSIENT);
        sqlite3_bind_int64(st, 4, bytes);
        sqlite3_bind_text(st, 5, sha256 ? sha256 : "", -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(st, 6, status ? status : "unknown", -1, SQLITE_TRANSIENT);
        sqlite3_bind_int64(st, 7, (sqlite3_int64)time(NULL));
        sqlite3_step(st);
        sqlite3_finalize(st);
    }
}

/* ── SHA-256 Checksum Helper ───────────────────────────────────────────── */

static void compute_file_sha256(const char *path, char *hex_out, size_t hex_sz, gint64 *size_out) {
    if (hex_sz > 0) hex_out[0] = '\0';
    if (size_out) *size_out = 0;
    FILE *f = fopen(path, "rb");
    if (!f) return;

    GChecksum *ck = g_checksum_new(G_CHECKSUM_SHA256);
    guchar buf[8192];
    size_t n = 0;
    gint64 total = 0;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0) {
        g_checksum_update(ck, buf, (gssize)n);
        total += (gint64)n;
    }
    fclose(f);
    if (size_out) *size_out = total;
    snprintf(hex_out, hex_sz, "%s", g_checksum_get_string(ck));
    g_checksum_free(ck);
}

/* ── Real GtkAllocation + Pango Layout Telemetry ───────────────────────── */

typedef struct {
    GtkWidget *win;
    RectItem items[MAX_WIDGET_RECTS];
    int count;
    int clips;
    int overlaps;
    int out_of_bounds;
    int min_touch;
    int min_font;
    int win_w;
    int win_h;
} LayoutAudit;

static bool rect_intersects_gt1(const RectItem *a, const RectItem *b) {
    int ix1 = a->x > b->x ? a->x : b->x;
    int iy1 = a->y > b->y ? a->y : b->y;
    int ix2 = (a->x + a->w) < (b->x + b->w) ? (a->x + a->w) : (b->x + b->w);
    int iy2 = (a->y + a->h) < (b->y + b->h) ? (a->y + a->h) : (b->y + b->h);
    return (ix2 - ix1) > 1 && (iy2 - iy1) > 1;
}

static void audit_walk_widget(GtkWidget *w, int depth, LayoutAudit *au) {
    if (!w || !gtk_widget_get_visible(w) || !gtk_widget_get_mapped(w)) return;
    if (WEBKIT_IS_WEB_VIEW(w)) return; /* Do not walk internal WebView backing widgets */

    GtkAllocation alloc;
    gtk_widget_get_allocation(w, &alloc);
    if (alloc.width <= 0 || alloc.height <= 0) return;

    int wx = 0, wy = 0;
    if (!gtk_widget_translate_coordinates(w, au->win, 0, 0, &wx, &wy)) {
        wx = alloc.x;
        wy = alloc.y;
    }

    bool is_leaf_ui = GTK_IS_BUTTON(w) || GTK_IS_ENTRY(w) || GTK_IS_LABEL(w);
    if (is_leaf_ui && au->count < MAX_WIDGET_RECTS) {
        au->items[au->count++] = (RectItem){ wx, wy, alloc.width, alloc.height, depth,
            GTK_IS_BUTTON(w) ? "button" : (GTK_IS_ENTRY(w) ? "entry" : "label") };
        if (wx < 0 || wy < 0 || wx + alloc.width > au->win_w + 1 || wy + alloc.height > au->win_h + 1) {
            au->out_of_bounds++;
        }
    }

    if (GTK_IS_BUTTON(w) || GTK_IS_ENTRY(w)) {
        int mdim = alloc.width < alloc.height ? alloc.width : alloc.height;
        if (mdim > 0 && (au->min_touch == 0 || mdim < au->min_touch)) {
            au->min_touch = mdim;
        }
    }

    if (GTK_IS_LABEL(w)) {
        PangoLayout *pl = gtk_label_get_layout(GTK_LABEL(w));
        if (pl) {
            PangoRectangle ink = {0}, logical = {0};
            pango_layout_get_pixel_extents(pl, &ink, &logical);
            if (logical.width > alloc.width + 2 || logical.height > alloc.height + 2) {
                au->clips++;
            }
            const PangoFontDescription *fd = pango_layout_get_font_description(pl);
            if (!fd) {
                PangoContext *pc = gtk_widget_get_pango_context(w);
                fd = pango_context_get_font_description(pc);
            }
            if (fd) {
                int fsz = pango_font_description_get_size(fd) / PANGO_SCALE;
                if (fsz > 0 && (au->min_font == 0 || fsz < au->min_font)) {
                    au->min_font = fsz;
                }
            }
        }
    }

    if (GTK_IS_CONTAINER(w)) {
        GList *children = gtk_container_get_children(GTK_CONTAINER(w));
        /* Check direct sibling overlaps inside this container */
        RectItem sibs[64];
        int n_sibs = 0;
        for (GList *l = children; l != NULL; l = l->next) {
            GtkWidget *ch = GTK_WIDGET(l->data);
            if (!gtk_widget_get_visible(ch) || !gtk_widget_get_mapped(ch)) continue;
            GtkAllocation ca;
            gtk_widget_get_allocation(ch, &ca);
            if (ca.width <= 0 || ca.height <= 0) continue;
            int cx = 0, cy = 0;
            if (!gtk_widget_translate_coordinates(ch, au->win, 0, 0, &cx, &cy)) {
                cx = ca.x; cy = ca.y;
            }
            /* Check parent containment clip */
            if (cx < wx - 1 || cy < wy - 1 ||
                cx + ca.width > wx + alloc.width + 1 ||
                cy + ca.height > wy + alloc.height + 1) {
                au->clips++;
            }
            if (n_sibs < 64) {
                sibs[n_sibs++] = (RectItem){ cx, cy, ca.width, ca.height, depth + 1, "child" };
            }
            audit_walk_widget(ch, depth + 1, au);
        }
        for (int i = 0; i < n_sibs; i++) {
            for (int j = i + 1; j < n_sibs; j++) {
                if (rect_intersects_gt1(&sibs[i], &sibs[j])) {
                    au->overlaps++;
                }
            }
        }
        g_list_free(children);
    }
}

static gboolean emit_report(gpointer data) {
    GtkWindow *win = GTK_WINDOW(data);
    if (!win || !g_app.notebook) return G_SOURCE_REMOVE;

    int w = 0, h = 0;
    gtk_window_get_size(win, &w, &h);

    LayoutAudit au = {0};
    au.win = GTK_WIDGET(win);
    au.win_w = w;
    au.win_h = h;
    audit_walk_widget(GTK_WIDGET(win), 0, &au);

    int tabs = gtk_notebook_get_n_pages(g_app.notebook);
    char line[512];
    snprintf(line, sizeof(line),
        "KAIN_APP app=%s size=%dx%d rects=%d clips=%d overlaps=%d out_of_bounds=%d min_touch=%d min_font=%d engine=webkitgtk tabs=%d\n",
        KAIN_WEB_APP_ID, w, h, au.count, au.clips, au.overlaps,
        au.out_of_bounds, au.min_touch, au.min_font, tabs);

    fputs(line, stdout);
    fflush(stdout);

    FILE *fp = fopen("/tmp/org.kainos.web.report", "w");
    if (fp) {
        fputs(line, fp);
        fclose(fp);
    }
    return G_SOURCE_REMOVE;
}

/* ── Current Tab Helpers ───────────────────────────────────────────────── */

static WebKitWebView *current_webview(void) {
    if (!g_app.notebook) return NULL;
    int page = gtk_notebook_get_current_page(g_app.notebook);
    if (page < 0) return NULL;
    return WEBKIT_WEB_VIEW(gtk_notebook_get_nth_page(g_app.notebook, page));
}

static TabMeta *get_tab_meta(WebKitWebView *wv) {
    if (!wv) return NULL;
    return (TabMeta *)g_object_get_data(G_OBJECT(wv), "kain-tab-meta");
}

/* ── InfoBar Prompt Management ─────────────────────────────────────────── */

static void hide_infobar(void) {
    if (g_app.pending_perm_req) {
        g_object_unref(g_app.pending_perm_req);
        g_app.pending_perm_req = NULL;
    }
    g_app.pending_perm_cap[0] = '\0';
    g_app.pending_https_fallback_uri[0] = '\0';
    g_app.pending_crashed_wv = NULL;
    if (g_app.infobar) gtk_widget_hide(g_app.infobar);
}

static void show_infobar_message(const char *msg, const char *primary_lbl, const char *secondary_lbl) {
    if (!g_app.infobar) return;
    gtk_label_set_text(GTK_LABEL(g_app.infobar_lbl), msg ? msg : "");
    if (primary_lbl && *primary_lbl) {
        gtk_button_set_label(GTK_BUTTON(g_app.infobar_btn_primary), primary_lbl);
        gtk_widget_show(g_app.infobar_btn_primary);
    } else {
        gtk_widget_hide(g_app.infobar_btn_primary);
    }
    if (secondary_lbl && *secondary_lbl) {
        gtk_button_set_label(GTK_BUTTON(g_app.infobar_btn_secondary), secondary_lbl);
        gtk_widget_show(g_app.infobar_btn_secondary);
    } else {
        gtk_widget_hide(g_app.infobar_btn_secondary);
    }
    gtk_widget_show(g_app.infobar);
}

static void extract_host(const char *uri, char *host_out, size_t out_sz) {
    host_out[0] = '\0';
    if (!uri) return;
    const char *p = strstr(uri, "://");
    if (!p) return;
    p += 3;
    const char *at = strchr(p, '@');
    const char *slash = strchr(p, '/');
    if (at && (!slash || at < slash)) p = at + 1;
    size_t i = 0;
    while (p[i] && p[i] != '/' && p[i] != ':' && p[i] != '?' && p[i] != '#' && i + 1 < out_sz) {
        host_out[i] = (char)tolower((unsigned char)p[i]);
        i++;
    }
    host_out[i] = '\0';
}

static bool is_local_host(const char *host) {
    return strcmp(host, "127.0.0.1") == 0 || strcmp(host, "localhost") == 0 ||
           strcmp(host, "[::1]") == 0 || strcmp(host, "::1") == 0;
}

static bool is_http_host_allowed(const char *host) {
    if (is_local_host(host)) return true;
    for (int i = 0; i < g_app.http_allow_count; i++) {
        if (strcmp(g_app.http_allow_hosts[i], host) == 0) return true;
    }
    return false;
}

static void allow_http_host(const char *host) {
    if (!host || !*host || is_http_host_allowed(host)) return;
    if (g_app.http_allow_count < MAX_HTTP_ALLOW) {
        snprintf(g_app.http_allow_hosts[g_app.http_allow_count++], 128, "%s", host);
    }
}

static void on_infobar_primary(GtkButton *btn, gpointer d) {
    (void)btn; (void)d;
    if (g_app.pending_perm_req) {
        if (g_app.pending_perm_cap[0]) {
            char req[256], resp[256];
            snprintf(req, sizeof(req), "GRANT %s %s\n", KAIN_WEB_APP_ID, g_app.pending_perm_cap);
            unix_sock_exchange(portal_sock_path(), req, resp, sizeof(resp));
        }
        webkit_permission_request_allow(g_app.pending_perm_req);
        hide_infobar();
    } else if (g_app.pending_https_fallback_uri[0]) {
        char uri[1024];
        snprintf(uri, sizeof(uri), "%s", g_app.pending_https_fallback_uri);
        char host[128];
        extract_host(uri, host, sizeof(host));
        allow_http_host(host);
        hide_infobar();
        if (current_webview()) webkit_web_view_load_uri(current_webview(), uri);
    } else if (g_app.pending_crashed_wv) {
        WebKitWebView *wv = g_app.pending_crashed_wv;
        hide_infobar();
        webkit_web_view_reload(wv);
    } else {
        hide_infobar();
    }
}

static void on_infobar_secondary(GtkButton *btn, gpointer d) {
    (void)btn; (void)d;
    if (g_app.pending_perm_req) {
        webkit_permission_request_deny(g_app.pending_perm_req);
    }
    hide_infobar();
}

/* ── Dynamic Local KAIN Pages (about / bookmarks / history / downloads / settings) ── */

static const char *EMBEDDED_ABOUT_HTML =
    "<!DOCTYPE html><html><head><meta charset='utf-8'><title>About KAIN Web</title>"
    "<style>body{background:#070A12;color:#F5F3FF;font-family:sans-serif;margin:0;padding:24px;}"
    ".card{background:#0E1424;border:1px solid #243356;border-top:3px solid #00F0FF;border-radius:12px;padding:20px;max-width:760px;margin:auto;}"
    "h1{color:#00F0FF;margin-top:0;} .ok{color:#34D399;font-weight:700;} .warn{color:#FBBF24;}"
    "</style></head><body><div class='card'>"
    "<h1>KAIN Web</h1>"
    "<p class='ok'>Sandboxed WebKitGTK Wayland Browser &middot; Zero Telemetry</p>"
    "<p>Media: HTML5, MSE, HLS, VP9/H.264/AV1, PipeWire Audio, ClearKey EME. "
    "<span class='warn'>Proprietary Widevine DRM is unsupported in v1 (no DRM circumvention).</span></p>"
    "<p>Multilingual: English &middot; தமிழ் &middot; हिन्दी</p>"
    "</div></body></html>";

static void load_internal_html_file(WebKitWebView *wv, const char *rel, const char *base_uri, const char *fallback_html) {
    char path[512];
    if (resolve_asset_path(rel, path, sizeof(path))) {
        gsize len = 0;
        char *html = read_file_alloc(path, &len);
        if (html) {
            char file_uri[600];
            snprintf(file_uri, sizeof(file_uri), "file://%s", path);
            webkit_web_view_load_html(wv, html, file_uri);
            g_free(html);
            return;
        }
    }
    webkit_web_view_load_html(wv, fallback_html, base_uri);
}

static void render_bookmarks_page(WebKitWebView *wv) {
    GString *s = g_string_new(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Bookmarks — KAIN Web</title>"
        "<style>body{background:#070A12;color:#F5F3FF;font-family:sans-serif;padding:24px;margin:0;}"
        ".wrap{max-width:860px;margin:auto;} h1{color:#00F0FF;} "
        ".row{display:flex;justify-content:space-between;align-items:center;gap:12px;background:#0E1424;"
        "border:1px solid #243356;border-radius:10px;padding:12px 16px;margin-bottom:8px;}"
        "a{color:#00F0FF;text-decoration:none;font-weight:600;} .url{color:#9AA5BE;font-size:12px;}"
        "</style></head><body><div class='wrap'><h1>Bookmarks — KAIN Web</h1>");

    if (g_app.db) {
        sqlite3_stmt *st = NULL;
        if (sqlite3_prepare_v2(g_app.db,
                "SELECT url, title FROM bookmarks ORDER BY created_at DESC LIMIT 100",
                -1, &st, NULL) == SQLITE_OK) {
            int count = 0;
            while (sqlite3_step(st) == SQLITE_ROW) {
                char *eu = html_escape((const char *)sqlite3_column_text(st, 0));
                char *et = html_escape((const char *)sqlite3_column_text(st, 1));
                g_string_append_printf(s,
                    "<div class='row'><div><a href='%s'>%s</a><div class='url'>%s</div></div></div>",
                    eu, et, eu);
                g_free(eu);
                g_free(et);
                count++;
            }
            sqlite3_finalize(st);
            if (count == 0) g_string_append(s, "<p>No bookmarks yet. Click ★ in the toolbar to save a page.</p>");
        }
    }
    g_string_append(s, "</div></body></html>");
    webkit_web_view_load_html(wv, s->str, "kain://bookmarks");
    g_string_free(s, TRUE);
}

static void render_history_page(WebKitWebView *wv) {
    GString *s = g_string_new(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>History — KAIN Web</title>"
        "<style>body{background:#070A12;color:#F5F3FF;font-family:sans-serif;padding:24px;margin:0;}"
        ".wrap{max-width:860px;margin:auto;} h1{color:#A855F7;} "
        ".row{background:#0E1424;border:1px solid #243356;border-radius:10px;padding:12px 16px;margin-bottom:8px;}"
        "a{color:#00F0FF;text-decoration:none;font-weight:600;} .url{color:#9AA5BE;font-size:12px;}"
        "</style></head><body><div class='wrap'><h1>History — KAIN Web</h1>");

    if (g_app.db) {
        sqlite3_stmt *st = NULL;
        if (sqlite3_prepare_v2(g_app.db,
                "SELECT url, title FROM history ORDER BY visited_at DESC LIMIT 100",
                -1, &st, NULL) == SQLITE_OK) {
            int count = 0;
            while (sqlite3_step(st) == SQLITE_ROW) {
                char *eu = html_escape((const char *)sqlite3_column_text(st, 0));
                char *et = html_escape((const char *)sqlite3_column_text(st, 1));
                g_string_append_printf(s,
                    "<div class='row'><a href='%s'>%s</a><div class='url'>%s</div></div>",
                    eu, et, eu);
                g_free(eu);
                g_free(et);
                count++;
            }
            sqlite3_finalize(st);
            if (count == 0) g_string_append(s, "<p>No browsing history recorded.</p>");
        }
    }
    g_string_append(s, "</div></body></html>");
    webkit_web_view_load_html(wv, s->str, "kain://history");
    g_string_free(s, TRUE);
}

static void render_downloads_page(WebKitWebView *wv) {
    GString *s = g_string_new(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Downloads — KAIN Web</title>"
        "<style>body{background:#070A12;color:#F5F3FF;font-family:sans-serif;padding:24px;margin:0;}"
        ".wrap{max-width:900px;margin:auto;} h1{color:#34D399;} "
        ".row{background:#0E1424;border:1px solid #243356;border-radius:10px;padding:12px 16px;margin-bottom:8px;}"
        ".meta{color:#9AA5BE;font-size:12px;font-family:monospace;word-break:break-all;}"
        "</style></head><body><div class='wrap'><h1>Downloads — KAIN Web</h1>");

    if (g_app.db) {
        sqlite3_stmt *st = NULL;
        if (sqlite3_prepare_v2(g_app.db,
                "SELECT filename, path, bytes, sha256, status FROM downloads ORDER BY created_at DESC LIMIT 50",
                -1, &st, NULL) == SQLITE_OK) {
            int count = 0;
            while (sqlite3_step(st) == SQLITE_ROW) {
                char *ef = html_escape((const char *)sqlite3_column_text(st, 0));
                char *ep = html_escape((const char *)sqlite3_column_text(st, 1));
                gint64 bytes = sqlite3_column_int64(st, 2);
                char *es = html_escape((const char *)sqlite3_column_text(st, 3));
                char *est = html_escape((const char *)sqlite3_column_text(st, 4));
                g_string_append_printf(s,
                    "<div class='row'><div><strong>%s</strong> (%lld bytes) [%s]</div>"
                    "<div class='meta'>Path: %s</div>"
                    "<div class='meta'>SHA-256: %s</div></div>",
                    ef, (long long)bytes, est, ep, es);
                g_free(ef); g_free(ep); g_free(es); g_free(est);
                count++;
            }
            sqlite3_finalize(st);
            if (count == 0) g_string_append(s, "<p>No downloads saved yet.</p>");
        }
    }
    g_string_append(s, "</div></body></html>");
    webkit_web_view_load_html(wv, s->str, "kain://downloads");
    g_string_free(s, TRUE);
}

static void render_settings_page(WebKitWebView *wv) {
    char *edoh = html_escape(g_app.doh_endpoint);
    char *espell = html_escape(g_app.spellcheck_langs);
    char html[4096];
    snprintf(html, sizeof(html),
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Settings — KAIN Web</title>"
        "<style>body{background:#070A12;color:#F5F3FF;font-family:sans-serif;padding:24px;margin:0;}"
        ".wrap{max-width:820px;margin:auto;} h1{color:#00F0FF;}"
        ".card{background:#0E1424;border:1px solid #243356;border-radius:12px;padding:16px;margin-bottom:14px;}"
        ".kv{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px dashed #243356;}"
        ".kv:last-child{border-bottom:none;} .v{color:#34D399;font-weight:700;} .warn{color:#FBBF24;}"
        "</style></head><body><div class='wrap'><h1>Settings — KAIN Web</h1>"
        "<div class='card'><h2>Privacy &amp; Security</h2>"
        "<div class='kv'><span>HTTPS-First Mode</span><span class='v'>%s</span></div>"
        "<div class='kv'><span>Ad &amp; Tracker Filter</span><span class='v'>%s</span></div>"
        "<div class='kv'><span>DoH Endpoint</span><span class='v'>%s</span></div>"
        "<div class='kv'><span>Sandbox (bwrap + seccomp)</span><span class='v'>Enabled</span></div>"
        "<div class='kv'><span>Spellcheck Languages</span><span class='v'>%s</span></div>"
        "<div class='kv'><span>Credential Vault (kain-authd)</span><span class='v'>%s</span></div>"
        "</div>"
        "<div class='card'><h2>Media &amp; DRM</h2>"
        "<div class='kv'><span>Audio Backend</span><span class='v'>PipeWire / GStreamer</span></div>"
        "<div class='kv'><span>HTML5 / MSE / HLS / ClearKey</span><span class='v'>Supported</span></div>"
        "<div class='kv'><span>Widevine DRM (L3/L1)</span><span class='warn'>Unsupported in v1</span></div>"
        "</div></div></body></html>",
        g_app.https_first ? "Enabled" : "Disabled",
        g_app.tracker_block ? "Enabled" : "Disabled",
        edoh, espell,
        authd_is_unlocked() ? "Unlocked" : "Locked");
    g_free(edoh);
    g_free(espell);
    webkit_web_view_load_html(wv, html, "kain://settings");
}

/* ── Content Filter Setup ──────────────────────────────────────────────── */

static void apply_filter_to_ucm(WebKitUserContentManager *ucm) {
    if (!ucm) return;
    if (g_app.tracker_block && g_app.active_filter) {
        webkit_user_content_manager_add_filter(ucm, g_app.active_filter);
    } else if (g_app.active_filter) {
        webkit_user_content_manager_remove_filter(ucm, g_app.active_filter);
    }
}

static void on_filter_saved(GObject *src, GAsyncResult *res, gpointer user_data) {
    (void)user_data;
    GError *err = NULL;
    WebKitUserContentFilter *flt =
        webkit_user_content_filter_store_save_from_file_finish(
            WEBKIT_USER_CONTENT_FILTER_STORE(src), res, &err);
    if (!flt) {
        fprintf(stderr, "[KAIN_WEB] Content filter compile skipped: %s\n",
                err ? err->message : "unknown");
        if (err) g_error_free(err);
        return;
    }
    if (g_app.active_filter) webkit_user_content_filter_unref(g_app.active_filter);
    g_app.active_filter = flt;
    apply_filter_to_ucm(g_app.ucm_default);
    fprintf(stderr, "[KAIN_WEB] Declarative content filter active\n");
}

static void init_content_filter(void) {
    const char *home = getenv("HOME");
    if (!home || !home[0]) home = "/tmp";
    char store_dir[512];
    snprintf(store_dir, sizeof(store_dir), "%s/.cache/kain/web/filters", home);
    mkdir_p(store_dir, 0755);

    g_app.filter_store = webkit_user_content_filter_store_new(store_dir);

    char filter_path[512];
    if (resolve_asset_path("content_filter.json", filter_path, sizeof(filter_path))) {
        GFile *gf = g_file_new_for_path(filter_path);
        webkit_user_content_filter_store_save_from_file(
            g_app.filter_store, "kain-tracker-block", gf, NULL, on_filter_saved, NULL);
        g_object_unref(gf);
    }
}

/* ── Downloads with SHA-256 ────────────────────────────────────────────── */

typedef struct {
    char url[1024];
    char filename[256];
    char dest_path[1024];
} DownloadCtx;

static void on_download_finished(WebKitDownload *dl, gpointer user_data) {
    (void)dl;
    DownloadCtx *ctx = (DownloadCtx *)user_data;
    char sha[80] = {0};
    gint64 bytes = 0;
    compute_file_sha256(ctx->dest_path, sha, sizeof(sha), &bytes);
    db_add_download(ctx->url, ctx->filename, ctx->dest_path, bytes, sha, "completed");

    char msg[512];
    snprintf(msg, sizeof(msg), "Downloaded %s (%lld bytes, SHA-256: %.12s...)",
             ctx->filename, (long long)bytes, sha);
    show_infobar_message(msg, NULL, "Dismiss");
    g_free(ctx);
}

static void on_download_failed(WebKitDownload *dl, GError *err, gpointer user_data) {
    (void)dl;
    DownloadCtx *ctx = (DownloadCtx *)user_data;
    db_add_download(ctx->url, ctx->filename, ctx->dest_path, 0, "", "failed");
    char msg[512];
    snprintf(msg, sizeof(msg), "Download failed (%s): %s",
             ctx->filename, err ? err->message : "error");
    show_infobar_message(msg, NULL, "Dismiss");
    g_free(ctx);
}

static gboolean on_download_decide_dest(WebKitDownload *dl, gchar *suggested_filename, gpointer user_data) {
    DownloadCtx *ctx = (DownloadCtx *)user_data;
    const char *raw_name = (suggested_filename && *suggested_filename) ? suggested_filename : "download.bin";
    const char *slash = strrchr(raw_name, '/');
    if (slash) raw_name = slash + 1;
    snprintf(ctx->filename, sizeof(ctx->filename), "%s", raw_name);
    snprintf(ctx->dest_path, sizeof(ctx->dest_path), "%s/%s", g_app.downloads_dir, ctx->filename);

    char dest_uri[1200];
    snprintf(dest_uri, sizeof(dest_uri), "file://%s", ctx->dest_path);
    webkit_download_set_destination(dl, dest_uri);
    return TRUE;
}

static void on_download_started(WebKitWebContext *wc, WebKitDownload *dl, gpointer user_data) {
    (void)wc; (void)user_data;
    DownloadCtx *ctx = g_new0(DownloadCtx, 1);
    WebKitURIRequest *req = webkit_download_get_request(dl);
    if (req && webkit_uri_request_get_uri(req)) {
        snprintf(ctx->url, sizeof(ctx->url), "%s", webkit_uri_request_get_uri(req));
    }
    g_signal_connect(dl, "decide-destination", G_CALLBACK(on_download_decide_dest), ctx);
    g_signal_connect(dl, "finished", G_CALLBACK(on_download_finished), ctx);
    g_signal_connect(dl, "failed", G_CALLBACK(on_download_failed), ctx);
}

/* ── Permissions (kain-portal) ─────────────────────────────────────────── */

static gboolean on_permission_request(WebKitWebView *wv, WebKitPermissionRequest *req, gpointer user_data) {
    (void)wv; (void)user_data;
    const char *cap = NULL;
    if (WEBKIT_IS_USER_MEDIA_PERMISSION_REQUEST(req)) {
        WebKitUserMediaPermissionRequest *um = WEBKIT_USER_MEDIA_PERMISSION_REQUEST(req);
        cap = webkit_user_media_permission_is_for_video_device(um) ? "camera" : "microphone";
    } else if (WEBKIT_IS_GEOLOCATION_PERMISSION_REQUEST(req)) {
        cap = "location";
    } else if (WEBKIT_IS_NOTIFICATION_PERMISSION_REQUEST(req)) {
        cap = "notifications";
    }

    if (!cap) {
        webkit_permission_request_deny(req);
        return TRUE;
    }

    char sock_req[128], sock_resp[256] = {0};
    snprintf(sock_req, sizeof(sock_req), "CHECK %s %s\n", KAIN_WEB_APP_ID, cap);
    if (unix_sock_exchange(portal_sock_path(), sock_req, sock_resp, sizeof(sock_resp)) == 0) {
        if (strncmp(sock_resp, "ALLOW", 5) == 0) {
            webkit_permission_request_allow(req);
            return TRUE;
        }
        if (strstr(sock_resp, "lockdown_active") != NULL) {
            webkit_permission_request_deny(req);
            show_infobar_message("Permission denied: Device Lockdown is active.", NULL, "Dismiss");
            return TRUE;
        }
    }

    if (is_lockdown_active()) {
        webkit_permission_request_deny(req);
        show_infobar_message("Permission denied: Device Lockdown is active.", NULL, "Dismiss");
        return TRUE;
    }

    if (g_app.pending_perm_req) {
        webkit_permission_request_deny(g_app.pending_perm_req);
        g_object_unref(g_app.pending_perm_req);
    }
    g_app.pending_perm_req = g_object_ref(req);
    snprintf(g_app.pending_perm_cap, sizeof(g_app.pending_perm_cap), "%s", cap);

    char prompt[256];
    snprintf(prompt, sizeof(prompt), "Site requests '%s' access via kain-portal.", cap);
    show_infobar_message(prompt, "Allow & Remember", "Deny");
    return TRUE;
}

/* ── Policy / HTTPS-First & Navigation ─────────────────────────────────── */

static gboolean on_decide_policy(WebKitWebView *wv, WebKitPolicyDecision *decision,
                                 WebKitPolicyDecisionType type, gpointer user_data) {
    (void)user_data;
    if (type != WEBKIT_POLICY_DECISION_TYPE_NAVIGATION_ACTION &&
        type != WEBKIT_POLICY_DECISION_TYPE_NEW_WINDOW_ACTION) {
        return FALSE;
    }
    WebKitNavigationPolicyDecision *np = WEBKIT_NAVIGATION_POLICY_DECISION(decision);
    WebKitNavigationAction *act = webkit_navigation_policy_decision_get_navigation_action(np);
    WebKitURIRequest *req = webkit_navigation_action_get_request(act);
    const char *uri = req ? webkit_uri_request_get_uri(req) : NULL;
    if (!uri) return FALSE;

    if (type == WEBKIT_POLICY_DECISION_TYPE_NEW_WINDOW_ACTION) {
        webkit_policy_decision_ignore(decision);
        TabMeta *tm = get_tab_meta(wv);
        add_tab(uri, tm ? tm->is_private : false);
        return TRUE;
    }

    if (strcmp(uri, "about:kain") == 0 || strncmp(uri, "kain://", 7) == 0) {
        webkit_policy_decision_ignore(decision);
        load_target(wv, uri);
        return TRUE;
    }

    if (g_app.https_first && strncmp(uri, "http://", 7) == 0) {
        char host[128];
        extract_host(uri, host, sizeof(host));
        if (host[0] && !is_http_host_allowed(host)) {
            char upgraded[1024];
            snprintf(upgraded, sizeof(upgraded), "https://%s", uri + 7);
            snprintf(g_app.pending_https_fallback_uri, sizeof(g_app.pending_https_fallback_uri), "%s", uri);
            webkit_policy_decision_ignore(decision);
            webkit_web_view_load_uri(wv, upgraded);
            return TRUE;
        }
    }

    return FALSE;
}

/* ── WebView Lifecycle Signals ─────────────────────────────────────────── */

static void on_title_changed(WebKitWebView *wv, GParamSpec *pspec, gpointer user_data) {
    (void)pspec;
    GtkLabel *tab_lbl = GTK_LABEL(user_data);
    const char *t = webkit_web_view_get_title(wv);
    if (t && *t) {
        char buf[32];
        snprintf(buf, sizeof(buf), "%.22s%s", t, strlen(t) > 22 ? "..." : "");
        gtk_label_set_text(tab_lbl, buf);
    }
    if (wv == current_webview() && t && *t) {
        char wtitle[256];
        snprintf(wtitle, sizeof(wtitle), "%s — %s", t, KAIN_WEB_TITLE);
        gtk_window_set_title(GTK_WINDOW(g_app.win), wtitle);
    }
}

static void on_progress_changed(WebKitWebView *wv, GParamSpec *pspec, gpointer user_data) {
    (void)pspec; (void)user_data;
    if (wv != current_webview() || !g_app.progress) return;
    double p = webkit_web_view_get_estimated_load_progress(wv);
    gtk_progress_bar_set_fraction(GTK_PROGRESS_BAR(g_app.progress), p);
    if (p >= 1.0 || p <= 0.0) gtk_widget_hide(g_app.progress);
    else gtk_widget_show(g_app.progress);
}

static void on_load_changed(WebKitWebView *wv, WebKitLoadEvent ev, gpointer user_data) {
    (void)user_data;
    if (ev == WEBKIT_LOAD_STARTED) {
        if (g_app.progress && wv == current_webview()) {
            gtk_progress_bar_set_fraction(GTK_PROGRESS_BAR(g_app.progress), 0.1);
            gtk_widget_show(g_app.progress);
        }
    } else if (ev == WEBKIT_LOAD_COMMITTED && wv == current_webview() && g_app.entry) {
        const char *uri = webkit_web_view_get_uri(wv);
        if (uri) gtk_entry_set_text(GTK_ENTRY(g_app.entry), uri);
    } else if (ev == WEBKIT_LOAD_FINISHED) {
        if (g_app.progress && wv == current_webview()) gtk_widget_hide(g_app.progress);
        const char *uri = webkit_web_view_get_uri(wv);
        const char *title = webkit_web_view_get_title(wv);
        TabMeta *tm = get_tab_meta(wv);
        if (uri && (!tm || !tm->is_private)) {
            db_add_history(uri, title);
        }
        g_app.pending_https_fallback_uri[0] = '\0';
        fprintf(stderr, "[KAIN_WEB] LOAD_FINISHED uri=%s title=%s\n",
                uri ? uri : "(null)", title ? title : "(null)");
        fflush(stderr);
    }
}

static gboolean on_load_failed(WebKitWebView *wv, WebKitLoadEvent ev, gchar *uri, GError *err, gpointer d) {
    (void)wv; (void)ev; (void)d;
    fprintf(stderr, "[KAIN_WEB] LOAD_FAILED uri=%s err=%s\n", uri ? uri : "?", err ? err->message : "?");
    fflush(stderr);
    if (g_app.https_first && uri && strncmp(uri, "https://", 8) == 0 &&
        g_app.pending_https_fallback_uri[0] != '\0') {
        char msg[512];
        snprintf(msg, sizeof(msg),
            "HTTPS-First upgrade failed for %s (%s). Proceed over insecure HTTP?",
            uri, err ? err->message : "connection error");
        show_infobar_message(msg, "Proceed over HTTP", "Stay Safe");
    }
    return FALSE;
}

static void on_web_terminated(WebKitWebView *wv, WebKitWebProcessTerminationReason reason, gpointer d) {
    (void)d;
    fprintf(stderr, "[KAIN_WEB] WEB_PROCESS_TERMINATED reason=%d\n", (int)reason);
    fflush(stderr);
    g_app.pending_crashed_wv = wv;
    show_infobar_message("Web process terminated unexpectedly. Sandbox isolated the crash.", "Reload Tab", "Dismiss");
}

static gboolean on_webview_gesture(GtkWidget *w, GdkEvent *ev, gpointer d) {
    (void)ev; (void)d;
    WebKitWebView *wv = WEBKIT_WEB_VIEW(w);
    TabMeta *tm = get_tab_meta(wv);
    if (tm && !tm->gesture_unlocked) {
        tm->gesture_unlocked = true;
        WebKitSettings *st = webkit_web_view_get_settings(wv);
        webkit_settings_set_media_playback_requires_user_gesture(st, FALSE);
    }
    return FALSE;
}

/* ── Navigation & Target Loader ────────────────────────────────────────── */

static void load_target(WebKitWebView *wv, const char *input) {
    if (!wv || !input || !*input) return;
    if (strcmp(input, "about:kain") == 0) {
        load_internal_html_file(wv, "about.html", "about:kain", EMBEDDED_ABOUT_HTML);
        if (g_app.entry && wv == current_webview()) gtk_entry_set_text(GTK_ENTRY(g_app.entry), "about:kain");
        return;
    }
    if (strcmp(input, "kain://newtab") == 0) {
        load_internal_html_file(wv, "newtab.html", "kain://newtab", EMBEDDED_ABOUT_HTML);
        if (g_app.entry && wv == current_webview()) gtk_entry_set_text(GTK_ENTRY(g_app.entry), "kain://newtab");
        return;
    }
    if (strcmp(input, "kain://media") == 0) {
        load_internal_html_file(wv, "media_test.html", "kain://media", EMBEDDED_ABOUT_HTML);
        return;
    }
    if (strcmp(input, "kain://bookmarks") == 0) {
        render_bookmarks_page(wv);
        return;
    }
    if (strcmp(input, "kain://history") == 0) {
        render_history_page(wv);
        return;
    }
    if (strcmp(input, "kain://downloads") == 0) {
        render_downloads_page(wv);
        return;
    }
    if (strcmp(input, "kain://settings") == 0) {
        render_settings_page(wv);
        return;
    }

    if (strncmp(input, "http://", 7) == 0 || strncmp(input, "https://", 8) == 0 ||
        strncmp(input, "file://", 7) == 0) {
        if (g_app.https_first && strncmp(input, "http://", 7) == 0) {
            char host[128];
            extract_host(input, host, sizeof(host));
            if (host[0] && !is_http_host_allowed(host)) {
                char upgraded[1024];
                snprintf(upgraded, sizeof(upgraded), "https://%s", input + 7);
                snprintf(g_app.pending_https_fallback_uri, sizeof(g_app.pending_https_fallback_uri), "%s", input);
                webkit_web_view_load_uri(wv, upgraded);
                return;
            }
        }
        webkit_web_view_load_uri(wv, input);
    } else if (strchr(input, '.') != NULL && strchr(input, ' ') == NULL) {
        char url[1024];
        snprintf(url, sizeof(url), "https://%s", input);
        webkit_web_view_load_uri(wv, url);
    } else {
        char *esc = g_uri_escape_string(input, NULL, TRUE);
        char url[1024];
        snprintf(url, sizeof(url), "https://duckduckgo.com/?q=%s", esc ? esc : "");
        g_free(esc);
        webkit_web_view_load_uri(wv, url);
    }
}

/* ── Tab Management ────────────────────────────────────────────────────── */

static void on_close_tab(GtkButton *btn, gpointer page_widget) {
    (void)btn;
    if (gtk_notebook_get_n_pages(g_app.notebook) <= 1) return;
    int idx = gtk_notebook_page_num(g_app.notebook, GTK_WIDGET(page_widget));
    if (idx >= 0) gtk_notebook_remove_page(g_app.notebook, idx);
}

static void add_tab(const char *initial_url, bool is_private) {
    WebKitWebContext *ctx = is_private ? g_app.ctx_ephemeral : g_app.ctx_default;

    WebKitSettings *settings = webkit_settings_new();
    webkit_settings_set_enable_javascript(settings, TRUE);
    webkit_settings_set_enable_webgl(settings, FALSE);
    webkit_settings_set_enable_mediasource(settings, TRUE);
    webkit_settings_set_enable_media_stream(settings, TRUE);
    webkit_settings_set_media_playback_allows_inline(settings, TRUE);
    webkit_settings_set_media_playback_requires_user_gesture(settings, TRUE);
    webkit_settings_set_javascript_can_access_clipboard(settings, FALSE);

    if (access("/run/kain-sw-renderer", F_OK) == 0) {
        webkit_settings_set_hardware_acceleration_policy(
            settings, WEBKIT_HARDWARE_ACCELERATION_POLICY_NEVER);
    } else {
        webkit_settings_set_hardware_acceleration_policy(
            settings, WEBKIT_HARDWARE_ACCELERATION_POLICY_ON_DEMAND);
    }

    WebKitUserContentManager *ucm = g_app.ucm_default;
    if (is_private) {
        ucm = webkit_user_content_manager_new();
        apply_filter_to_ucm(ucm);
    }

    GtkWidget *wv = GTK_WIDGET(g_object_new(WEBKIT_TYPE_WEB_VIEW,
        "web-context", ctx,
        "settings", settings,
        "user-content-manager", ucm,
        NULL));
    g_object_unref(settings);
    if (is_private) g_object_unref(ucm);

    GtkWidget *tab_box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    GtkWidget *lbl = gtk_label_new(is_private ? "[Private] KAIN Web" : "KAIN Web");
    GtkWidget *close_btn = gtk_button_new_with_label("x");
    gtk_widget_set_name(close_btn, "kain-tab-close");
    gtk_box_pack_start(GTK_BOX(tab_box), lbl, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(tab_box), close_btn, FALSE, FALSE, 0);
    gtk_widget_show_all(tab_box);

    TabMeta *tm = g_new0(TabMeta, 1);
    tm->wv = WEBKIT_WEB_VIEW(wv);
    tm->tab_box = tab_box;
    tm->tab_lbl = lbl;
    tm->close_btn = close_btn;
    tm->is_private = is_private;
    g_object_set_data_full(G_OBJECT(wv), "kain-tab-meta", tm, g_free);

    g_signal_connect(wv, "notify::title", G_CALLBACK(on_title_changed), lbl);
    g_signal_connect(wv, "notify::estimated-load-progress", G_CALLBACK(on_progress_changed), NULL);
    g_signal_connect(wv, "load-changed", G_CALLBACK(on_load_changed), NULL);
    g_signal_connect(wv, "load-failed", G_CALLBACK(on_load_failed), NULL);
    g_signal_connect(wv, "web-process-terminated", G_CALLBACK(on_web_terminated), NULL);
    g_signal_connect(wv, "permission-request", G_CALLBACK(on_permission_request), NULL);
    g_signal_connect(wv, "decide-policy", G_CALLBACK(on_decide_policy), NULL);
    g_signal_connect(wv, "button-press-event", G_CALLBACK(on_webview_gesture), NULL);
    g_signal_connect(wv, "key-press-event", G_CALLBACK(on_webview_gesture), NULL);
    g_signal_connect(close_btn, "clicked", G_CALLBACK(on_close_tab), wv);

    int idx = gtk_notebook_append_page(g_app.notebook, wv, tab_box);
    gtk_widget_show_all(wv);
    gtk_notebook_set_current_page(g_app.notebook, idx);
    load_target(WEBKIT_WEB_VIEW(wv), initial_url ? initial_url : "about:kain");
}

/* ── Actions: Reader Mode, Find, Zoom, Print, Vault, PWA ───────────────── */

static void eval_js(WebKitWebView *wv, const char *script, GAsyncReadyCallback cb, gpointer data) {
    if (!wv || !script) return;
#if WEBKIT_CHECK_VERSION(2,40,0)
    webkit_web_view_evaluate_javascript(wv, script, -1, NULL, NULL, NULL, cb, data);
#else
    webkit_web_view_run_javascript(wv, script, NULL, cb, data);
#endif
}

static void on_reader_mode(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    WebKitWebView *wv = current_webview();
    if (!wv) return;
    const char *js =
        "(function(){"
        "var old=document.getElementById('kain-reader-overlay');"
        "if(old){old.remove();return;}"
        "var main=document.querySelector('article,main,[role=\"main\"]')||document.body;"
        "var txt=main?main.innerText:'';"
        "var ov=document.createElement('div');"
        "ov.id='kain-reader-overlay';"
        "ov.style.cssText='position:fixed;inset:0;z-index:999999;overflow:auto;background:#070A12;color:#F5F3FF;padding:36px 20px;font:17px/1.7 Georgia,serif;';"
        "var box=document.createElement('div');"
        "box.style.cssText='max-width:740px;margin:0 auto;background:#0E1424;border:1px solid #243356;border-radius:12px;padding:28px;';"
        "var h=document.createElement('h1');"
        "h.textContent=document.title||'Reader Mode — KAIN Web';"
        "h.style.cssText='color:#00F0FF;margin-top:0;font-family:sans-serif;';"
        "var p=document.createElement('pre');"
        "p.textContent=txt;"
        "p.style.cssText='white-space:pre-wrap;font:inherit;margin:0;';"
        "box.appendChild(h);box.appendChild(p);ov.appendChild(box);document.body.appendChild(ov);"
        "})();";
    eval_js(wv, js, NULL, NULL);
}

static void on_find_changed(GtkSearchEntry *se, gpointer d) {
    (void)d;
    WebKitWebView *wv = current_webview();
    if (!wv) return;
    const char *txt = gtk_entry_get_text(GTK_ENTRY(se));
    WebKitFindController *fc = webkit_web_view_get_find_controller(wv);
    if (txt && *txt) {
        webkit_find_controller_search(fc, txt, WEBKIT_FIND_OPTIONS_CASE_INSENSITIVE | WEBKIT_FIND_OPTIONS_WRAP_AROUND, 256);
    } else {
        webkit_find_controller_search_finish(fc);
    }
}

static void on_find_next(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    if (current_webview()) webkit_find_controller_search_next(webkit_web_view_get_find_controller(current_webview()));
}

static void on_find_prev(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    if (current_webview()) webkit_find_controller_search_previous(webkit_web_view_get_find_controller(current_webview()));
}

static void on_find_close(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    if (current_webview()) webkit_find_controller_search_finish(webkit_web_view_get_find_controller(current_webview()));
    gtk_widget_hide(g_app.find_bar);
}

static void toggle_find_bar(void) {
    if (gtk_widget_get_visible(g_app.find_bar)) {
        on_find_close(NULL, NULL);
    } else {
        gtk_widget_show_all(g_app.find_bar);
        gtk_widget_grab_focus(g_app.find_entry);
    }
}

static void adjust_zoom(double delta, bool reset) {
    WebKitWebView *wv = current_webview();
    if (!wv) return;
    double z = reset ? 1.0 : (webkit_web_view_get_zoom_level(wv) + delta);
    if (z < 0.5) z = 0.5;
    if (z > 3.0) z = 3.0;
    webkit_web_view_set_zoom_level(wv, z);
}

static void on_pwa_js_done(GObject *src, GAsyncResult *res, gpointer d) {
    (void)d;
    GError *err = NULL;
    char *json_str = NULL;
#if WEBKIT_CHECK_VERSION(2,40,0)
    JSCValue *val = webkit_web_view_evaluate_javascript_finish(WEBKIT_WEB_VIEW(src), res, &err);
    if (val) {
        if (jsc_value_is_string(val)) json_str = jsc_value_to_string(val);
        g_object_unref(val);
    }
#else
    WebKitJavascriptResult *jr = webkit_web_view_run_javascript_finish(WEBKIT_WEB_VIEW(src), res, &err);
    if (jr) {
        JSCValue *val = webkit_javascript_result_get_js_value(jr);
        if (val && jsc_value_is_string(val)) json_str = jsc_value_to_string(val);
        webkit_javascript_result_unref(jr);
    }
#endif
    if (err) g_error_free(err);

    const char *uri = webkit_web_view_get_uri(WEBKIT_WEB_VIEW(src));
    const char *title = webkit_web_view_get_title(WEBKIT_WEB_VIEW(src));
    char app_name[128];
    snprintf(app_name, sizeof(app_name), "%s", (json_str && *json_str) ? json_str : ((title && *title) ? title : "KAIN Web App"));
    g_free(json_str);

    char slug[64];
    size_t j = 0;
    for (size_t i = 0; app_name[i] && j + 1 < sizeof(slug); i++) {
        char c = (char)tolower((unsigned char)app_name[i]);
        slug[j++] = isalnum((unsigned char)c) ? c : '-';
    }
    slug[j] = '\0';
    if (j == 0) snprintf(slug, sizeof(slug), "app");

    const char *home = getenv("HOME");
    if (!home || !home[0]) home = "/tmp";
    char apps_dir[512], desktop_path[600];
    snprintf(apps_dir, sizeof(apps_dir), "%s/.local/share/applications", home);
    mkdir_p(apps_dir, 0755);
    snprintf(desktop_path, sizeof(desktop_path), "%s/kain-pwa-%s.desktop", apps_dir, slug);

    FILE *f = fopen(desktop_path, "w");
    if (f) {
        fprintf(f,
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=%s\n"
            "Comment=Installed via KAIN Web\n"
            "Exec=/usr/bin/kain-web --app=%s\n"
            "Icon=applications-internet\n"
            "Terminal=false\n"
            "Categories=Network;WebBrowser;\n",
            app_name, uri ? uri : "about:kain");
        fclose(f);
        char msg[700];
        snprintf(msg, sizeof(msg), "Installed PWA shortcut: %s", desktop_path);
        show_infobar_message(msg, NULL, "Dismiss");
    } else {
        show_infobar_message("Failed to write PWA desktop entry.", NULL, "Dismiss");
    }
}

static void install_current_pwa(void) {
    WebKitWebView *wv = current_webview();
    if (!wv) return;
    const char *js =
        "(async function(){"
        "var lk=document.querySelector('link[rel=\"manifest\"]');"
        "if(lk&&lk.href){try{var r=await fetch(lk.href);var j=await r.json();return j.name||j.short_name||document.title;}catch(e){}}"
        "return document.title||'KAIN Web App';"
        "})();";
    eval_js(wv, js, on_pwa_js_done, NULL);
}

static void on_vault_clicked(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    if (!authd_is_unlocked()) {
        show_infobar_message("Credential Vault Locked (kain-authd locked or Lockdown active).", NULL, "Dismiss");
        return;
    }
    WebKitWebView *wv = current_webview();
    const char *uri = wv ? webkit_web_view_get_uri(wv) : "";
    char host[128];
    extract_host(uri, host, sizeof(host));
    if (!host[0]) snprintf(host, sizeof(host), "default");

    GtkWidget *dlg = gtk_dialog_new_with_buttons("KAIN Web Credential Vault",
        GTK_WINDOW(g_app.win), GTK_DIALOG_MODAL,
        "Unseal & Autofill", 1,
        "Seal Current", 2,
        "Cancel", GTK_RESPONSE_CANCEL, NULL);
    GtkWidget *box = gtk_dialog_get_content_area(GTK_DIALOG(dlg));
    GtkWidget *lbl = gtk_label_new(host);
    GtkWidget *user_e = gtk_entry_new();
    GtkWidget *pass_e = gtk_entry_new();
    gtk_entry_set_placeholder_text(GTK_ENTRY(user_e), "Username");
    gtk_entry_set_placeholder_text(GTK_ENTRY(pass_e), "Password");
    gtk_entry_set_visibility(GTK_ENTRY(pass_e), FALSE);
    gtk_box_pack_start(GTK_BOX(box), lbl, FALSE, FALSE, 4);
    gtk_box_pack_start(GTK_BOX(box), user_e, FALSE, FALSE, 4);
    gtk_box_pack_start(GTK_BOX(box), pass_e, FALSE, FALSE, 4);
    gtk_widget_show_all(box);

    int resp = gtk_dialog_run(GTK_DIALOG(dlg));
    char vault_key[192];
    snprintf(vault_key, sizeof(vault_key), "kain-web:%s", host);

    if (resp == 2) {
        const char *u = gtk_entry_get_text(GTK_ENTRY(user_e));
        const char *p = gtk_entry_get_text(GTK_ENTRY(pass_e));
        char secret[1024];
        snprintf(secret, sizeof(secret), "%s\t%s", u, p);
        if (authd_vault_seal(vault_key, secret)) {
            show_infobar_message("Credential sealed in kain-authd vault.", NULL, "Dismiss");
        } else {
            show_infobar_message("Vault seal failed.", NULL, "Dismiss");
        }
    } else if (resp == 1 && wv) {
        char secret[1024] = {0};
        if (authd_vault_unseal(vault_key, secret, sizeof(secret))) {
            char *tab = strchr(secret, '\t');
            const char *u = secret;
            const char *p = "";
            if (tab) { *tab = '\0'; p = tab + 1; }
            char eu[256], ep[256], js[1024];
            json_escape(u, eu, sizeof(eu));
            json_escape(p, ep, sizeof(ep));
            snprintf(js, sizeof(js),
                "(function(){var u=document.querySelector('input[type=\"email\"],input[type=\"text\"]');"
                "var p=document.querySelector('input[type=\"password\"]');"
                "if(u)u.value=\"%s\";if(p)p.value=\"%s\";})();", eu, ep);
            eval_js(wv, js, NULL, NULL);
            show_infobar_message("Credential unsealed from kain-authd.", NULL, "Dismiss");
        } else {
            show_infobar_message("No sealed credential found for this host.", NULL, "Dismiss");
        }
    }
    gtk_widget_destroy(dlg);
}

/* ── Toolbar & Menu Callbacks ──────────────────────────────────────────── */

static void on_url_activate(GtkEntry *entry, gpointer user_data) {
    (void)user_data;
    load_target(current_webview(), gtk_entry_get_text(entry));
}

static void on_back(GtkButton *b, gpointer d) { (void)b; (void)d; if (current_webview()) webkit_web_view_go_back(current_webview()); }
static void on_fwd(GtkButton *b, gpointer d) { (void)b; (void)d; if (current_webview()) webkit_web_view_go_forward(current_webview()); }
static void on_reload(GtkButton *b, gpointer d) { (void)b; (void)d; if (current_webview()) webkit_web_view_reload(current_webview()); }
static void on_home(GtkButton *b, gpointer d) { (void)b; (void)d; if (current_webview()) load_target(current_webview(), "kain://newtab"); }
static void on_new_tab(GtkButton *b, gpointer d) { (void)b; (void)d; add_tab("kain://newtab", g_app.private_mode); }
static void on_new_private_tab(GtkButton *b, gpointer d) { (void)b; (void)d; add_tab("about:kain", true); }

static void on_bookmark_clicked(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    WebKitWebView *wv = current_webview();
    if (!wv) return;
    const char *uri = webkit_web_view_get_uri(wv);
    const char *title = webkit_web_view_get_title(wv);
    if (uri && *uri) {
        db_add_bookmark(uri, title);
        show_infobar_message("Bookmarked page in SQLite store.", NULL, "Dismiss");
    }
}

static void on_shield_clicked(GtkButton *b, gpointer d) {
    (void)b; (void)d;
    g_app.tracker_block = !g_app.tracker_block;
    db_set_setting("tracker_block", g_app.tracker_block ? "1" : "0");
    apply_filter_to_ucm(g_app.ucm_default);
    gtk_button_set_label(GTK_BUTTON(g_app.btn_shield), g_app.tracker_block ? "Shield:ON" : "Shield:OFF");
    show_infobar_message(g_app.tracker_block ? "Ad & Tracker Blocker enabled." : "Ad & Tracker Blocker paused.", NULL, "Dismiss");
}

static void on_menu_item_bookmarks(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; add_tab("kain://bookmarks", false); }
static void on_menu_item_history(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; add_tab("kain://history", false); }
static void on_menu_item_downloads(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; add_tab("kain://downloads", false); }
static void on_menu_item_settings(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; add_tab("kain://settings", false); }
static void on_menu_item_about(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; add_tab("about:kain", false); }
static void on_menu_item_find(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; toggle_find_bar(); }
static void on_menu_item_zoom_in(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; adjust_zoom(0.15, false); }
static void on_menu_item_zoom_out(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; adjust_zoom(-0.15, false); }
static void on_menu_item_zoom_reset(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; adjust_zoom(0.0, true); }
static void on_menu_item_pwa(GtkMenuItem *mi, gpointer d) { (void)mi; (void)d; install_current_pwa(); }
static void on_menu_item_print(GtkMenuItem *mi, gpointer d) {
    (void)mi; (void)d;
    WebKitWebView *wv = current_webview();
    if (!wv) return;
    WebKitPrintOperation *op = webkit_print_operation_new(wv);
    webkit_print_operation_run_dialog(op, GTK_WINDOW(g_app.win));
    g_object_unref(op);
}

static void on_menu_btn_clicked(GtkButton *b, gpointer menu_ptr) {
    (void)b;
    gtk_menu_popup_at_widget(GTK_MENU(menu_ptr), GTK_WIDGET(b),
        GDK_GRAVITY_SOUTH_EAST, GDK_GRAVITY_NORTH_EAST, NULL);
}

static void on_switch_page(GtkNotebook *nb, GtkWidget *page, guint num, gpointer d) {
    (void)nb; (void)num; (void)d;
    WebKitWebView *wv = WEBKIT_WEB_VIEW(page);
    const char *uri = webkit_web_view_get_uri(wv);
    const char *title = webkit_web_view_get_title(wv);
    if (g_app.entry && uri) gtk_entry_set_text(GTK_ENTRY(g_app.entry), uri);
    if (g_app.win) {
        char wtitle[256];
        if (title && *title) snprintf(wtitle, sizeof(wtitle), "%s — %s", title, KAIN_WEB_TITLE);
        else snprintf(wtitle, sizeof(wtitle), "%s", KAIN_WEB_TITLE);
        gtk_window_set_title(GTK_WINDOW(g_app.win), wtitle);
    }
}

static gboolean on_key_press(GtkWidget *w, GdkEventKey *ev, gpointer d) {
    (void)w; (void)d;
    if ((ev->state & GDK_CONTROL_MASK) != 0) {
        switch (ev->keyval) {
            case GDK_KEY_t: case GDK_KEY_T: add_tab("kain://newtab", g_app.private_mode); return TRUE;
            case GDK_KEY_n: case GDK_KEY_N: add_tab("about:kain", true); return TRUE;
            case GDK_KEY_f: case GDK_KEY_F: toggle_find_bar(); return TRUE;
            case GDK_KEY_l: case GDK_KEY_L: gtk_widget_grab_focus(g_app.entry); return TRUE;
            case GDK_KEY_plus: case GDK_KEY_equal: adjust_zoom(0.15, false); return TRUE;
            case GDK_KEY_minus: adjust_zoom(-0.15, false); return TRUE;
            case GDK_KEY_0: adjust_zoom(0.0, true); return TRUE;
            case GDK_KEY_p: case GDK_KEY_P: on_menu_item_print(NULL, NULL); return TRUE;
        }
    }
    return FALSE;
}

/* ── Obsidian Neon GTK3 CSS ────────────────────────────────────────────── */

static void apply_obsidian_neon_css(void) {
    GtkCssProvider *css = gtk_css_provider_new();
    const char *css_data =
        "window, box, headerbar { background-color: #070A12; background-image: none; color: #F5F3FF; }"
        "notebook { background-color: #070A12; background-image: none; border: none; }"
        "notebook > header { background-color: #0E1424; background-image: none; border-bottom: 1px solid #243356; padding: 2px 4px 0 4px; }"
        "notebook > header.top { background-color: #0E1424; background-image: none; border-bottom: 1px solid #243356; }"
        "notebook > header > tabs { background-color: #0E1424; background-image: none; }"
        "notebook > header > tabs > tab { background-color: #131B2E; background-image: none; color: #C4C9DB; border: 1px solid #243356; border-bottom: none; border-radius: 8px 8px 0 0; padding: 4px 10px; margin-right: 4px; min-height: 32px; box-shadow: none; }"
        "notebook > header > tabs > tab:hover { background-color: #1A243D; color: #F5F3FF; }"
        "notebook > header > tabs > tab:checked { background-color: #070A12; background-image: none; color: #00F0FF; border-color: #00F0FF; border-top: 2px solid #00F0FF; }"
        "notebook > header > tabs > tab label { color: inherit; font-size: 12px; }"
        "notebook > header > tabs > tab button { min-width: 22px; min-height: 22px; padding: 0 4px; border-radius: 6px; background-color: transparent; border: 1px solid transparent; color: #C4C9DB; }"
        "notebook > header > tabs > tab button:hover { background-color: #243356; color: #FB7185; }"
        "button { background-color: #131B2E; background-image: none; color: #F5F3FF; border: 1px solid #243356; border-radius: 8px; padding: 4px 10px; min-height: 32px; box-shadow: none; text-shadow: none; }"
        "button:hover { background-color: #1A243D; border-color: #00F0FF; color: #00F0FF; }"
        "button:active { background-color: #12314A; }"
        "entry { background-color: #0E1424; background-image: none; color: #F5F3FF; border: 1px solid #243356; border-radius: 8px; padding: 4px 10px; min-height: 32px; caret-color: #00F0FF; }"
        "entry:focus { border-color: #00F0FF; }"
        "progressbar, progressbar trough { background-color: #0E1424; min-height: 3px; border: none; }"
        "progressbar progress { background-color: #00F0FF; background-image: none; min-height: 3px; }"
        "menu, popover { background-color: #0E1424; background-image: none; color: #F5F3FF; border: 1px solid #243356; }"
        "menuitem { background-color: #0E1424; color: #F5F3FF; padding: 6px 12px; }"
        "menuitem:hover { background-color: #1A243D; color: #00F0FF; }"
        "#kain-infobar { background-color: #131B2E; border-bottom: 1px solid #00F0FF; padding: 6px 10px; }"
        "#kain-findbar { background-color: #0E1424; border-bottom: 1px solid #243356; padding: 4px 8px; }";

    gtk_css_provider_load_from_data(css, css_data, -1, NULL);
    gtk_style_context_add_provider_for_screen(gdk_screen_get_default(),
        GTK_STYLE_PROVIDER(css), GTK_STYLE_PROVIDER_PRIORITY_USER);
    g_object_unref(css);
}

/* ── Main Entrypoint ───────────────────────────────────────────────────── */

static void configure_web_context(WebKitWebContext *ctx, bool is_ephemeral) {
#if WEBKIT_CHECK_VERSION(2,26,0)
    webkit_web_context_set_sandbox_enabled(ctx, TRUE);
    webkit_web_context_add_path_to_sandbox(ctx, KAIN_WEB_UI_DIR, TRUE);
    webkit_web_context_add_path_to_sandbox(ctx, "apps/web", TRUE);
#endif

    /* Spellchecking (en_US, ta_IN, hi_IN) */
    webkit_web_context_set_spell_checking_enabled(ctx, TRUE);
    const gchar *langs[] = { "en_US", "ta_IN", "hi_IN", NULL };
    webkit_web_context_set_spell_checking_languages(ctx, langs);

    g_signal_connect(ctx, "download-started", G_CALLBACK(on_download_started), NULL);
    if (!is_ephemeral) {
        WebKitCookieManager *cm = webkit_web_context_get_cookie_manager(ctx);
        if (cm) {
            webkit_cookie_manager_set_accept_policy(cm, WEBKIT_COOKIE_POLICY_ACCEPT_NO_THIRD_PARTY);
        }
    }
}

int main(int argc, char **argv) {
    if (!getenv("GDK_BACKEND")) setenv("GDK_BACKEND", "wayland", 0);
    setenv("GDK_GL", "gles", 0);
    if (access("/run/kain-sw-renderer", F_OK) == 0) {
        setenv("WEBKIT_DISABLE_COMPOSITING_MODE", "1", 0);
        setenv("WEBKIT_DISABLE_DMABUF_RENDERER", "1", 0);
        setenv("LIBGL_ALWAYS_SOFTWARE", "1", 0);
    }

    gtk_init(&argc, &argv);
    db_init();

    const char *start_urls[8];
    int n_urls = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--private") == 0) {
            g_app.private_mode = true;
        } else if (strncmp(argv[i], "--app=", 6) == 0) {
            g_app.app_mode = true;
            if (n_urls < 8) start_urls[n_urls++] = argv[i] + 6;
        } else if (strcmp(argv[i], "--version") == 0) {
            printf("KAIN Web 1.0 (WebKitGTK %d.%d.%d)\n",
                webkit_get_major_version(), webkit_get_minor_version(), webkit_get_micro_version());
            return 0;
        } else if (n_urls < 8) {
            start_urls[n_urls++] = argv[i];
        }
    }

    if (n_urls == 0) {
        char buf[512];
        if (resolve_asset_path("test_page.html", buf, sizeof(buf)) ||
            resolve_asset_path("index.html", buf, sizeof(buf))) {
            start_urls[n_urls++] = g_strdup_printf("file://%s", buf);
        } else {
            start_urls[n_urls++] = "about:kain";
        }
    }

    apply_obsidian_neon_css();

    /* Default + Ephemeral WebKit contexts */
    const char *home = getenv("HOME");
    if (!home || !home[0]) home = "/tmp";
    char data_dir[512], cache_dir[512];
    snprintf(data_dir, sizeof(data_dir), "%s/.local/share/kain/web/data", home);
    snprintf(cache_dir, sizeof(cache_dir), "%s/.cache/kain/web/cache", home);
    mkdir_p(data_dir, 0755);
    mkdir_p(cache_dir, 0755);

    WebKitWebsiteDataManager *wdm = webkit_website_data_manager_new(
        "base-data-directory", data_dir,
        "base-cache-directory", cache_dir,
        NULL);
    g_app.ctx_default = webkit_web_context_new_with_website_data_manager(wdm);
    g_object_unref(wdm);
    configure_web_context(g_app.ctx_default, false);

    g_app.ctx_ephemeral = webkit_web_context_new_ephemeral();
    configure_web_context(g_app.ctx_ephemeral, true);

    g_app.ucm_default = webkit_user_content_manager_new();
    init_content_filter();

    /* Window */
    g_app.win = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(g_app.win), KAIN_WEB_TITLE);
    gtk_window_set_default_size(GTK_WINDOW(g_app.win), 1024, 640);
    g_signal_connect(g_app.win, "destroy", G_CALLBACK(gtk_main_quit), NULL);
    g_signal_connect(g_app.win, "key-press-event", G_CALLBACK(on_key_press), NULL);

    g_app.vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    g_app.bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 4);
    gtk_container_set_border_width(GTK_CONTAINER(g_app.bar), 4);

    g_app.btn_back = gtk_button_new_with_label("<");
    g_app.btn_fwd = gtk_button_new_with_label(">");
    g_app.btn_rel = gtk_button_new_with_label("R");
    g_app.btn_home = gtk_button_new_with_label("Home");
    g_app.entry = gtk_entry_new();
    gtk_entry_set_text(GTK_ENTRY(g_app.entry), start_urls[0]);
    g_app.btn_bookmark = gtk_button_new_with_label("Star");
    g_app.btn_shield = gtk_button_new_with_label(g_app.tracker_block ? "Shield:ON" : "Shield:OFF");
    g_app.btn_reader = gtk_button_new_with_label("Reader");
    g_app.btn_vault = gtk_button_new_with_label("Vault");
    g_app.btn_private = gtk_button_new_with_label("Priv+");
    g_app.btn_tab = gtk_button_new_with_label("+");
    g_app.btn_menu = gtk_button_new_with_label("Menu");

    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_back, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_fwd, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_rel, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_home, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.entry, TRUE, TRUE, 2);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_bookmark, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_shield, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_reader, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_vault, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_private, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_tab, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.bar), g_app.btn_menu, FALSE, FALSE, 0);

    /* Dropdown Menu */
    GtkWidget *menu = gtk_menu_new();
    struct { const char *lbl; GCallback cb; } items[] = {
        { "Bookmarks", G_CALLBACK(on_menu_item_bookmarks) },
        { "History", G_CALLBACK(on_menu_item_history) },
        { "Downloads", G_CALLBACK(on_menu_item_downloads) },
        { "Find in Page (Ctrl+F)", G_CALLBACK(on_menu_item_find) },
        { "Zoom In (Ctrl++)", G_CALLBACK(on_menu_item_zoom_in) },
        { "Zoom Out (Ctrl+-)", G_CALLBACK(on_menu_item_zoom_out) },
        { "Zoom Reset (Ctrl+0)", G_CALLBACK(on_menu_item_zoom_reset) },
        { "Install as PWA", G_CALLBACK(on_menu_item_pwa) },
        { "Print Page (Ctrl+P)", G_CALLBACK(on_menu_item_print) },
        { "Settings", G_CALLBACK(on_menu_item_settings) },
        { "About KAIN Web", G_CALLBACK(on_menu_item_about) },
    };
    for (size_t i = 0; i < sizeof(items) / sizeof(items[0]); i++) {
        GtkWidget *mi = gtk_menu_item_new_with_label(items[i].lbl);
        g_signal_connect(mi, "activate", items[i].cb, NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi);
    }
    gtk_widget_show_all(menu);

    /* Progress bar */
    g_app.progress = gtk_progress_bar_new();

    /* InfoBar */
    g_app.infobar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_name(g_app.infobar, "kain-infobar");
    g_app.infobar_lbl = gtk_label_new("");
    gtk_label_set_line_wrap(GTK_LABEL(g_app.infobar_lbl), TRUE);
    g_app.infobar_btn_primary = gtk_button_new_with_label("OK");
    g_app.infobar_btn_secondary = gtk_button_new_with_label("Dismiss");
    gtk_box_pack_start(GTK_BOX(g_app.infobar), g_app.infobar_lbl, TRUE, TRUE, 4);
    gtk_box_pack_start(GTK_BOX(g_app.infobar), g_app.infobar_btn_primary, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.infobar), g_app.infobar_btn_secondary, FALSE, FALSE, 0);
    g_signal_connect(g_app.infobar_btn_primary, "clicked", G_CALLBACK(on_infobar_primary), NULL);
    g_signal_connect(g_app.infobar_btn_secondary, "clicked", G_CALLBACK(on_infobar_secondary), NULL);

    /* Find bar */
    g_app.find_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_widget_set_name(g_app.find_bar, "kain-findbar");
    g_app.find_entry = gtk_search_entry_new();
    GtkWidget *btn_fprev = gtk_button_new_with_label("Prev");
    GtkWidget *btn_fnext = gtk_button_new_with_label("Next");
    GtkWidget *btn_fclose = gtk_button_new_with_label("Close");
    gtk_box_pack_start(GTK_BOX(g_app.find_bar), g_app.find_entry, TRUE, TRUE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.find_bar), btn_fprev, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.find_bar), btn_fnext, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.find_bar), btn_fclose, FALSE, FALSE, 0);
    g_signal_connect(g_app.find_entry, "search-changed", G_CALLBACK(on_find_changed), NULL);
    g_signal_connect(btn_fprev, "clicked", G_CALLBACK(on_find_prev), NULL);
    g_signal_connect(btn_fnext, "clicked", G_CALLBACK(on_find_next), NULL);
    g_signal_connect(btn_fclose, "clicked", G_CALLBACK(on_find_close), NULL);

    /* Notebook */
    g_app.notebook = GTK_NOTEBOOK(gtk_notebook_new());
    gtk_notebook_set_scrollable(g_app.notebook, TRUE);
    if (g_app.app_mode) gtk_notebook_set_show_tabs(g_app.notebook, FALSE);

    if (!g_app.app_mode) gtk_box_pack_start(GTK_BOX(g_app.vbox), g_app.bar, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.vbox), g_app.progress, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.vbox), g_app.infobar, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.vbox), g_app.find_bar, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(g_app.vbox), GTK_WIDGET(g_app.notebook), TRUE, TRUE, 0);
    gtk_container_add(GTK_CONTAINER(g_app.win), g_app.vbox);

    g_signal_connect(g_app.btn_back, "clicked", G_CALLBACK(on_back), NULL);
    g_signal_connect(g_app.btn_fwd, "clicked", G_CALLBACK(on_fwd), NULL);
    g_signal_connect(g_app.btn_rel, "clicked", G_CALLBACK(on_reload), NULL);
    g_signal_connect(g_app.btn_home, "clicked", G_CALLBACK(on_home), NULL);
    g_signal_connect(g_app.btn_bookmark, "clicked", G_CALLBACK(on_bookmark_clicked), NULL);
    g_signal_connect(g_app.btn_shield, "clicked", G_CALLBACK(on_shield_clicked), NULL);
    g_signal_connect(g_app.btn_reader, "clicked", G_CALLBACK(on_reader_mode), NULL);
    g_signal_connect(g_app.btn_vault, "clicked", G_CALLBACK(on_vault_clicked), NULL);
    g_signal_connect(g_app.btn_private, "clicked", G_CALLBACK(on_new_private_tab), NULL);
    g_signal_connect(g_app.btn_tab, "clicked", G_CALLBACK(on_new_tab), NULL);
    g_signal_connect(g_app.btn_menu, "clicked", G_CALLBACK(on_menu_btn_clicked), menu);
    g_signal_connect(g_app.entry, "activate", G_CALLBACK(on_url_activate), NULL);
    g_signal_connect(g_app.notebook, "switch-page", G_CALLBACK(on_switch_page), NULL);

    for (int i = 0; i < n_urls; i++) {
        add_tab(start_urls[i], g_app.private_mode);
    }

    gtk_widget_show_all(g_app.win);
    gtk_widget_hide(g_app.progress);
    gtk_widget_hide(g_app.infobar);
    gtk_widget_hide(g_app.find_bar);

    g_timeout_add(450, emit_report, g_app.win);
    gtk_main();

    if (g_app.db) sqlite3_close(g_app.db);
    return 0;
}
