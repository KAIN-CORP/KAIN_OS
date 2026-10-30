/*
 * compositor.h — Public interface for kain-compositor internals
 * SPDX-License-Identifier: MIT
 */
#pragma once

#include <stdint.h>
#include <wayland-server-core.h>

/* Opaque forward declarations */
struct kain_server;
struct kain_view;
struct kain_output;
struct kain_keyboard;

/* Version info */
#define KAIN_COMPOSITOR_VERSION_MAJOR 0
#define KAIN_COMPOSITOR_VERSION_MINOR 1
#define KAIN_COMPOSITOR_VERSION_PATCH 0

/* IPC socket path for shell communication */
#define KAIN_IPC_SOCKET_PATH "/tmp/kain-compositor.sock"

/*
 * kain_compositor_get_version - Returns the compositor version string.
 * Returns a static string "MAJOR.MINOR.PATCH".
 */
const char *kain_compositor_get_version(void);
