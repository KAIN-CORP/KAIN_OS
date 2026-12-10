# kain-compositor Makefile
# Builds the KAIN_OS Wayland compositor using wlroots

CC              ?= gcc
PKG_CONFIG      ?= pkg-config
WAYLAND_SCANNER ?= wayland-scanner
PROTO_DIR       := protocols

CFLAGS  := -Wall -Wextra -Wshadow -Wpointer-arith -Wstrict-prototypes \
           -std=c11 -O2 -g -I$(PROTO_DIR) -Isrc \
           $(shell $(PKG_CONFIG) --cflags wlroots wayland-server libinput xkbcommon)
LDFLAGS := $(shell $(PKG_CONFIG) --libs wlroots wayland-server libinput xkbcommon) \
           -lm

GEN_HDRS := $(PROTO_DIR)/xdg-shell-protocol.h $(PROTO_DIR)/wlr-layer-shell-unstable-v1-protocol.h
SRCS     := src/main.c
OBJS     := $(SRCS:.c=.o)
TARGET   := kain-compositor

.PHONY: all clean install

all: $(GEN_HDRS) $(TARGET)

$(PROTO_DIR)/xdg-shell-protocol.h: $(PROTO_DIR)/xdg-shell.xml
	$(WAYLAND_SCANNER) server-header $< $@

$(PROTO_DIR)/wlr-layer-shell-unstable-v1-protocol.h: $(PROTO_DIR)/wlr-layer-shell-unstable-v1.xml
	$(WAYLAND_SCANNER) server-header $< $@

$(TARGET): $(OBJS)
	$(CC) $(OBJS) -o $@ $(LDFLAGS)
	@echo "[COMPOSITOR] Built: $(TARGET)"

%.o: %.c $(GEN_HDRS)
	$(CC) $(CFLAGS) -c $< -o $@

install: $(TARGET)
	install -Dm755 $(TARGET) /usr/bin/$(TARGET)
	@echo "[COMPOSITOR] Installed to /usr/bin/$(TARGET)"

clean:
	rm -f $(OBJS) $(TARGET) $(GEN_HDRS)
	@echo "[COMPOSITOR] Cleaned."
