CC              ?= gcc
PKG_CONFIG      ?= pkg-config
WAYLAND_SCANNER ?= wayland-scanner
PROTO_DIR       := ../../compositor/protocols
SHELL_DIR       := ../../shell/wayland

CFLAGS  := -Wall -Wextra -O2 -std=c11 -D_GNU_SOURCE -D_POSIX_C_SOURCE=200809L -I$(PROTO_DIR) -I$(SHELL_DIR) $(shell $(PKG_CONFIG) --cflags wayland-client)
LDFLAGS := $(shell $(PKG_CONFIG) --libs wayland-client) -lm

GEN_H := $(PROTO_DIR)/xdg-shell-client-protocol.h
GEN_C := $(PROTO_DIR)/xdg-shell-protocol.c

.PHONY: all clean

all: kain-settings kain-files

$(GEN_H): $(PROTO_DIR)/xdg-shell.xml
	$(WAYLAND_SCANNER) client-header $< $@

$(GEN_C): $(PROTO_DIR)/xdg-shell.xml
	$(WAYLAND_SCANNER) private-code $< $@

kain-settings: kain_settings.c $(SHELL_DIR)/kain_wl.h $(GEN_H) $(GEN_C)
	$(CC) $(CFLAGS) kain_settings.c $(GEN_C) -o $@ $(LDFLAGS)
	@echo "[APPS] Built native Wayland app: $@"

kain-files: kain_files.c $(SHELL_DIR)/kain_wl.h $(GEN_H) $(GEN_C)
	$(CC) $(CFLAGS) kain_files.c $(GEN_C) -o $@ $(LDFLAGS)
	@echo "[APPS] Built native Wayland app: $@"

clean:
	rm -f kain-settings kain-files
