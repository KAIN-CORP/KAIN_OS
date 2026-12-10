CC              ?= gcc
PKG_CONFIG      ?= pkg-config
WAYLAND_SCANNER ?= wayland-scanne
PROTO_DIR       := ../../compositor/protocols

CFLAGS  := -Wall -Wextra -O2 -std=c11 -I$(PROTO_DIR) $(shell $(PKG_CONFIG) --cflags wayland-client)
LDFLAGS := $(shell $(PKG_CONFIG) --libs wayland-client) -lm

GEN_H := $(PROTO_DIR)/xdg-shell-client-protocol.h
GEN_C := $(PROTO_DIR)/xdg-shell-protocol.c
TARGET := kain-shell

.PHONY: all clean

all: $(TARGET)

$(GEN_H): $(PROTO_DIR)/xdg-shell.xml
	$(WAYLAND_SCANNER) client-header $< $@

$(GEN_C): $(PROTO_DIR)/xdg-shell.xml
	$(WAYLAND_SCANNER) private-code $< $@

$(TARGET): kain_shell.c $(GEN_H) $(GEN_C)
	$(CC) $(CFLAGS) kain_shell.c $(GEN_C) -o $@ $(LDFLAGS)
	@echo "[SHELL] Built native Wayland client: $(TARGET)"

clean:
	rm -f $(TARGET) $(GEN_H) $(GEN_C)
