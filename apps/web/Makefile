CC ?= gcc
PKG_CONFIG ?= pkg-config
CFLAGS ?= -O2 -Wall -Wextra
WEBKIT_PC := $(shell $(PKG_CONFIG) --exists webkit2gtk-4.1 && echo webkit2gtk-4.1 || echo webkit2gtk-4.0)
GTK_CFLAGS := $(shell $(PKG_CONFIG) --cflags gtk+-3.0 $(WEBKIT_PC))
GTK_LIBS := $(shell $(PKG_CONFIG) --libs gtk+-3.0 $(WEBKIT_PC))

all: kain-web

kain-web: kain_web.c
	$(CC) $(CFLAGS) $(GTK_CFLAGS) -o $@ $< $(GTK_LIBS)

clean:
	rm -f kain-web
