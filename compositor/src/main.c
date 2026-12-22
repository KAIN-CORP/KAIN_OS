/*
 * kain-compositor — KAIN_OS Wayland Compositor
 *
 * Built on wlroots. Provides:
 *  - Wayland protocol server (xdg-shell, layer-shell, xdg-decoration, text-input-v3, virtual-keyboard-v1)
 *  - Dedicated scene layers: shell_layer (bottom) < app_layer (windows) < overlay_layer
 *  - Profile-aware workarea reservation (/run/kain/workarea.json) & window clamping/cascading
 *  - OSK text delivery hook (/run/kain/osk.sock -> zwp_text_input_v3 / seat key fallback)
 *
 * License: MIT
 * SPDX-License-Identifier: MIT
 */

#define _POSIX_C_SOURCE 200809L

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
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

/* wlroots — include before any Wayland headers */
#ifndef WLR_USE_UNSTABLE
#define WLR_USE_UNSTABLE
#endif
#include <wlr/backend.h>
#include <wlr/render/allocator.h>
#include <wlr/render/wlr_renderer.h>
#include <wlr/version.h>
#include <wlr/types/wlr_compositor.h>
#include <wlr/types/wlr_cursor.h>
#include <wlr/types/wlr_damage_ring.h>
#include <wlr/types/wlr_data_device.h>
#include <wlr/types/wlr_input_device.h>
#include <wlr/types/wlr_keyboard.h>
#include <wlr/types/wlr_layer_shell_v1.h>
#include <wlr/types/wlr_matrix.h>
#include <wlr/types/wlr_output.h>
#include <wlr/types/wlr_output_layout.h>
#include <wlr/types/wlr_pointer.h>
#include <wlr/types/wlr_primary_selection.h>
#include <wlr/types/wlr_scene.h>
#include <wlr/types/wlr_screencopy_v1.h>
#include <wlr/types/wlr_seat.h>
#include <wlr/types/wlr_subcompositor.h>
#include <wlr/types/wlr_switch.h>
#include <wlr/types/wlr_text_input_v3.h>
#include <wlr/types/wlr_touch.h>
#include <wlr/types/wlr_viewporter.h>
#include <wlr/types/wlr_virtual_keyboard_v1.h>
#include <xkbcommon/xkbcommon-keysyms.h>
#include <wlr/types/wlr_xcursor_manager.h>
#include <wlr/types/wlr_xdg_output_v1.h>
#include <wlr/types/wlr_xdg_decoration_v1.h>
#include <wlr/types/wlr_xdg_shell.h>
#include <wlr/util/box.h>
#include <wlr/util/log.h>

#include "compositor.h"

/* ─── Version ─────────────────────────────────────────────────────────────── */
#define KAIN_COMPOSITOR_VERSION "0.2.0"
#define KAIN_COMPOSITOR_NAME    "kain-compositor"
#define KAIN_WLR_017            (WLR_VERSION_NUM >= ((0 << 16) | (17 << 8) | 0))
#define KAIN_UNUSED(x)          ((void)(x))

const char *kain_compositor_get_version(void) {
    return KAIN_COMPOSITOR_VERSION;
}

/* ─── Global compositor state ──────────────────────────────────────────────── */
struct kain_server {
    struct wl_display          *display;
    struct wl_event_loop       *event_loop;
    struct wlr_backend         *backend;
    struct wlr_renderer        *renderer;
    struct wlr_allocator       *allocator;
    struct wlr_scene           *scene;
    struct wlr_scene_tree      *shell_layer;
    struct wlr_scene_tree      *app_layer;
    struct wlr_scene_tree      *overlay_layer;
#if KAIN_WLR_017
    struct wlr_scene_output_layout *scene_layout;
#endif

    /* Wayland protocol objects */
    struct wlr_compositor      *compositor;
    struct wlr_subcompositor   *subcompositor;
    struct wlr_data_device_manager *data_device_manager;
    struct wlr_xdg_shell       *xdg_shell;
    struct wlr_layer_shell_v1  *layer_shell;
    struct wlr_output_layout   *output_layout;
    struct wlr_seat            *seat;
    struct wlr_cursor          *cursor;
    struct wlr_xcursor_manager *xcursor_manager;
    struct wlr_screencopy_manager_v1 *screencopy;
    struct wlr_viewporter      *viewporter;
    struct wlr_xdg_output_manager_v1 *xdg_output_manager;
    struct wlr_xdg_decoration_manager_v1 *xdg_decoration_manager;
    struct wlr_text_input_manager_v3 *text_input_manager;
    struct wlr_virtual_keyboard_manager_v1 *virtual_keyboard_manager;

    /* Lists */
    struct wl_list outputs;     /* kain_output list */
    struct wl_list views;       /* kain_view list (xdg toplevels) */
    struct wl_list layer_views; /* kain_layer_surface list */
    struct wl_list text_inputs; /* kain_text_input list */

    /* OSK IPC socket */
    int osk_sock_fd;
    struct wl_event_source *osk_event_source;

    /* Input state */
    struct wl_list keyboards;
    struct wl_list touch_devices;
    struct wl_list switch_devices;
    double touch_down_x, touch_down_y;
    struct {
        double x, y;
    } cursor_pos;
    struct kain_view *grabbed_view;
    double grab_x, grab_y;
    struct wlr_box grab_geobox;
    uint32_t resize_edges;

    /* Listeners */
    struct wl_listener new_output;
    struct wl_listener new_xdg_surface;
    struct wl_listener new_toplevel_decoration;
    struct wl_listener new_layer_surface;
    struct wl_listener new_text_input;
    struct wl_listener new_virtual_keyboard;
    struct wl_listener new_input;
    struct wl_listener cursor_motion;
    struct wl_listener cursor_motion_abs;
    struct wl_listener cursor_button;
    struct wl_listener cursor_axis;
    struct wl_listener cursor_frame;
    struct wl_listener request_cursor;
    struct wl_listener request_set_selection;

    /* Perf stats & profile */
    uint64_t frame_count;
    struct timespec last_frame_time;
    double frame_rate_hz;
    const char *profile; /* "desktop", "phone", "tablet", "tv" */
    uint32_t cascade_idx;
};

struct kain_output {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_output  *wlr_output;
    struct wlr_scene_output *scene_output;

    struct wl_listener frame;
    struct wl_listener request_state;
    struct wl_listener destroy;

    struct timespec last_frame;
    uint32_t target_hz;
};

struct kain_view {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_xdg_toplevel *xdg_toplevel;
    struct wlr_scene_tree *scene_tree;
    int x, y;
    bool is_shell;

    struct wl_listener map;
    struct wl_listener unmap;
    struct wl_listener destroy;
    struct wl_listener request_move;
    struct wl_listener request_resize;
    struct wl_listener request_maximize;
    struct wl_listener request_fullscreen;
};

struct kain_text_input {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_text_input_v3 *wlr_ti;
    struct wl_listener enable;
    struct wl_listener commit;
    struct wl_listener disable;
    struct wl_listener destroy;
};

struct kain_keyboard {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_keyboard *wlr_keyboard;

    struct wl_listener modifiers;
    struct wl_listener key;
    struct wl_listener destroy;
};

