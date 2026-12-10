ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -O2 -Wall -Wextra -Werror -static

all: init

init: live_init.c
	$(CC) $(CFLAGS) -o $@ $<
	strip $@ || true

clean:
	rm -f init
