CARGO ?= $(HOME)/.cargo/bin/cargo
TARGET ?= x86_64-unknown-linux-musl
BIN := target/$(TARGET)/release/kain-update

.PHONY: all clean

all:
	$(CARGO) build --release --target $(TARGET)

clean:
	rm -rf target