struct kain_touch {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_touch *wlr_touch;
    struct wl_listener down;
    struct wl_listener up;
    struct wl_listener motion;
    struct wl_listener frame;
    struct wl_listener destroy;
};

struct kain_switch {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_switch *wlr_switch;
    struct wl_listener toggle;
    struct wl_listener destroy;
};

/* ─── Forward declarations ─────────────────────────────────────────────────── */
static void output_frame(struct wl_listener *listener, void *data);
static void output_request_state(struct wl_listener *listener, void *data);
static void output_destroy(struct wl_listener *listener, void *data);
static void server_new_output(struct wl_listener *listener, void *data);
static void server_new_toplevel_decoration(struct wl_listener *listener, void *data);
static void server_new_xdg_surface(struct wl_listener *listener, void *data);
static void server_new_input(struct wl_listener *listener, void *data);
static void cursor_motion(struct wl_listener *listener, void *data);
static void cursor_motion_abs(struct wl_listener *listener, void *data);
static void cursor_button(struct wl_listener *listener, void *data);
static void cursor_axis(struct wl_listener *listener, void *data);
static void cursor_frame(struct wl_listener *listener, void *data);
static void keyboard_key(struct wl_listener *listener, void *data);
static void keyboard_modifiers(struct wl_listener *listener, void *data);
static void keyboard_destroy(struct wl_listener *listener, void *data);
static void request_cursor(struct wl_listener *listener, void *data);
static void request_set_selection(struct wl_listener *listener, void *data);
static void xdg_toplevel_map(struct wl_listener *listener, void *data);
static void xdg_toplevel_unmap(struct wl_listener *listener, void *data);
static void xdg_toplevel_destroy(struct wl_listener *listener, void *data);
static void xdg_toplevel_request_maximize(struct wl_listener *listener, void *data);
static void new_keyboard(struct kain_server *server, struct wlr_input_device *device);

/* ─── Shell Detection & Workarea Insets ────────────────────────────────────── */
static bool is_shell_toplevel(struct wlr_xdg_toplevel *tl) {
    if (!tl) return false;
    if (tl->app_id && (strcmp(tl->app_id, "kain-shell") == 0 ||
                       strcmp(tl->app_id, "org.kainos.shell") == 0)) {
        return true;
    }
    if (tl->title && strcmp(tl->title, "KAIN_OS Shell") == 0) {
        return true;
    }
    return false;
}

static void get_profile_insets(struct kain_server *server, int out_w, int out_h,
                               int *top_inset, int *bottom_inset) {
    const char *p = server->profile ? server->profile : "desktop";
    int top = 64;
    int bot = 66;
    if (strcmp(p, "tv") == 0) {
        top = 72;
        bot = 76;
    } else if (strcmp(p, "phone") == 0 || out_w < 780) {
        top = 60;
        bot = 64;
    } else if (strcmp(p, "tablet") == 0 || out_w < 1200) {
        top = 64;
        bot = 66;
    }
    if (out_h > 0 && top + bot + 180 > out_h) {
        top = 48;
        bot = 48;
    }
    *top_inset = top;
    *bottom_inset = bot;
}

static struct wlr_box compute_workarea(struct kain_server *server, struct wlr_box *out_box_opt) {
    struct wlr_box out_box = {0};
    wlr_output_layout_get_box(server->output_layout, NULL, &out_box);
    if (out_box_opt) *out_box_opt = out_box;

    struct wlr_box wa = out_box;
    if (out_box.width <= 0 || out_box.height <= 0) return wa;

    int top = 0, bot = 0;
    get_profile_insets(server, out_box.width, out_box.height, &top, &bot);
    wa.y = out_box.y + top;
    wa.height = out_box.height - top - bot;
    if (wa.height < 160) {
        wa.y = out_box.y;
        wa.height = out_box.height;
    }
    return wa;
}

static void write_workarea_json(struct kain_server *server) {
    struct wlr_box out_box = {0};
    struct wlr_box wa = compute_workarea(server, &out_box);
    if (out_box.width <= 0 || out_box.height <= 0) return;

    int top = 0, bot = 0;
    get_profile_insets(server, out_box.width, out_box.height, &top, &bot);

    mkdir("/run/kain", 0755);
    const char *tmp = "/run/kain/workarea.json.tmp";
    FILE *f = fopen(tmp, "w");
    if (!f) return;
    fprintf(f,
        "{\"x\":%d,\"y\":%d,\"width\":%d,\"height\":%d,"
        "\"output_width\":%d,\"output_height\":%d,"
        "\"top_inset\":%d,\"bottom_inset\":%d,\"profile\":\"%s\"}\n",
        wa.x, wa.y, wa.width, wa.height,
        out_box.width, out_box.height,
        top, bot,
        server->profile ? server->profile : "desktop");
    fclose(f);
    chmod(tmp, 0644);
    rename(tmp, KAIN_WORKAREA_PATH);
}

static void clamp_box_to_workarea(const struct wlr_box *wa, int *x, int *y, int *w, int *h) {
    if (wa->width <= 0 || wa->height <= 0) return;
    if (*w > wa->width) *w = wa->width;
    if (*h > wa->height) *h = wa->height;
    if (*w < 240 && wa->width >= 240) *w = 240;
    if (*h < 180 && wa->height >= 180) *h = 180;

    if (*x < wa->x) *x = wa->x;
    if (*y < wa->y) *y = wa->y;
    if (*x + *w > wa->x + wa->width)  *x = wa->x + wa->width - *w;
    if (*y + *h > wa->y + wa->height) *y = wa->y + wa->height - *h;
    if (*x < wa->x) *x = wa->x;
    if (*y < wa->y) *y = wa->y;
}

static void place_app_view(struct kain_view *view) {
    struct kain_server *server = view->server;
    struct wlr_box out_box = {0};
    struct wlr_box wa = compute_workarea(server, &out_box);
    if (wa.width <= 0 || wa.height <= 0) return;

    if (view->is_shell) {
        wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, true);
        wlr_xdg_toplevel_set_size(view->xdg_toplevel, out_box.width, out_box.height);
        view->x = out_box.x;
        view->y = out_box.y;
        wlr_scene_node_set_position(&view->scene_tree->node, view->x, view->y);
        return;
    }

    int aw, ah;
    if (wa.width < 780) {
        /* Phone profile: cleanly framed inside reserved top bar and bottom dock */
        aw = wa.width - 16;
        ah = wa.height - 16;
        if (aw < 280) aw = wa.width;
        if (ah < 240) ah = wa.height;
    } else if (wa.width < 1200) {
        /* Tablet profile */
        aw = wa.width - 40;
        ah = wa.height - 32;
        if (aw > 820) aw = 820;
        if (ah > 640) ah = 640;
    } else {
        /* Desktop / TV profile */
        aw = wa.width - 120;
        ah = wa.height - 64;
        if (aw > 920) aw = 920;
        if (ah > 560) ah = 560;
    }

    int slack_x = wa.width - aw;
    int slack_y = wa.height - ah;
    int base_x = wa.x + slack_x / 2;
    int base_y = wa.y + slack_y / 2;
    int step = (int)(server->cascade_idx % 5) * 20;
    if (wa.width >= 780 && slack_x > 40 && slack_y > 40) {
        base_x = wa.x + 24 + (step % (slack_x > 0 ? slack_x : 1));
        base_y = wa.y + 16 + (step % (slack_y > 0 ? slack_y : 1));
    }
    server->cascade_idx++;

    clamp_box_to_workarea(&wa, &base_x, &base_y, &aw, &ah);
    view->x = base_x;
    view->y = base_y;
    wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, false);
    wlr_xdg_toplevel_set_size(view->xdg_toplevel, aw, ah);
    wlr_scene_node_set_position(&view->scene_tree->node, view->x, view->y);
}

