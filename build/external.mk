include $(sort $(wildcard $(BR2_EXTERNAL_KAIN_PATH)/packages/*/*.mk))

ifeq ($(BR2_PACKAGE_ENCHANT)$(BR2_PACKAGE_HUNSPELL),yy)
ENCHANT_DEPENDENCIES += hunspell
ENCHANT_CONF_OPTS += --with-hunspell
endif
