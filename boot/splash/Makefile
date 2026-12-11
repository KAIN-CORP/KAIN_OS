ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -O2 -Wall -Wextra -Werror
LDFLAGS ?= -static

all: kain-splash

kain-splash: kain_splash.c
	$(CC) $(CFLAGS) -o $@ $< $(LDFLAGS)
	strip $@ || true

clean:
	rm -f kain-splash