/* ─── Text Input v3 helpers ────────────────────────────────────────────────── */
static void update_text_input_focus(struct kain_server *server, struct wlr_surface *new_surface) {
    struct kain_text_input *ti;
    wl_list_for_each(ti, &server->text_inputs, link) {
        if (!ti->wlr_ti) continue;
        if (ti->wlr_ti->focused_surface && ti->wlr_ti->focused_surface != new_surface) {
            wlr_text_input_v3_send_leave(ti->wlr_ti);
        }
        if (new_surface && wl_resource_get_client(ti->wlr_ti->resource) ==
                           wl_resource_get_client(new_surface->resource)) {
            if (ti->wlr_ti->focused_surface != new_surface) {
                wlr_text_input_v3_send_enter(ti->wlr_ti, new_surface);
            }
        }
    }
}

/* ─── Helper: find view at cursor position ─────────────────────────────────── */
static struct kain_view *desktop_view_at(
    struct kain_server *server, double lx, double ly,
    struct wlr_surface **surface, double *sx, double *sy)
{
    struct wlr_scene_node *node;
    node = wlr_scene_node_at(&server->scene->tree.node, lx, ly, sx, sy);
    if (!node || node->type != WLR_SCENE_NODE_BUFFER)
        return NULL;

    struct wlr_scene_buffer *scene_buffer = wlr_scene_buffer_from_node(node);
#if KAIN_WLR_017
    struct wlr_scene_surface *scene_surface =
        wlr_scene_surface_try_from_buffer(scene_buffer);
#else
    struct wlr_scene_surface *scene_surface =
        wlr_scene_surface_from_buffer(scene_buffer);
#endif
    if (!scene_surface)
        return NULL;

    *surface = scene_surface->surface;

    /* Walk up the scene tree to find the view */
    struct wlr_scene_tree *tree = node->parent;
    while (tree && !tree->node.data) {
        tree = tree->node.parent;
    }
    return tree ? tree->node.data : NULL;
}

/* ─── Focus a view ─────────────────────────────────────────────────────────── */
static void focus_view(struct kain_view *view, struct wlr_surface *surface)
{
    if (!view) return;

    struct kain_server *server = view->server;
    struct wlr_seat *seat = server->seat;
    struct wlr_surface *prev_surface = seat->keyboard_state.focused_surface;

    /* Keep shell pinned to bottom; raise normal app windows inside app_layer */
    if (view->is_shell) {
        wlr_scene_node_lower_to_bottom(&view->scene_tree->node);
    } else {
        wlr_scene_node_raise_to_top(&view->scene_tree->node);
    }

    if (prev_surface == surface) return;

    /* Deactivate previous toplevel */
    if (prev_surface) {
#if KAIN_WLR_017
        struct wlr_xdg_toplevel *prev_toplevel =
            wlr_xdg_toplevel_try_from_wlr_surface(prev_surface);
#else
        struct wlr_xdg_surface *prev_xdg =
            wlr_xdg_surface_from_wlr_surface(prev_surface);
        struct wlr_xdg_toplevel *prev_toplevel =
            (prev_xdg && prev_xdg->role == WLR_XDG_SURFACE_ROLE_TOPLEVEL)
            ? prev_xdg->toplevel : NULL;
#endif
        if (prev_toplevel) {
            wlr_xdg_toplevel_set_activated(prev_toplevel, false);
        }
    }

    if (!view->is_shell) {
        wl_list_remove(&view->link);
        wl_list_insert(&server->views, &view->link);
    }

    /* Activate and focus */
    wlr_xdg_toplevel_set_activated(view->xdg_toplevel, true);
    struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(seat);
    if (keyboard) {
        wlr_seat_keyboard_notify_enter(seat, surface,
            keyboard->keycodes, keyboard->num_keycodes,
            &keyboard->modifiers);
    }
    update_text_input_focus(server, surface);
}

/* ─── Output: frame callback ───────────────────────────────────────────────── */
static void output_frame(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_output *output = wl_container_of(listener, output, frame);
    struct wlr_scene_output *scene_output = output->scene_output;

#if KAIN_WLR_017
    wlr_scene_output_commit(scene_output, NULL);
#else
    wlr_scene_output_commit(scene_output);
#endif

    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    wlr_scene_output_send_frame_done(scene_output, &now);

    struct kain_server *server = output->server;
    server->frame_count++;

    if (server->last_frame_time.tv_sec > 0) {
        double delta_ns =
            (double)(now.tv_sec - server->last_frame_time.tv_sec) * 1e9 +
            (double)(now.tv_nsec - server->last_frame_time.tv_nsec);
        if (delta_ns > 0) {
            server->frame_rate_hz = 1e9 / delta_ns;
        }
    }
    server->last_frame_time = now;
}

static void output_request_state(struct wl_listener *listener, void *data)
{
#if KAIN_WLR_017
    struct kain_output *output =
        wl_container_of(listener, output, request_state);
    const struct wlr_output_event_request_state *event = data;
    wlr_output_commit_state(output->wlr_output, event->state);
    write_workarea_json(output->server);
#else
    KAIN_UNUSED(listener);
    KAIN_UNUSED(data);
#endif
}

static void output_destroy(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_output *output = wl_container_of(listener, output, destroy);
    wl_list_remove(&output->frame.link);
#if KAIN_WLR_017
    wl_list_remove(&output->request_state.link);
#endif
    wl_list_remove(&output->destroy.link);
    wl_list_remove(&output->link);
    free(output);
}

static void server_new_output(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, new_output);
    struct wlr_output *wlr_output = data;

    wlr_output_init_render(wlr_output, server->allocator, server->renderer);

    struct wlr_output_mode *mode = wlr_output_preferred_mode(wlr_output);
#if KAIN_WLR_017
    struct wlr_output_state state;
    wlr_output_state_init(&state);
    wlr_output_state_set_enabled(&state, true);
    if (mode) {
        wlr_output_state_set_mode(&state, mode);
        wlr_log(WLR_INFO, "[OUTPUT] %s: mode %dx%d @ %dHz",
            wlr_output->name, mode->width, mode->height,
            mode->refresh / 1000);
    }
    wlr_output_commit_state(wlr_output, &state);
    wlr_output_state_finish(&state);
#else
    if (mode) {
        wlr_output_set_mode(wlr_output, mode);
        wlr_log(WLR_INFO, "[OUTPUT] %s: mode %dx%d @ %dHz",
            wlr_output->name, mode->width, mode->height,
            mode->refresh / 1000);
    }
    wlr_output_enable(wlr_output, true);
    wlr_output_commit(wlr_output);
