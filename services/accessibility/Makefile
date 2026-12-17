ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?= -static
TARGET := kain-access

.PHONY: all clean

all: $(TARGET)

$(TARGET): kain_accessd.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
