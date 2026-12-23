################################################################################
#
# hunspell
#
################################################################################

HUNSPELL_VERSION = 1.7.2
HUNSPELL_SITE = https://github.com/hunspell/hunspell/releases/download/v$(HUNSPELL_VERSION)
HUNSPELL_LICENSE = GPL-2.0+ or LGPL-2.1+ or MPL-1.1
HUNSPELL_LICENSE_FILES = COPYING COPYING.LESSER COPYING.MPL
HUNSPELL_INSTALL_STAGING = YES
HUNSPELL_CONF_OPTS = --disable-static

$(eval $(autotools-package))