#endif

    struct kain_output *output = calloc(1, sizeof(*output));
    if (!output) {
        wlr_log(WLR_ERROR, "OOM: could not allocate kain_output");
        return;
    }
    output->server = server;
    output->wlr_output = wlr_output;
    output->target_hz = mode ? (mode->refresh / 1000) : 60;

#if KAIN_WLR_017
    output->scene_output =
        wlr_scene_output_create(server->scene, wlr_output);
    struct wlr_output_layout_output *layout_output =
        wlr_output_layout_add_auto(server->output_layout, wlr_output);
    wlr_scene_output_layout_add_output(server->scene_layout,
        layout_output, output->scene_output);
#else
    wlr_output_layout_add_auto(server->output_layout, wlr_output);
    output->scene_output =
        wlr_scene_get_scene_output(server->scene, wlr_output);
    if (!output->scene_output) {
        output->scene_output =
            wlr_scene_output_create(server->scene, wlr_output);
    }
#endif

    output->frame.notify = output_frame;
    wl_signal_add(&wlr_output->events.frame, &output->frame);

#if KAIN_WLR_017
    output->request_state.notify = output_request_state;
    wl_signal_add(&wlr_output->events.request_state, &output->request_state);
#else
    KAIN_UNUSED(output_request_state);
#endif

    output->destroy.notify = output_destroy;
    wl_signal_add(&wlr_output->events.destroy, &output->destroy);

    wl_list_insert(&server->outputs, &output->link);
    write_workarea_json(server);

    wlr_log(WLR_INFO, "[COMPOSITOR] Output connected: %s (%dx%d @ %dHz)",
        wlr_output->name,
        wlr_output->width, wlr_output->height,
        output->target_hz);
}

/* ─── XDG surface & server-side decoration ─────────────────────────────────── */
static void server_new_toplevel_decoration(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(listener);
    struct wlr_xdg_toplevel_decoration_v1 *dec = data;
    wlr_xdg_toplevel_decoration_v1_set_mode(
        dec, WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE);
}

static void xdg_toplevel_request_maximize(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_view *view = wl_container_of(listener, view, request_maximize);
    if (view->is_shell) {
        struct wlr_box out_box = {0};
        wlr_output_layout_get_box(view->server->output_layout, NULL, &out_box);
        if (out_box.width > 0 && out_box.height > 0) {
            wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, true);
            wlr_xdg_toplevel_set_size(view->xdg_toplevel, out_box.width, out_box.height);
            wlr_scene_node_set_position(&view->scene_tree->node, out_box.x, out_box.y);
        }
        return;
    }
    struct wlr_box wa = compute_workarea(view->server, NULL);
    if (wa.width > 0 && wa.height > 0) {
        wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, false);
        wlr_xdg_toplevel_set_size(view->xdg_toplevel, wa.width, wa.height);
        view->x = wa.x;
        view->y = wa.y;
        wlr_scene_node_set_position(&view->scene_tree->node, wa.x, wa.y);
    }
}

static void server_new_xdg_surface(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, new_xdg_surface);
    struct wlr_xdg_surface *xdg_surface = data;

    if (xdg_surface->role == WLR_XDG_SURFACE_ROLE_POPUP) {
#if KAIN_WLR_017
        struct wlr_xdg_surface *parent =
            wlr_xdg_surface_try_from_wlr_surface(
                xdg_surface->popup->parent);
#else
        struct wlr_xdg_surface *parent =
            wlr_xdg_surface_from_wlr_surface(
                xdg_surface->popup->parent);
#endif
        assert(parent);
        struct wlr_scene_tree *parent_tree = parent->data;
        xdg_surface->data = wlr_scene_xdg_surface_create(
            parent_tree, xdg_surface);
        return;
    }
    assert(xdg_surface->role == WLR_XDG_SURFACE_ROLE_TOPLEVEL);

    struct kain_view *view = calloc(1, sizeof(*view));
    if (!view) return;

    view->server = server;
    view->xdg_toplevel = xdg_surface->toplevel;
    view->is_shell = is_shell_toplevel(view->xdg_toplevel);

    struct wlr_scene_tree *target_layer =
        view->is_shell ? server->shell_layer : server->app_layer;
    view->scene_tree = wlr_scene_xdg_surface_create(target_layer, xdg_surface);
    view->scene_tree->node.data = view;
    xdg_surface->data = view->scene_tree;

    view->map.notify = xdg_toplevel_map;
    view->unmap.notify = xdg_toplevel_unmap;
#if KAIN_WLR_017
    wl_signal_add(&xdg_surface->surface->events.map, &view->map);
    wl_signal_add(&xdg_surface->surface->events.unmap, &view->unmap);
#else
    wl_signal_add(&xdg_surface->events.map, &view->map);
    wl_signal_add(&xdg_surface->events.unmap, &view->unmap);
#endif

    view->destroy.notify = xdg_toplevel_destroy;
    wl_signal_add(&xdg_surface->events.destroy, &view->destroy);

    view->request_maximize.notify = xdg_toplevel_request_maximize;
    wl_signal_add(&view->xdg_toplevel->events.request_maximize, &view->request_maximize);

    place_app_view(view);
}

static void xdg_toplevel_map(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_view *view = wl_container_of(listener, view, map);
    struct kain_server *server = view->server;

    bool detected_shell = is_shell_toplevel(view->xdg_toplevel);
    if (detected_shell != view->is_shell) {
        view->is_shell = detected_shell;
        wlr_scene_node_reparent(&view->scene_tree->node,
            view->is_shell ? server->shell_layer : server->app_layer);
        place_app_view(view);
    }

    if (view->is_shell) {
        wlr_scene_node_lower_to_bottom(&view->scene_tree->node);
        wl_list_insert(server->views.prev, &view->link);
        /* Only focus shell if no app window is currently mapped */
        if (wl_list_length(&server->views) == 1) {
            focus_view(view, view->xdg_toplevel->base->surface);
        }
    } else {
        wl_list_insert(&server->views, &view->link);
        focus_view(view, view->xdg_toplevel->base->surface);
    }

    wlr_log(WLR_INFO, "[VIEW] Mapped (%s): app_id=%s title=%s pos=(%d,%d)",
        view->is_shell ? "SHELL_BOTTOM" : "APP",
        view->xdg_toplevel->app_id ? view->xdg_toplevel->app_id : "(none)",
        view->xdg_toplevel->title ? view->xdg_toplevel->title : "(untitled)",
        view->x, view->y);
}

static void xdg_toplevel_unmap(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_view *view = wl_container_of(listener, view, unmap);
    if (view == view->server->grabbed_view)
        view->server->grabbed_view = NULL;
    wl_list_remove(&view->link);
}

static void xdg_toplevel_destroy(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_view *view = wl_container_of(listener, view, destroy);
    wl_list_remove(&view->map.link);
    wl_list_remove(&view->unmap.link);
    wl_list_remove(&view->destroy.link);
    wl_list_remove(&view->request_maximize.link);
    free(view);
}

/* ─── Text Input v3 & Virtual Keyboard & OSK IPC ───────────────────────────── */
static void ti_enable(struct wl_listener *listener, void *data) {
    KAIN_UNUSED(listener);
    KAIN_UNUSED(data);
}

