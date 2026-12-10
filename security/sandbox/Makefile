CC ?= gcc
CFLAGS ?= -Wall -Wextra -O2
LDFLAGS ?= -lseccomp
TARGET := kain-sandbox

.PHONY: all clean

all: $(TARGET)

$(TARGET): kain-sandbox.c
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -f $(TARGET)
