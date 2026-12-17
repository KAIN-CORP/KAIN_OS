ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?= -static
TARGET := kain-continuumd

.PHONY: all clean

all: $(TARGET)

$(TARGET): kain_continuumd.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