static void ti_commit(struct wl_listener *listener, void *data) {
    KAIN_UNUSED(listener);
    KAIN_UNUSED(data);
}

static void ti_disable(struct wl_listener *listener, void *data) {
    KAIN_UNUSED(listener);
    KAIN_UNUSED(data);
}

static void ti_destroy(struct wl_listener *listener, void *data) {
    KAIN_UNUSED(data);
    struct kain_text_input *ti = wl_container_of(listener, ti, destroy);
    wl_list_remove(&ti->enable.link);
    wl_list_remove(&ti->commit.link);
    wl_list_remove(&ti->disable.link);
    wl_list_remove(&ti->destroy.link);
    wl_list_remove(&ti->link);
    free(ti);
}

static void server_new_text_input(struct wl_listener *listener, void *data) {
    struct kain_server *server = wl_container_of(listener, server, new_text_input);
    struct wlr_text_input_v3 *wlr_ti = data;
    struct kain_text_input *ti = calloc(1, sizeof(*ti));
    if (!ti) return;
    ti->server = server;
    ti->wlr_ti = wlr_ti;
    ti->enable.notify = ti_enable;
    ti->commit.notify = ti_commit;
    ti->disable.notify = ti_disable;
    ti->destroy.notify = ti_destroy;
    wl_signal_add(&wlr_ti->events.enable, &ti->enable);
    wl_signal_add(&wlr_ti->events.commit, &ti->commit);
    wl_signal_add(&wlr_ti->events.disable, &ti->disable);
    wl_signal_add(&wlr_ti->events.destroy, &ti->destroy);
    wl_list_insert(&server->text_inputs, &ti->link);

    struct wlr_surface *focused = server->seat->keyboard_state.focused_surface;
    if (focused && wl_resource_get_client(wlr_ti->resource) == wl_resource_get_client(focused->resource)) {
        wlr_text_input_v3_send_enter(wlr_ti, focused);
    }
}

static void server_new_virtual_keyboard(struct wl_listener *listener, void *data) {
    struct kain_server *server = wl_container_of(listener, server, new_virtual_keyboard);
    struct wlr_virtual_keyboard_v1 *vkbd = data;
#if KAIN_WLR_017
    new_keyboard(server, &vkbd->keyboard.base);
#else
    new_keyboard(server, &vkbd->keyboard.base);
#endif
}

static int osk_socket_dispatch(int fd, uint32_t mask, void *data) {
    KAIN_UNUSED(mask);
    struct kain_server *server = data;
    int cfd = accept(fd, NULL, NULL);
    if (cfd < 0) return 0;

    char buf[512] = {0};
    ssize_t n = read(cfd, buf, sizeof(buf) - 1);
    close(cfd);
    if (n <= 0) return 0;
    while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\r')) buf[--n] = '\0';
    if (n == 0) return 0;

    struct wlr_surface *focused = server->seat->keyboard_state.focused_surface;
    bool sent_ti = false;
    if (focused && strcmp(buf, "ENTER") != 0 && strcmp(buf, "BACKSPACE") != 0) {
        struct kain_text_input *ti;
        wl_list_for_each(ti, &server->text_inputs, link) {
            if (ti->wlr_ti && ti->wlr_ti->focused_surface == focused && ti->wlr_ti->current_enabled) {
                wlr_text_input_v3_send_commit_string(ti->wlr_ti, buf);
                wlr_text_input_v3_send_done(ti->wlr_ti);
                sent_ti = true;
            }
        }
    }
    if (!sent_ti && focused) {
        struct wlr_keyboard *kb = wlr_seat_get_keyboard(server->seat);
        uint32_t kc = 0;
        if (strcmp(buf, "ENTER") == 0) kc = 28;        /* KEY_ENTER */
        else if (strcmp(buf, "BACKSPACE") == 0) kc = 14; /* KEY_BACKSPACE */
        else if (strcmp(buf, " ") == 0) kc = 57;         /* KEY_SPACE */
        if (kc > 0 && kb) {
            struct timespec ts;
            clock_gettime(CLOCK_MONOTONIC, &ts);
            uint32_t ms = (uint32_t)(ts.tv_sec * 1000 + ts.tv_nsec / 1000000);
            wlr_seat_keyboard_notify_key(server->seat, ms, kc, WL_KEYBOARD_KEY_STATE_PRESSED);
            wlr_seat_keyboard_notify_key(server->seat, ms + 1, kc, WL_KEYBOARD_KEY_STATE_RELEASED);
        }
    }
    return 0;
}

static int setup_osk_socket(struct kain_server *server) {
    mkdir("/run/kain", 0755);
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK, 0);
    if (fd < 0) return -1;

    struct sockaddr_un addr = {0};
    addr.sun_family = AF_UNIX;
    snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", KAIN_OSK_SOCKET_PATH);
    unlink(KAIN_OSK_SOCKET_PATH);
    if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(fd);
        return -1;
    }
    chmod(KAIN_OSK_SOCKET_PATH, 0666);
    if (listen(fd, 8) < 0) {
        close(fd);
        return -1;
    }
    server->osk_sock_fd = fd;
    server->osk_event_source = wl_event_loop_add_fd(
        server->event_loop, fd, WL_EVENT_READABLE, osk_socket_dispatch, server);
    return 0;
}

/* ─── Keyboard handling ────────────────────────────────────────────────────── */
static void keyboard_modifiers(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_keyboard *kb = wl_container_of(listener, kb, modifiers);
    wlr_seat_set_keyboard(kb->server->seat, kb->wlr_keyboard);
    wlr_seat_keyboard_notify_modifiers(kb->server->seat,
        &kb->wlr_keyboard->modifiers);
}

static bool handle_compositor_shortcut(struct kain_server *server, uint32_t mods, xkb_keysym_t sym)
{
    bool alt_or_super = (mods & (WLR_MODIFIER_ALT | WLR_MODIFIER_LOGO)) != 0;
    if (alt_or_super && sym == XKB_KEY_Tab) {
        struct kain_view *v;
        wl_list_for_each_reverse(v, &server->views, link) {
            if (!v->is_shell && v->xdg_toplevel && v->xdg_toplevel->base) {
                focus_view(v, v->xdg_toplevel->base->surface);
                return true;
            }
        }
    }
    if ((mods & WLR_MODIFIER_LOGO) && (sym == XKB_KEY_l || sym == XKB_KEY_L)) {
        FILE *f = fopen("/run/kain/lock_requested", "w");
        if (f) { fputs("1\n", f); fclose(f); }
        return true;
    }
    return false;
}

static void keyboard_key(struct wl_listener *listener, void *data)
{
    struct kain_keyboard *kb = wl_container_of(listener, kb, key);
    struct kain_server *server = kb->server;
    const struct wlr_keyboard_key_event *event = data;

    if (event->state == WL_KEYBOARD_KEY_STATE_PRESSED) {
        uint32_t keycode = event->keycode + 8;
        const xkb_keysym_t *syms = NULL;
        int nsyms = xkb_state_key_get_syms(kb->wlr_keyboard->xkb_state, keycode, &syms);
        uint32_t mods = wlr_keyboard_get_modifiers(kb->wlr_keyboard);
        for (int i = 0; i < nsyms; i++) {
            if (handle_compositor_shortcut(server, mods, syms[i])) {
                return;
            }
        }
    }

    wlr_seat_set_keyboard(server->seat, kb->wlr_keyboard);
    wlr_seat_keyboard_notify_key(server->seat, event->time_msec,
        event->keycode, event->state);
}

