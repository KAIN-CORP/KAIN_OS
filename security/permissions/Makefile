ifeq ($(origin CC),default)
CC := musl-gcc
endif
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?= -static
TARGET := kain-portal

.PHONY: all clean

all: $(TARGET)

$(TARGET): kain_portal.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
