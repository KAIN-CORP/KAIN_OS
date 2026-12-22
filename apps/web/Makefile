CC ?= gcc
PKG_CONFIG ?= pkg-config
CFLAGS ?= -O2 -Wall -Wextra -Wno-deprecated-declarations
WEBKIT_PC := $(shell $(PKG_CONFIG) --exists webkit2gtk-4.1 && echo webkit2gtk-4.1 || echo webkit2gtk-4.0)
PKGS := gtk+-3.0 $(WEBKIT_PC) sqlite3 gio-2.0
PKG_CFLAGS := $(shell $(PKG_CONFIG) --cflags $(PKGS))
PKG_LIBS := $(shell $(PKG_CONFIG) --libs $(PKGS))

PREFIX ?= /usr
DATADIR ?= $(PREFIX)/share/kain/web

all: kain-web

kain-web: kain_web.c
	$(CC) $(CFLAGS) $(PKG_CFLAGS) -o $@ $< $(PKG_LIBS)

install: kain-web
	install -d $(DESTDIR)$(PREFIX)/bin $(DESTDIR)$(DATADIR)/pwa_demo
	install -m 0755 kain-web $(DESTDIR)$(PREFIX)/bin/kain-web
	install -m 0644 content_filter.json $(DESTDIR)$(DATADIR)/content_filter.json
	install -m 0644 test_page.html $(DESTDIR)$(DATADIR)/index.html
	install -m 0644 ui/about.html $(DESTDIR)$(DATADIR)/about.html
	install -m 0644 ui/newtab.html $(DESTDIR)$(DATADIR)/newtab.html
	install -m 0644 ui/media_test.html $(DESTDIR)$(DATADIR)/media_test.html
	install -m 0644 ui/pwa_demo/index.html $(DESTDIR)$(DATADIR)/pwa_demo/index.html
	install -m 0644 ui/pwa_demo/manifest.webmanifest $(DESTDIR)$(DATADIR)/pwa_demo/manifest.webmanifest
	install -m 0644 ui/pwa_demo/sw.js $(DESTDIR)$(DATADIR)/pwa_demo/sw.js
	install -m 0644 ui/pwa_demo/icon.svg $(DESTDIR)$(DATADIR)/pwa_demo/icon.svg

clean:
	rm -f kain-web
