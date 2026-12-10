CC ?= gcc
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?=
TARGET := kain-bootcheck

.PHONY: all clean

all: $(TARGET)

$(TARGET): kain-bootcheck.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