static void keyboard_destroy(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_keyboard *kb = wl_container_of(listener, kb, destroy);
    wl_list_remove(&kb->modifiers.link);
    wl_list_remove(&kb->key.link);
    wl_list_remove(&kb->destroy.link);
    wl_list_remove(&kb->link);
    free(kb);
}

static void new_keyboard(struct kain_server *server,
                          struct wlr_input_device *device)
{
    struct wlr_keyboard *wlr_keyboard = wlr_keyboard_from_input_device(device);

    struct xkb_context *ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
    if (!ctx) {
        wlr_log(WLR_ERROR, "Keyboard unavailable: check /usr/share/X11/xkb");
        return;
    }
    struct xkb_rule_names names = {0};
    struct xkb_keymap *keymap =
        xkb_keymap_new_from_names(ctx, &names, XKB_KEYMAP_COMPILE_NO_FLAGS);
    if (!keymap || !wlr_keyboard_set_keymap(wlr_keyboard, keymap)) {
        wlr_log(WLR_ERROR, "Cannot install keyboard layout");
        if (keymap) xkb_keymap_unref(keymap);
        xkb_context_unref(ctx);
        return;
    }
    xkb_keymap_unref(keymap);
    xkb_context_unref(ctx);
    wlr_keyboard_set_repeat_info(wlr_keyboard, 25, 600);

    struct kain_keyboard *kb = calloc(1, sizeof(*kb));
    if (!kb) return;
    kb->server = server;
    kb->wlr_keyboard = wlr_keyboard;

    kb->modifiers.notify = keyboard_modifiers;
    wl_signal_add(&wlr_keyboard->events.modifiers, &kb->modifiers);

    kb->key.notify = keyboard_key;
    wl_signal_add(&wlr_keyboard->events.key, &kb->key);

    kb->destroy.notify = keyboard_destroy;
    wl_signal_add(&device->events.destroy, &kb->destroy);

    wlr_seat_set_keyboard(server->seat, wlr_keyboard);
    wl_list_insert(&server->keyboards, &kb->link);
}

static void emit_gesture_event(const char *ev)
{
    FILE *f = fopen("/run/kain/gesture_event", "w");
    if (f) {
        fprintf(f, "%s\n", ev);
        fclose(f);
    }
}

static void touch_down(struct wl_listener *listener, void *data)
{
    struct kain_touch *t = wl_container_of(listener, t, down);
    struct kain_server *server = t->server;
    const struct wlr_touch_down_event *ev = data;
    struct wlr_box box = {0};
    wlr_output_layout_get_box(server->output_layout, NULL, &box);
    double lx = ev->x * (box.width > 0 ? box.width : 1280);
    double ly = ev->y * (box.height > 0 ? box.height : 720);
    server->touch_down_x = ev->x;
    server->touch_down_y = ev->y;
    double sx = 0, sy = 0;
    struct wlr_surface *surface = NULL;
    struct kain_view *view = desktop_view_at(server, lx, ly, &surface, &sx, &sy);
    if (surface) {
        focus_view(view, surface);
        wlr_seat_touch_notify_down(server->seat, surface, ev->time_msec, ev->touch_id, sx, sy);
    }
}

static void touch_up(struct wl_listener *listener, void *data)
{
    struct kain_touch *t = wl_container_of(listener, t, up);
    struct kain_server *server = t->server;
    const struct wlr_touch_up_event *ev = data;
    wlr_seat_touch_notify_up(server->seat, ev->time_msec, ev->touch_id);
    if (server->touch_down_y > 0.88) {
        emit_gesture_event("HOME_SWIPE");
    } else if (server->touch_down_y < 0.12) {
        emit_gesture_event("SHADE_SWIPE");
    }
}

static void touch_motion(struct wl_listener *listener, void *data)
{
    struct kain_touch *t = wl_container_of(listener, t, motion);
    struct kain_server *server = t->server;
    const struct wlr_touch_motion_event *ev = data;
    struct wlr_box box = {0};
    wlr_output_layout_get_box(server->output_layout, NULL, &box);
    double lx = ev->x * (box.width > 0 ? box.width : 1280);
    double ly = ev->y * (box.height > 0 ? box.height : 720);
    double sx = 0, sy = 0;
    struct wlr_surface *surface = NULL;
    desktop_view_at(server, lx, ly, &surface, &sx, &sy);
    if (surface) {
        wlr_seat_touch_notify_motion(server->seat, ev->time_msec, ev->touch_id, sx, sy);
    }
}

static void touch_frame(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_touch *t = wl_container_of(listener, t, frame);
    wlr_seat_touch_notify_frame(t->server->seat);
}

static void touch_destroy(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_touch *t = wl_container_of(listener, t, destroy);
    wl_list_remove(&t->down.link);
    wl_list_remove(&t->up.link);
    wl_list_remove(&t->motion.link);
    wl_list_remove(&t->frame.link);
    wl_list_remove(&t->destroy.link);
    wl_list_remove(&t->link);
    free(t);
}

static void new_touch(struct kain_server *server, struct wlr_input_device *device)
{
    struct wlr_touch *wt = wlr_touch_from_input_device(device);
    struct kain_touch *t = calloc(1, sizeof(*t));
    if (!t) return;
    t->server = server;
    t->wlr_touch = wt;
    t->down.notify = touch_down;
    t->up.notify = touch_up;
    t->motion.notify = touch_motion;
    t->frame.notify = touch_frame;
    t->destroy.notify = touch_destroy;
    wl_signal_add(&wt->events.down, &t->down);
    wl_signal_add(&wt->events.up, &t->up);
    wl_signal_add(&wt->events.motion, &t->motion);
    wl_signal_add(&wt->events.frame, &t->frame);
    wl_signal_add(&device->events.destroy, &t->destroy);
    wl_list_insert(&server->touch_devices, &t->link);
    wlr_log(WLR_INFO, "[INPUT] Touch device registered: %s", device->name ? device->name : "touch");
}

static void switch_toggle(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(listener);
    const struct wlr_switch_toggle_event *ev = data;
    if (ev->switch_type == WLR_SWITCH_TYPE_TABLET_MODE) {
        FILE *f = fopen("/run/kain/tablet_mode", "w");
        if (f) {
            fputs(ev->switch_state == WLR_SWITCH_STATE_ON ? "tablet\n" : "laptop\n", f);
            fclose(f);
        }
        wlr_log(WLR_INFO, "[INPUT] SW_TABLET_MODE -> %s",
            ev->switch_state == WLR_SWITCH_STATE_ON ? "tablet" : "laptop");
    }
}

static void switch_destroy(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_switch *sw = wl_container_of(listener, sw, destroy);
    wl_list_remove(&sw->toggle.link);
    wl_list_remove(&sw->destroy.link);
    wl_list_remove(&sw->link);
    free(sw);
}

