/*
 * kain-compositor — KAIN_OS Wayland Compositor
 *
 * Built on wlroots. Provides:
 *  - Wayland protocol server (xdg-shell, layer-shell, input-method)
 *  - GPU-accelerated rendering via wlr_renderer (OpenGL ES / Vulkan)
 *  - 60/120 Hz frame pacing with adaptive sync
 *  - Per-output transforms for all form factors
 *  - IPC socket for shell integration (kain-shell)
 *
 * Architecture:
 *   main() → kain_compositor_create()
 *             ├── wlr_backend_autocreate()  (DRM+libinput or headless)
 *             ├── wlr_renderer_autocreate() (OpenGL ES / Vulkan)
 *             ├── wlr_scene_create()        (scene-graph compositor)
 *             ├── wlr_xdg_shell_create()    (app windows)
 *             ├── wlr_layer_shell_create()  (shell panels, lockscreen)
 *             └── wl_display_run()          (event loop)
 *
 * License: MIT
 * SPDX-License-Identifier: MIT
 */

#define _POSIX_C_SOURCE 200809L

#include <assert.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/time.h>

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
#include <wlr/types/wlr_touch.h>
#include <wlr/types/wlr_viewporter.h>
#include <xkbcommon/xkbcommon-keysyms.h>
#include <wlr/types/wlr_xcursor_manager.h>
#include <wlr/types/wlr_xdg_output_v1.h>
#include <wlr/types/wlr_xdg_decoration_v1.h>
#include <wlr/types/wlr_xdg_shell.h>
#include <wlr/util/box.h>
#include <wlr/util/log.h>

#include "compositor.h"

/* ─── Version ─────────────────────────────────────────────────────────────── */
#define KAIN_COMPOSITOR_VERSION "0.1.0"
#define KAIN_COMPOSITOR_NAME    "kain-compositor"
#define KAIN_WLR_017            (WLR_VERSION_NUM >= ((0 << 16) | (17 << 8) | 0))
#define KAIN_UNUSED(x)          ((void)(x))

/* ─── Global compositor state ────────────────────────────────────────────────
 * kain_server holds the entire compositor lifetime state.
 * Created once in main(), passed by pointer everywhere.
 */
struct kain_server {
    struct wl_display          *display;
    struct wl_event_loop       *event_loop;
    struct wlr_backend         *backend;
    struct wlr_renderer        *renderer;
    struct wlr_allocator       *allocator;
    struct wlr_scene           *scene;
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

    /* Lists */
    struct wl_list outputs;     /* kain_output list */
    struct wl_list views;       /* kain_view list (xdg toplevels) */
    struct wl_list layer_views; /* kain_layer_surface list */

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
    struct wl_listener new_input;
    struct wl_listener cursor_motion;
    struct wl_listener cursor_motion_abs;
    struct wl_listener cursor_button;
    struct wl_listener cursor_axis;
    struct wl_listener cursor_frame;
    struct wl_listener request_cursor;
    struct wl_listener request_set_selection;

    /* Perf stats */
    uint64_t frame_count;
    struct timespec last_frame_time;
    double frame_rate_hz;
    const char *profile; /* "desktop", "phone", "tablet", "tv" */
};

/* ─── Per-output state ───────────────────────────────────────────────────────
 * One kain_output per physical or virtual display.
 */
struct kain_output {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_output  *wlr_output;
    struct wlr_scene_output *scene_output;

    struct wl_listener frame;
    struct wl_listener request_state;
    struct wl_listener destroy;

    /* Frame timing */
    struct timespec last_frame;
    uint32_t target_hz;   /* 60 or 120 */
};

/* ─── Per-view (window) state ────────────────────────────────────────────────
 * One kain_view per xdg_toplevel (app window).
 */
struct kain_view {
    struct wl_list link;
    struct kain_server *server;
    struct wlr_xdg_toplevel *xdg_toplevel;
    struct wlr_scene_tree *scene_tree;
    int x, y; /* position in layout coordinates */

    struct wl_listener map;
    struct wl_listener unmap;
    struct wl_listener destroy;
    struct wl_listener request_move;
    struct wl_listener request_resize;
    struct wl_listener request_maximize;
    struct wl_listener request_fullscreen;
};

/* ─── Per-keyboard state ─────────────────────────────────────────────────────
 */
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

/* ─── Forward declarations ───────────────────────────────────────────────────
 */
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

/* ─── Helper: find view at cursor position ───────────────────────────────────
 */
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

