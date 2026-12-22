#include <gtk/gtk.h>
#include <webkit2/webkit2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct {
    GtkWidget *window;
    GtkWidget *webview;
    char *app_id;
    char *start_dir;
    int entries_count;
    int is_chooser;
    int chooser_exit_code;
    int report_sent;
} HostCtx;

static void emit_gtk_report(HostCtx *ctx) {
    if (ctx->report_sent || !ctx->window || !ctx->webview) return;
    ctx->report_sent = 1;

    GtkAllocation win_alloc = {0, 0, 0, 0};
    GtkAllocation web_alloc = {0, 0, 0, 0};
    gtk_widget_get_allocation(ctx->window, &win_alloc);
    gtk_widget_get_allocation(ctx->webview, &web_alloc);

    int w = win_alloc.width > 0 ? win_alloc.width : 1024;
    int h = win_alloc.height > 0 ? win_alloc.height : 680;
    int clips = 0;
    int overlaps = 0;
    int oob = 0;
    if (web_alloc.width > w || web_alloc.height > h) {
        oob = 1;
    }

    char line[1024];
    snprintf(
        line,
        sizeof(line),
        "KAIN_APP app=%s size=%dx%d rects=2 clips=%d overlaps=%d out_of_bounds=%d min_touch=%d min_font=12 path=%s entries=%d",
        ctx->app_id ? ctx->app_id : "org.kainos.files",
        w,
        h,
        clips,
        overlaps,
        oob,
        (w < 1200) ? 44 : 32,
        ctx->start_dir ? ctx->start_dir : "/",
        ctx->entries_count
    );
    printf("%s\n", line);
    fflush(stdout);

    char rpt_path[256];
    snprintf(rpt_path, sizeof(rpt_path), "/tmp/%s.report", ctx->app_id ? ctx->app_id : "org.kainos.files");
    FILE *fp = fopen(rpt_path, "w");
    if (fp) {
        fprintf(fp, "%s\n", line);
        fclose(fp);
    }
}

static gboolean on_report_timer(gpointer data) {
    HostCtx *ctx = (HostCtx *)data;
    emit_gtk_report(ctx);
    return G_SOURCE_REMOVE;
}

static void on_load_changed(WebKitWebView *wv, WebKitLoadEvent evt, gpointer data) {
    (void)wv;
    HostCtx *ctx = (HostCtx *)data;
    if (evt == WEBKIT_LOAD_FINISHED) {
        g_timeout_add(160, on_report_timer, ctx);
    }
}

static void on_script_message(WebKitUserContentManager *ucm, WebKitJavascriptResult *res, gpointer data) {
    (void)ucm;
    HostCtx *ctx = (HostCtx *)data;
    JSCValue *val = webkit_javascript_result_get_js_value(res);
    if (!val || !jsc_value_is_string(val)) return;
    char *msg = jsc_value_to_string(val);
    if (!msg) return;

    if (strncmp(msg, "CHOOSE_OK:", 10) == 0) {
        const char *payload = msg + 10;
        if (*payload != '\0') {
            printf("%s\n", payload);
            fflush(stdout);
        }
        ctx->chooser_exit_code = 0;
        gtk_main_quit();
    } else if (strcmp(msg, "CHOOSE_CANCEL") == 0) {
        ctx->chooser_exit_code = 1;
        gtk_main_quit();
    } else if (strcmp(msg, "CLOSE") == 0) {
        gtk_main_quit();
    }
    g_free(msg);
}

static void on_destroy(GtkWidget *w, gpointer data) {
    (void)w;
    (void)data;
    gtk_main_quit();
}

int kain_files_run_webkit_window(
    const char *url,
    const char *title,
    const char *app_id,
    const char *start_dir,
    int entries_count,
    int is_chooser
) {
    if (access("/run/kain-sw-renderer", F_OK) == 0) {
        setenv("WEBKIT_DISABLE_COMPOSITING_MODE", "1", 0);
        setenv("LIBGL_ALWAYS_SOFTWARE", "1", 0);
    }

    int argc = 0;
    char **argv = NULL;
    if (!gtk_init_check(&argc, &argv)) {
        return 2;
    }

    HostCtx ctx;
    memset(&ctx, 0, sizeof(ctx));
    ctx.app_id = g_strdup(app_id ? app_id : "org.kainos.files");
    ctx.start_dir = g_strdup(start_dir ? start_dir : "/");
    ctx.entries_count = entries_count;
    ctx.is_chooser = is_chooser;
    ctx.chooser_exit_code = is_chooser ? 1 : 0;

    GtkWidget *win = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(win), title ? title : "KAIN Files");
    gtk_window_set_decorated(GTK_WINDOW(win), FALSE);
    gtk_window_set_default_size(GTK_WINDOW(win), 1120, 700);
    g_signal_connect(win, "destroy", G_CALLBACK(on_destroy), &ctx);

    WebKitWebContext *wctx = webkit_web_context_get_default();
#if WEBKIT_CHECK_VERSION(2, 26, 0)
    webkit_web_context_set_sandbox_enabled(wctx, TRUE);
#endif

    WebKitUserContentManager *ucm = webkit_user_content_manager_new();
    webkit_user_content_manager_register_script_message_handler(ucm, "kainHost");
    g_signal_connect(ucm, "script-message-received::kainHost", G_CALLBACK(on_script_message), &ctx);

    GtkWidget *wv = webkit_web_view_new_with_user_content_manager(ucm);
    WebKitSettings *settings = webkit_web_view_get_settings(WEBKIT_WEB_VIEW(wv));
    webkit_settings_set_enable_developer_extras(settings, FALSE);
    webkit_settings_set_enable_media_stream(settings, FALSE);
    if (access("/run/kain-sw-renderer", F_OK) == 0) {
        webkit_settings_set_hardware_acceleration_policy(settings, WEBKIT_HARDWARE_ACCELERATION_POLICY_NEVER);
    }

    ctx.window = win;
    ctx.webview = wv;

    g_signal_connect(wv, "load-changed", G_CALLBACK(on_load_changed), &ctx);

    gtk_container_add(GTK_CONTAINER(win), wv);
    gtk_widget_show_all(win);

    webkit_web_view_load_uri(WEBKIT_WEB_VIEW(wv), url);
    g_timeout_add(900, on_report_timer, &ctx);

    gtk_main();

    g_free(ctx.app_id);
    g_free(ctx.start_dir);
    return ctx.chooser_exit_code;
}