static void new_switch(struct kain_server *server, struct wlr_input_device *device)
{
    struct wlr_switch *wsw = wlr_switch_from_input_device(device);
    struct kain_switch *sw = calloc(1, sizeof(*sw));
    if (!sw) return;
    sw->server = server;
    sw->wlr_switch = wsw;
    sw->toggle.notify = switch_toggle;
    sw->destroy.notify = switch_destroy;
    wl_signal_add(&wsw->events.toggle, &sw->toggle);
    wl_signal_add(&device->events.destroy, &sw->destroy);
    wl_list_insert(&server->switch_devices, &sw->link);
}

static void server_new_input(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, new_input);
    struct wlr_input_device *device = data;

    switch (device->type) {
    case WLR_INPUT_DEVICE_KEYBOARD:
        new_keyboard(server, device);
        break;
    case WLR_INPUT_DEVICE_POINTER:
        wlr_cursor_attach_input_device(server->cursor, device);
        break;
    case WLR_INPUT_DEVICE_TOUCH:
        new_touch(server, device);
        break;
    case WLR_INPUT_DEVICE_SWITCH:
        new_switch(server, device);
        break;
    default:
        break;
    }

    uint32_t caps = WL_SEAT_CAPABILITY_POINTER;
    if (!wl_list_empty(&server->keyboards))
        caps |= WL_SEAT_CAPABILITY_KEYBOARD;
    if (!wl_list_empty(&server->touch_devices))
        caps |= WL_SEAT_CAPABILITY_TOUCH;
    wlr_seat_set_capabilities(server->seat, caps);
}

/* ─── Cursor: motion / button / axis ───────────────────────────────────────── */
static void process_cursor_motion(struct kain_server *server, uint32_t time)
{
    double sx, sy;
    struct wlr_seat *seat = server->seat;
    struct wlr_surface *surface = NULL;

    struct kain_view *view = desktop_view_at(server,
        server->cursor->x, server->cursor->y, &surface, &sx, &sy);

    if (!view) {
#if KAIN_WLR_017
        wlr_cursor_set_xcursor(server->cursor,
            server->xcursor_manager, "left_ptr");
#else
        wlr_xcursor_manager_set_cursor_image(server->xcursor_manager,
            "left_ptr", server->cursor);
#endif
    }
    if (surface) {
        wlr_seat_pointer_notify_enter(seat, surface, sx, sy);
        wlr_seat_pointer_notify_motion(seat, time, sx, sy);
    } else {
        wlr_seat_pointer_clear_focus(seat);
    }
}

static void cursor_motion(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, cursor_motion);
    const struct wlr_pointer_motion_event *event = data;
    wlr_cursor_move(server->cursor, &event->pointer->base,
        event->delta_x, event->delta_y);
    process_cursor_motion(server, event->time_msec);
}

static void cursor_motion_abs(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, cursor_motion_abs);
    const struct wlr_pointer_motion_absolute_event *event = data;
    wlr_cursor_warp_absolute(server->cursor, &event->pointer->base,
        event->x, event->y);
    process_cursor_motion(server, event->time_msec);
}

static void cursor_button(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, cursor_button);
    const struct wlr_pointer_button_event *event = data;

    wlr_seat_pointer_notify_button(server->seat,
        event->time_msec, event->button, event->state);

    double sx, sy;
    struct wlr_surface *surface = NULL;
    struct kain_view *view = desktop_view_at(server,
        server->cursor->x, server->cursor->y, &surface, &sx, &sy);

    if (event->state == WLR_BUTTON_RELEASED)
        server->grabbed_view = NULL;
    else
        focus_view(view, surface);
}

static void cursor_axis(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, cursor_axis);
    const struct wlr_pointer_axis_event *event = data;
    wlr_seat_pointer_notify_axis(server->seat,
        event->time_msec, event->orientation, event->delta,
        event->delta_discrete, event->source);
}

static void cursor_frame(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_server *server =
        wl_container_of(listener, server, cursor_frame);
    wlr_seat_pointer_notify_frame(server->seat);
}

static void request_cursor(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, request_cursor);
    const struct wlr_seat_pointer_request_set_cursor_event *event = data;
    if (event->seat_client == server->seat->pointer_state.focused_client) {
        wlr_cursor_set_surface(server->cursor,
            event->surface, event->hotspot_x, event->hotspot_y);
    }
}

static void request_set_selection(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, request_set_selection);
    const struct wlr_seat_request_set_selection_event *event = data;
    wlr_seat_set_selection(server->seat, event->source, event->serial);
}

/* ─── Signal handler ───────────────────────────────────────────────────────── */
static struct wl_display *g_display = NULL;

static void on_signal(int sig)
{
    wlr_log(WLR_INFO, "[COMPOSITOR] Signal %d received — shutting down", sig);
    if (g_display)
        wl_display_terminate(g_display);
}

static int is_valid_profile(const char *p)
{
    if (!p || !*p) return 0;
    return strcmp(p, "desktop") == 0 ||
           strcmp(p, "phone") == 0 ||
           strcmp(p, "tablet") == 0 ||
           strcmp(p, "tv") == 0;
}

