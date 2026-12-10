CC ?= gcc
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?=
TARGET := kain-firewall

.PHONY: all clean

all: $(TARGET)

$(TARGET): kain_firewall.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