/* ─── Focus a view ───────────────────────────────────────────────────────────
 */
static void focus_view(struct kain_view *view, struct wlr_surface *surface)
{
    if (!view) return;

    struct kain_server *server = view->server;
    struct wlr_seat *seat = server->seat;
    struct wlr_surface *prev_surface = seat->keyboard_state.focused_surface;

    if (prev_surface == surface) return; /* already focused */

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

    /* Move to top of stack */
    wlr_scene_node_raise_to_top(&view->scene_tree->node);
    wl_list_remove(&view->link);
    wl_list_insert(&server->views, &view->link);

    /* Activate and focus */
    wlr_xdg_toplevel_set_activated(view->xdg_toplevel, true);
    struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(seat);
    if (keyboard) {
        wlr_seat_keyboard_notify_enter(seat, surface,
            keyboard->keycodes, keyboard->num_keycodes,
            &keyboard->modifiers);
    }
}

/* ─── Output: frame callback ─────────────────────────────────────────────────
 * Called once per VSync (60Hz or 120Hz).
 * This is where we render the scene and track frame timing.
 */
static void output_frame(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_output *output = wl_container_of(listener, output, frame);
    struct wlr_scene_output *scene_output = output->scene_output;

    /* Render the scene */
#if KAIN_WLR_017
    wlr_scene_output_commit(scene_output, NULL);
#else
    wlr_scene_output_commit(scene_output);
#endif

    /* Notify Wayland clients that the frame is complete */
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

/* ─── Output: state request ──────────────────────────────────────────────────
 */
static void output_request_state(struct wl_listener *listener, void *data)
{
#if KAIN_WLR_017
    struct kain_output *output =
        wl_container_of(listener, output, request_state);
    const struct wlr_output_event_request_state *event = data;
    wlr_output_commit_state(output->wlr_output, event->state);
#else
    KAIN_UNUSED(listener);
    KAIN_UNUSED(data);
#endif
}

/* ─── Output: destroy ────────────────────────────────────────────────────────
 */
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

/* ─── New output: configure and add to layout ────────────────────────────────
 */
static void server_new_output(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, new_output);
    struct wlr_output *wlr_output = data;

    /* Initialize renderer for this output */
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

    /* Create kain_output */
    struct kain_output *output = calloc(1, sizeof(*output));
    if (!output) {
        wlr_log(WLR_ERROR, "OOM: could not allocate kain_output");
        return;
    }
    output->server = server;
    output->wlr_output = wlr_output;
    output->target_hz = mode ? (mode->refresh / 1000) : 60;

    /* Add to layout and bind scene output */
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

    /* Listeners */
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

    wlr_log(WLR_INFO, "[COMPOSITOR] Output connected: %s (%dx%d @ %dHz)",
        wlr_output->name,
        wlr_output->width, wlr_output->height,
        output->target_hz);
}

/* ─── XDG surface: new app window ────────────────────────────────────────────
 */
static void server_new_toplevel_decoration(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(listener);
    struct wlr_xdg_toplevel_decoration_v1 *dec = data;
    wlr_xdg_toplevel_decoration_v1_set_mode(
        dec, WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE);
}

static void server_new_xdg_surface(struct wl_listener *listener, void *data)
{
    struct kain_server *server =
        wl_container_of(listener, server, new_xdg_surface);
    struct wlr_xdg_surface *xdg_surface = data;

    /* Only handle toplevels (not popups) at the top level */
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
    view->scene_tree = wlr_scene_xdg_surface_create(
        &server->scene->tree, xdg_surface);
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

    /* Configure shell / app initial size from active output layout */
    struct wlr_box out_box = {0};
    wlr_output_layout_get_box(server->output_layout, NULL, &out_box);
    if (out_box.width > 0 && out_box.height > 0) {
        if (wl_list_empty(&server->views)) {
            wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, true);
            wlr_xdg_toplevel_set_size(view->xdg_toplevel, out_box.width, out_box.height);
        } else if (out_box.width < 800) {
            int aw = out_box.width - 16;
            int ah = out_box.height - 140;
            if (aw < 280) aw = out_box.width;
            if (ah < 320) ah = out_box.height - 80;
            wlr_xdg_toplevel_set_size(view->xdg_toplevel, aw, ah);
            wlr_scene_node_set_position(&view->scene_tree->node, (out_box.width - aw) / 2, 58);
        } else {
            int aw = out_box.width - 120;
            int ah = out_box.height - 170;
            if (aw > 920) aw = 920;
            if (ah > 560) ah = 560;
            wlr_xdg_toplevel_set_size(view->xdg_toplevel, aw, ah);
            wlr_scene_node_set_position(&view->scene_tree->node,
                                        (out_box.width - aw) / 2, 68);
        }
    }
}