/* ─── main ─────────────────────────────────────────────────────────────────── */
int main(int argc, char *argv[])
{
    wlr_log_init(WLR_DEBUG, NULL);

    wlr_log(WLR_INFO, "==============================================");
    wlr_log(WLR_INFO, "  %s v%s (wlroots %s)", KAIN_COMPOSITOR_NAME, KAIN_COMPOSITOR_VERSION, WLR_VERSION_STR);
    wlr_log(WLR_INFO, "==============================================");

    const char *env_profile = getenv("KAIN_PROFILE");
    const char *cli_profile = NULL;
    for (int i = 1; i < argc; i++) {
        if (strncmp(argv[i], "--profile=", 10) == 0) {
            cli_profile = argv[i] + 10;
        }
    }
    const char *profile = "desktop";
    if (is_valid_profile(env_profile)) {
        profile = env_profile;
    } else if (is_valid_profile(cli_profile)) {
        profile = cli_profile;
    }

    struct kain_server server = {0};
    server.profile = profile;
    server.osk_sock_fd = -1;
    wlr_log(WLR_INFO, "[COMPOSITOR] Profile: %s", profile);

    server.display = wl_display_create();
    if (!server.display) {
        wlr_log(WLR_ERROR, "Failed to create Wayland display");
        return 1;
    }
    server.event_loop = wl_display_get_event_loop(server.display);
    g_display = server.display;

#if KAIN_WLR_017
    server.backend = wlr_backend_autocreate(server.display, NULL);
#else
    server.backend = wlr_backend_autocreate(server.display);
#endif
    if (!server.backend) {
        wlr_log(WLR_ERROR, "Failed to create backend");
        return 1;
    }

    server.renderer = wlr_renderer_autocreate(server.backend);
    if (!server.renderer) {
        wlr_log(WLR_ERROR, "Failed to create renderer");
        return 1;
    }
    if (getenv("WLR_RENDERER") && strcmp(getenv("WLR_RENDERER"), "pixman") == 0) {
        FILE *sw = fopen("/run/kain-sw-renderer", "w");
        if (sw) { fputs("pixman\n", sw); fclose(sw); }
    } else {
        unlink("/run/kain-sw-renderer");
    }
    wlr_renderer_init_wl_display(server.renderer, server.display);

    server.allocator = wlr_allocator_autocreate(
        server.backend, server.renderer);
    if (!server.allocator) {
        wlr_log(WLR_ERROR, "Failed to create allocator");
        return 1;
    }

#if KAIN_WLR_017
    server.compositor = wlr_compositor_create(server.display, 5, server.renderer);
#else
    server.compositor = wlr_compositor_create(server.display, server.renderer);
#endif
    server.subcompositor = wlr_subcompositor_create(server.display);
    server.data_device_manager = wlr_data_device_manager_create(server.display);

    /* ── Scene graph + ordered layers (backdrop < shell_layer < app_layer < overlay_layer) ── */
    server.scene = wlr_scene_create();
    if (!server.scene) {
        wlr_log(WLR_ERROR, "Failed to create scene");
        return 1;
    }
    const float bg_obsidian[4] = { 0.027f, 0.039f, 0.071f, 1.0f }; /* #070A12 */
    wlr_scene_rect_create(&server.scene->tree, 3840, 2160, bg_obsidian);
    server.shell_layer = wlr_scene_tree_create(&server.scene->tree);
    server.app_layer = wlr_scene_tree_create(&server.scene->tree);
    server.overlay_layer = wlr_scene_tree_create(&server.scene->tree);

    server.output_layout = wlr_output_layout_create();
#if KAIN_WLR_017
    server.scene_layout = wlr_scene_attach_output_layout(
        server.scene, server.output_layout);
#else
    wlr_scene_attach_output_layout(server.scene, server.output_layout);
#endif

    server.xdg_shell = wlr_xdg_shell_create(server.display, 3);
    server.new_xdg_surface.notify = server_new_xdg_surface;
    wl_signal_add(&server.xdg_shell->events.new_surface,
        &server.new_xdg_surface);

#if KAIN_WLR_017
    server.layer_shell = wlr_layer_shell_v1_create(server.display, 4);
#else
    server.layer_shell = wlr_layer_shell_v1_create(server.display);
#endif

    server.seat = wlr_seat_create(server.display, "seat0");
    server.request_cursor.notify = request_cursor;
    wl_signal_add(&server.seat->events.request_set_cursor,
        &server.request_cursor);
    server.request_set_selection.notify = request_set_selection;
    wl_signal_add(&server.seat->events.request_set_selection,
        &server.request_set_selection);

    server.cursor = wlr_cursor_create();
    wlr_cursor_attach_output_layout(server.cursor, server.output_layout);
    server.xcursor_manager = wlr_xcursor_manager_create("default", 24);
    wlr_xcursor_manager_load(server.xcursor_manager, 1.0f);

    server.cursor_motion.notify = cursor_motion;
    wl_signal_add(&server.cursor->events.motion, &server.cursor_motion);
    server.cursor_motion_abs.notify = cursor_motion_abs;
    wl_signal_add(&server.cursor->events.motion_absolute,
        &server.cursor_motion_abs);
    server.cursor_button.notify = cursor_button;
    wl_signal_add(&server.cursor->events.button, &server.cursor_button);
    server.cursor_axis.notify = cursor_axis;
    wl_signal_add(&server.cursor->events.axis, &server.cursor_axis);
    server.cursor_frame.notify = cursor_frame;
    wl_signal_add(&server.cursor->events.frame, &server.cursor_frame);

    wl_list_init(&server.keyboards);
    wl_list_init(&server.touch_devices);
    wl_list_init(&server.switch_devices);
    wl_list_init(&server.text_inputs);
    server.new_input.notify = server_new_input;
    wl_signal_add(&server.backend->events.new_input, &server.new_input);

    wl_list_init(&server.outputs);
    wl_list_init(&server.views);
    server.new_output.notify = server_new_output;
    wl_signal_add(&server.backend->events.new_output, &server.new_output);

    /* ── Extra protocols (SERVER_SIDE decoration, screencopy, text-input-v3, virtual-keyboard) ── */
    server.screencopy = wlr_screencopy_manager_v1_create(server.display);
    server.viewporter = wlr_viewporter_create(server.display);
    server.xdg_output_manager =
        wlr_xdg_output_manager_v1_create(server.display, server.output_layout);
    server.xdg_decoration_manager =
        wlr_xdg_decoration_manager_v1_create(server.display);
    server.new_toplevel_decoration.notify = server_new_toplevel_decoration;
    wl_signal_add(&server.xdg_decoration_manager->events.new_toplevel_decoration,
        &server.new_toplevel_decoration);

    server.text_input_manager = wlr_text_input_manager_v3_create(server.display);
    server.new_text_input.notify = server_new_text_input;
    wl_signal_add(&server.text_input_manager->events.text_input, &server.new_text_input);

    server.virtual_keyboard_manager = wlr_virtual_keyboard_manager_v1_create(server.display);
    server.new_virtual_keyboard.notify = server_new_virtual_keyboard;
    wl_signal_add(&server.virtual_keyboard_manager->events.new_virtual_keyboard,
        &server.new_virtual_keyboard);

    setup_osk_socket(&server);

    signal(SIGINT,  on_signal);
    signal(SIGTERM, on_signal);

    if (!getenv("XDG_RUNTIME_DIR")) {
        setenv("XDG_RUNTIME_DIR", "/tmp", 1);
    }

    const char *socket = wl_display_add_socket_auto(server.display);
    if (!socket) {
        wlr_log(WLR_ERROR, "Failed to create Wayland socket");
        return 1;
    }

    if (!wlr_backend_start(server.backend)) {
        wlr_log(WLR_ERROR, "Failed to start backend");
        return 1;
    }

    setenv("WAYLAND_DISPLAY", socket, true);
    setenv("KAIN_PROFILE", profile, 1);

    wlr_log(WLR_INFO, "[COMPOSITOR] Wayland socket: %s", socket);
    wlr_log(WLR_INFO, "[COMPOSITOR] Running event loop...");

    if (fork() == 0) {
        setenv("KAIN_PROFILE", profile, 1);
        execl("/usr/bin/kain-shell", "kain-shell", NULL);
        execl("/usr/bin/foot", "foot", NULL);
        execl("/usr/bin/weston-terminal", "weston-terminal", NULL);
        _exit(1);
    }

    wl_display_run(server.display);

    wlr_log(WLR_INFO, "[COMPOSITOR] Total frames rendered: %lu", server.frame_count);
    wlr_log(WLR_INFO, "[COMPOSITOR] Last frame rate: %.1f Hz", server.frame_rate_hz);

    if (server.osk_event_source) wl_event_source_remove(server.osk_event_source);
    if (server.osk_sock_fd >= 0) {
        close(server.osk_sock_fd);
        unlink(KAIN_OSK_SOCKET_PATH);
    }
    wl_display_destroy_clients(server.display);
    wlr_scene_node_destroy(&server.scene->tree.node);
    wlr_xcursor_manager_destroy(server.xcursor_manager);
    wlr_cursor_destroy(server.cursor);
    wlr_allocator_destroy(server.allocator);
    wlr_renderer_destroy(server.renderer);
    wlr_backend_destroy(server.backend);
    wl_display_destroy(server.display);

    return 0;
}
