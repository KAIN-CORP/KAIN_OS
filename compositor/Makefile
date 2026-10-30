# kain-compositor Makefile
# Builds the KAIN_OS Wayland compositor using wlroots

CC      := gcc
CFLAGS  := -Wall -Wextra -Wshadow -Wpointer-arith -Wstrict-prototypes \
           -std=c11 -O2 -g \
           $(shell pkg-config --cflags wlroots wayland-server libinput xkbcommon)
LDFLAGS := $(shell pkg-config --libs wlroots wayland-server libinput xkbcommon) \
           -lm

SRCS    := src/main.c
OBJS    := $(SRCS:.c=.o)
TARGET  := kain-compositor

.PHONY: all clean install

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CC) $(OBJS) -o $@ $(LDFLAGS)
	@echo "[COMPOSITOR] Built: $(TARGET)"

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

install: $(TARGET)
	install -Dm755 $(TARGET) /usr/bin/$(TARGET)
	@echo "[COMPOSITOR] Installed to /usr/bin/$(TARGET)"

clean:
	rm -f $(OBJS) $(TARGET)
	@echo "[COMPOSITOR] Cleaned."
