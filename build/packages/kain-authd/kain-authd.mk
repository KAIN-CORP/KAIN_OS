################################################################################
# kain-authd
#
# STATUS: integration skeleton (not yet built into an image in this session).
# The Rust port is the shipping target (docs/ARCHITECTURE_DECISIONS.md). This
# package expects a prebuilt static binary at $(BINARIES_DIR)/kain-authd (or
# the path in KAIN_AUTHD_BINARY) produced from the Rust port, so it works for
# both x86_64 and aarch64 without Buildroot-native Rust cross-compilation.
################################################################################

KAIN_AUTHD_VERSION = 0.2.0
KAIN_AUTHD_SITE = $(TOPDIR)/../build/packages/kain-authd
KAIN_AUTHD_SITE_METHOD = local
KAIN_AUTHD_LICENSE = Apache-2.0
KAIN_AUTHD_LICENSE_FILES = $(TOPDIR)/../LICENSE
KAIN_AUTHD_BINARY ?= $(BINARIES_DIR)/kain-authd

define KAIN_AUTHD_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(KAIN_AUTHD_BINARY) $(TARGET_DIR)/usr/bin/kain-authd
	$(INSTALL) -D -m 0644 $(KAIN_AUTHD_PKGDIR)/kain-authd.service.toml \
		$(TARGET_DIR)/usr/lib/kain/init/units/kain-authd.toml
	$(INSTALL) -D -m 0644 $(KAIN_AUTHD_PKGDIR)/org.kainos.Auth1.conf \
		$(TARGET_DIR)/usr/share/dbus-1/system.d/org.kainos.Auth1.conf
	$(INSTALL) -D -m 0644 $(KAIN_AUTHD_PKGDIR)/org.kainos.Auth1.xml \
		$(TARGET_DIR)/usr/share/dbus-1/interfaces/org.kainos.Auth1.xml
	$(INSTALL) -D -m 0755 $(KAIN_AUTHD_PKGDIR)/kain-pam-bridge \
		$(TARGET_DIR)/usr/libexec/kain-pam-bridge
	$(INSTALL) -D -m 0644 $(KAIN_AUTHD_PKGDIR)/pam.d-kain-auth \
		$(TARGET_DIR)/etc/pam.d/kain-auth
endef

$(eval $(generic-package))
