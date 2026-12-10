ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?= -static
TARGET := kain-network

.PHONY: all clean

all: $(TARGET)

$(TARGET): network_daemon.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
