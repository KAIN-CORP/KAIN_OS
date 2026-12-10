ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?= -static
TARGET := kain-power

.PHONY: all clean

all: $(TARGET)

$(TARGET): power_daemon.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