static void xdg_toplevel_map(struct wl_listener *listener, void *data)
{
    KAIN_UNUSED(data);
    struct kain_view *view = wl_container_of(listener, view, map);
    wl_list_insert(&view->server->views, &view->link);
    focus_view(view, view->xdg_toplevel->base->surface);
    wlr_log(WLR_INFO, "[VIEW] Mapped: %s",
        view->xdg_toplevel->title ? view->xdg_toplevel->title : "(untitled)");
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
    free(view);
}

/* ─── Keyboard handling ──────────────────────────────────────────────────────
 */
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
        if (wl_list_length(&server->views) >= 2) {
            struct kain_view *next_view = wl_container_of(server->views.prev, next_view, link);
            if (next_view && next_view->xdg_toplevel && next_view->xdg_toplevel->base) {
                focus_view(next_view, next_view->xdg_toplevel->base->surface);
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

    /* Send key event to focused client */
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

    /* Set US layout with the OS repeat rate */
    struct xkb_context *ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
    struct xkb_rule_names names = {0};
    struct xkb_keymap *keymap =
        xkb_keymap_new_from_names(ctx, &names, XKB_KEYMAP_COMPILE_NO_FLAGS);
    wlr_keyboard_set_keymap(wlr_keyboard, keymap);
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

/* ─── Input device handling ──────────────────────────────────────────────────
 */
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

    /* Update seat capabilities */
    uint32_t caps = WL_SEAT_CAPABILITY_POINTER;
    if (!wl_list_empty(&server->keyboards))
        caps |= WL_SEAT_CAPABILITY_KEYBOARD;
    if (!wl_list_empty(&server->touch_devices))
        caps |= WL_SEAT_CAPABILITY_TOUCH;
    wlr_seat_set_capabilities(server->seat, caps);
}

/* ─── Cursor: motion / button / axis ─────────────────────────────────────────
 */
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

/* ─── Signal handler ─────────────────────────────────────────────────────────
 */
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

/* ─── main ───────────────────────────────────────────────────────────────────
 */
int main(int argc, char *argv[])
{
    wlr_log_init(WLR_DEBUG, NULL);

    wlr_log(WLR_INFO, "==============================================");
    wlr_log(WLR_INFO, "  %s v%s (wlroots %s)", KAIN_COMPOSITOR_NAME, KAIN_COMPOSITOR_VERSION, WLR_VERSION_STR);
    wlr_log(WLR_INFO, "==============================================");

    /* Resolve profile: valid KAIN_PROFILE env var > --profile=<name> CLI > "desktop" */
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
    wlr_log(WLR_INFO, "[COMPOSITOR] Profile: %s", profile);

    /* ── Create Wayland display ── */
    server.display = wl_display_create();
    if (!server.display) {
        wlr_log(WLR_ERROR, "Failed to create Wayland display");
        return 1;
    }
    g_display = server.display;

    /* ── Backend (DRM+libinput or headless fallback) ── */
#if KAIN_WLR_017
    server.backend = wlr_backend_autocreate(server.display, NULL);
#else
    server.backend = wlr_backend_autocreate(server.display);
#endif
    if (!server.backend) {
        wlr_log(WLR_ERROR, "Failed to create backend");
        return 1;
    }

    /* ── Renderer (OpenGL ES / Vulkan / Pixman via autodetect) ── */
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

    /* ── Allocator ── */
    server.allocator = wlr_allocator_autocreate(
        server.backend, server.renderer);
    if (!server.allocator) {
        wlr_log(WLR_ERROR, "Failed to create allocator");
        return 1;
    }

    /* ── Protocol globals ── */
#if KAIN_WLR_017
    server.compositor = wlr_compositor_create(server.display, 5, server.renderer);
#else
    server.compositor = wlr_compositor_create(server.display, server.renderer);
#endif
    server.subcompositor = wlr_subcompositor_create(server.display);
    server.data_device_manager = wlr_data_device_manager_create(server.display);

    /* ── Scene graph + Obsidian Neon backdrop ── */
    server.scene = wlr_scene_create();
    if (!server.scene) {
        wlr_log(WLR_ERROR, "Failed to create scene");
        return 1;
    }
    const float bg_obsidian[4] = { 0.031f, 0.047f, 0.086f, 1.0f };
    wlr_scene_rect_create(&server.scene->tree, 3840, 2160, bg_obsidian);

    /* ── Output layout ── */
    server.output_layout = wlr_output_layout_create();
#if KAIN_WLR_017
    server.scene_layout = wlr_scene_attach_output_layout(
        server.scene, server.output_layout);
#else
    wlr_scene_attach_output_layout(server.scene, server.output_layout);
#endif

    /* ── XDG shell (app windows) ── */
    server.xdg_shell = wlr_xdg_shell_create(server.display, 3);
    server.new_xdg_surface.notify = server_new_xdg_surface;
    wl_signal_add(&server.xdg_shell->events.new_surface,
        &server.new_xdg_surface);

    /* ── Layer shell (panels, lockscreen) ── */
#if KAIN_WLR_017
    server.layer_shell = wlr_layer_shell_v1_create(server.display, 4);
#else
    server.layer_shell = wlr_layer_shell_v1_create(server.display);
#endif

    /* ── Seat ── */
    server.seat = wlr_seat_create(server.display, "seat0");
    server.request_cursor.notify = request_cursor;
    wl_signal_add(&server.seat->events.request_set_cursor,
        &server.request_cursor);
    server.request_set_selection.notify = request_set_selection;
    wl_signal_add(&server.seat->events.request_set_selection,
        &server.request_set_selection);

    /* ── Cursor ── */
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

    /* ── Input ── */
    wl_list_init(&server.keyboards);
    wl_list_init(&server.touch_devices);
    wl_list_init(&server.switch_devices);
    server.new_input.notify = server_new_input;
    wl_signal_add(&server.backend->events.new_input, &server.new_input);

    /* ── Outputs ── */
    wl_list_init(&server.outputs);
    wl_list_init(&server.views);
    server.new_output.notify = server_new_output;
    wl_signal_add(&server.backend->events.new_output, &server.new_output);

    /* ── Extra protocols ── */
    server.screencopy = wlr_screencopy_manager_v1_create(server.display);
    server.viewporter = wlr_viewporter_create(server.display);
    server.xdg_output_manager =
        wlr_xdg_output_manager_v1_create(server.display, server.output_layout);
    server.xdg_decoration_manager =
        wlr_xdg_decoration_manager_v1_create(server.display);
    server.new_toplevel_decoration.notify = server_new_toplevel_decoration;
    wl_signal_add(&server.xdg_decoration_manager->events.new_toplevel_decoration,
        &server.new_toplevel_decoration);

    /* ── Signals ── */
    signal(SIGINT,  on_signal);
    signal(SIGTERM, on_signal);

    /* ── Ensure XDG_RUNTIME_DIR exists before binding Wayland socket ── */
    if (!getenv("XDG_RUNTIME_DIR")) {
        setenv("XDG_RUNTIME_DIR", "/tmp", 1);
    }

    /* ── Start backend ── */
    const char *socket = wl_display_add_socket_auto(server.display);
    if (!socket) {
        wlr_log(WLR_ERROR, "Failed to create Wayland socket");
        return 1;
    }

    if (!wlr_backend_start(server.backend)) {
        wlr_log(WLR_ERROR, "Failed to start backend");
        return 1;
    }

    /* Set WAYLAND_DISPLAY and KAIN_PROFILE so child processes receive resolved settings */
    setenv("WAYLAND_DISPLAY", socket, true);
    setenv("KAIN_PROFILE", profile, 1);

    wlr_log(WLR_INFO, "[COMPOSITOR] Wayland socket: %s", socket);
    wlr_log(WLR_INFO, "[COMPOSITOR] Running event loop...");

    /* ── Launch shell (kain-shell) as a Wayland client ── */
    if (fork() == 0) {
        setenv("KAIN_PROFILE", profile, 1);
        execl("/usr/bin/kain-shell", "kain-shell", NULL);
        /* Fallback: launch a terminal if kain-shell is not installed */
        execl("/usr/bin/foot", "foot", NULL);
        execl("/usr/bin/weston-terminal", "weston-terminal", NULL);
        _exit(1);
    }

    /* ── Main event loop ── */
    wl_display_run(server.display);

    wlr_log(WLR_INFO, "[COMPOSITOR] Total frames rendered: %lu", server.frame_count);
    wlr_log(WLR_INFO, "[COMPOSITOR] Last frame rate: %.1f Hz", server.frame_rate_hz);

    /* Cleanup */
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
