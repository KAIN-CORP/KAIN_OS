ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -O2 -Wall -Wextra -Werror
LDFLAGS ?= -static
LDLIBS ?= -lm

all: kain-splash

kain-splash: kain_splash.c kain_boot_fonts.h stb_truetype.h
	$(CC) $(CFLAGS) -o $@ $< $(LDFLAGS) $(LDLIBS)
	strip $@ || true

clean:
	rm -f kain-splash
