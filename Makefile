# HypeDE — сборка и установка

PREFIX  ?= /usr
DESTDIR ?=
BUILD   ?= build

# Сколько файлов компилировать одновременно
JOBS ?= $(shell awk -v cpus="$$(nproc 2>/dev/null || echo 1)" \
	'/^MemAvailable:/ { j = int($$2 / 700000); if (j > cpus) j = cpus; if (j < 1) j = 1; print j }' \
	/proc/meminfo 2>/dev/null || echo 1)

# 0 — собирать «Настройки» самим, а не скачивать готовые
PREBUILT ?= 1

SYSCONFDIR ?= /etc
CC      ?= cc
CFLAGS  ?= -O2

DATADIR   := $(PREFIX)/share
BINDIR    := $(PREFIX)/bin
LIBDIR    := $(PREFIX)/lib
LIBEXECDIR := $(LIBDIR)/hypede
UUID      := hypede-shell@hypede.dev
LANGS     := ru uk de
# Оболочка HypeDE лежит в собственном каталоге данных
SHELLDATADIR := $(DATADIR)/hypede/shell
EXTDIR    := $(SHELLDATADIR)/gnome-shell/extensions/$(UUID)
MODESDIR  := $(SHELLDATADIR)/gnome-shell/modes
FILESDIR  := $(DATADIR)/hypede/files
ASSISTANTDIR := $(DATADIR)/hypede/assistant
PASSWORDSDIR := $(DATADIR)/hypede/passwords
WEATHERDIR := $(DATADIR)/hypede/weather
TASKSDIR := $(DATADIR)/hypede/tasks
TERMINALDIR := $(DATADIR)/hypede/terminal
WELCOMEDIR := $(DATADIR)/hypede/welcome
THEMEDIR  := $(DATADIR)/hypede/theme
DESKTOPDIR := $(DATADIR)/hypede/desktop
INSTALLERDIR := $(DATADIR)/hypede/installer
TYPOFIXDIR := $(DATADIR)/hypede/typofix
SCHOOLDIR := $(DATADIR)/hypede/school
STUDIODIR := $(DATADIR)/hypede/themestudio
ACCOUNTDIR := $(DATADIR)/hypede/account
CONNECTDIR := $(DATADIR)/hypede/connect
SYSTEMDUSERDIR := $(LIBDIR)/systemd/user

# Версия HypeDE — та же, что у «Настроек»
VERSION := $(shell grep -m1 -o 'HYPEDE_RELEASE.*"[^"]*"' apps/settings/src/main.rs | cut -d'"' -f2)
# Настройки чужих программ для сеанса HypeDE
XDGDIR := $(DATADIR)/hypede/xdg
# «Файлы»
FM1SERVICE := $(DATADIR)/hypede/dbus-1/services/org.freedesktop.FileManager1.service

# Подстановка путей в файлы сеанса
SUBST = sed -e 's|@LIBEXECDIR@|$(LIBEXECDIR)|g' -e 's|@SHELLDATADIR@|$(SHELLDATADIR)|g' \
	-e 's|@XDGDIR@|$(XDGDIR)|g' -e 's|@VERSION@|$(VERSION)|g' -e 's|@BINDIR@|$(BINDIR)|g' \
	-e 's|@FM1SERVICE@|$(FM1SERVICE)|g' -e 's|@DATADIR@|$(DATADIR)|g'

INSTALL      ?= install
INSTALL_DATA := $(INSTALL) -m644

EXT_FILES := $(wildcard shell/extension/$(UUID)/*.js) \
             $(wildcard shell/extension/$(UUID)/*.css) \
             shell/extension/$(UUID)/metadata.json
FILES_PY  := $(wildcard apps/files/hypede_files/*.py) apps/files/hypede_files/style.css
ASSISTANT_PY := $(wildcard apps/assistant/hypede_assistant/*.py)
PASSWORDS_PY := $(wildcard apps/passwords/hypede_passwords/*.py)
WEATHER_PY := $(wildcard apps/weather/hypede_weather/*.py)
TASKS_PY := $(wildcard apps/tasks/hypede_tasks/*.py)
TERMINAL_PY := $(wildcard apps/terminal/hypede_terminal/*.py)
WELCOME_PY := $(wildcard apps/welcome/hypede_welcome/*.py)
DESKTOP_PY := $(wildcard apps/desktop/hypede_desktop/*.py)
INSTALLER_PY := $(wildcard apps/installer/hypede_installer/*.py)
TYPOFIX_PY := $(wildcard apps/typofix/hypede_typofix/*.py)
SCHOOL_PY := $(wildcard apps/school/hypede_school/*.py)
STUDIO_PY := $(wildcard apps/themestudio/hypede_themestudio/*.py)
ACCOUNT_PY := $(wildcard apps/account/hypede_account/*.py)
WALLPAPERS := $(wildcard assets/wallpapers/*.svg) $(wildcard assets/wallpapers/*.png) $(wildcard assets/wallpapers/*.jpg)

.PHONY: all settings settings-build settings-ts auth mo css pot check install install-shell install-island install-session install-data install-connect \
        install-files install-assistant install-passwords install-weather install-tasks install-terminal install-welcome install-theme install-desktop install-installer install-typofix install-school install-studio install-account install-settings install-user uninstall-user clean

all: settings auth mo

# Сборка

# Скачать готовые, а если их нет — собрать
settings:
	@[ '$(PREBUILT) $(PREFIX)' = '1 /usr' ] && tools/settings-prebuilt.sh '$(BUILD)/settings/release/hypede-settings' || $(MAKE) settings-build

settings-build:
	@echo "Сборка «Настроек», одновременных заданий: $(JOBS)"
	cd apps/settings && PREFIX='$(PREFIX)' CARGO_TARGET_DIR='$(abspath $(BUILD))/settings' cargo build --release --locked --jobs $(JOBS)

# Обновить .ts по исходникам; строки из Rust — в src/messages.h
settings-ts:
	/usr/lib/qt6/bin/lupdate -no-obsolete -silent apps/settings/src apps/settings/qml -ts apps/settings/translations/*.ts

# Проверка пароля для экрана блокировки без GDM
auth: $(BUILD)/hypede-auth

$(BUILD)/hypede-auth: session/hypede-auth.c
	mkdir -p '$(BUILD)'
	$(CC) $(CFLAGS) $(CPPFLAGS) $(LDFLAGS) -Wall -o '$@' session/hypede-auth.c -lpam

mo:
	for l in $(LANGS); do mkdir -p '$(BUILD)'/locale/$$l/LC_MESSAGES && \
		msgfmt --check -o '$(BUILD)'/locale/$$l/LC_MESSAGES/hypede.mo po/$$l.po || exit 1; done

# Стили оболочки генерируются из шаблона
css:
	python3 tools/gen-shell-css.py

pot:
	xgettext --from-code=UTF-8 -L Python -k_ -kN_ -kngettext:1,2 -o '$(BUILD)/files.pot' apps/connect/connect.py apps/files/hypede_files/*.py apps/assistant/hypede_assistant/*.py apps/desktop/hypede_desktop/*.py apps/passwords/hypede_passwords/*.py apps/weather/hypede_weather/*.py apps/tasks/hypede_tasks/*.py apps/terminal/hypede_terminal/*.py apps/welcome/hypede_welcome/*.py apps/installer/hypede_installer/*.py apps/typofix/hypede_typofix/*.py apps/school/hypede_school/*.py apps/themestudio/hypede_themestudio/*.py apps/account/hypede_account/*.py
	xgettext --from-code=UTF-8 -L JavaScript -k_ -kN_ -kngettext:1,2 -o '$(BUILD)/shell.pot' shell/extension/$(UUID)/*.js
	msgcat '$(BUILD)/files.pot' '$(BUILD)/shell.pot' -o po/hypede.pot
	python3 tools/i18n/make-po.py

check:
	for f in shell/extension/$(UUID)/*.js; do node --check --input-type=module < $$f || exit 1; done
	python3 -m py_compile apps/connect/connect.py apps/files/hypede_files/*.py apps/assistant/hypede_assistant/*.py apps/passwords/hypede_passwords/*.py apps/weather/hypede_weather/*.py apps/tasks/hypede_tasks/*.py apps/terminal/hypede_terminal/*.py apps/welcome/hypede_welcome/*.py apps/theme/hypede_theme.py apps/desktop/hypede_desktop/*.py apps/installer/hypede_installer/*.py apps/typofix/hypede_typofix/*.py apps/school/hypede_school/*.py apps/themestudio/hypede_themestudio/*.py apps/account/hypede_account/*.py
	python3 -m unittest discover -s apps/connect -p 'test_*.py'
	python3 -m unittest discover -s apps/theme/tests -t apps/theme
	python3 -m unittest discover -s apps/files/tests -t apps/files
	python3 -m unittest discover -s apps/assistant/tests -t apps/assistant
	python3 -m unittest discover -s apps/tasks/tests -t apps/tasks
	python3 -m unittest discover -s apps/installer/tests -t apps/installer
	python3 -m unittest discover -s apps/typofix/tests -t apps/typofix
	python3 -m unittest discover -s apps/school/tests -t apps/school
	python3 -m unittest discover -s apps/themestudio/tests -t apps/themestudio
	python3 -m unittest discover -s apps/account/tests -t apps/account
	python3 -m unittest discover -s tools/tests
	node shell/tests/calculator.test.mjs
	node shell/tests/shake.test.mjs
	node apps/settings/tests/search.test.mjs
	d=$$(mktemp -d) && cp data/schemas/* shell/island/$(ISLAND)/schemas/*.xml $$d/ && \
		glib-compile-schemas --strict --dry-run $$d; r=$$?; rm -rf $$d; exit $$r
	sh -n session/hypede-session.in && sh -n session/hypede-session-cleanup.in && sh -n session/hypede-autostart-filter && sh -n session/hypede-admin && sh -n session/hypede-android && bash -n install.sh && bash -n update.sh
	for l in $(LANGS); do msgfmt --check -o /dev/null po/$$l.po || exit 1; done

# Установка

install: install-shell install-island install-session install-data install-files install-assistant install-passwords install-weather install-tasks install-terminal install-welcome install-theme install-desktop install-installer install-typofix install-school install-studio install-account install-settings

# Динамический остров
ISLAND    := dynamic-island@dynamiclinux
ISLANDDIR := $(SHELLDATADIR)/gnome-shell/extensions/$(ISLAND)
install-island:
	$(INSTALL) -d '$(DESTDIR)$(ISLANDDIR)'
	cd shell/island/$(ISLAND) && find . -type f ! -path './schemas/*' -exec \
		$(INSTALL) -Dm644 {} '$(DESTDIR)$(ISLANDDIR)'/{} \;
	$(INSTALL) -Dm644 shell/island/$(ISLAND)/schemas/org.gnome.shell.extensions.dynamic-island.gschema.xml \
		'$(DESTDIR)$(DATADIR)'/glib-2.0/schemas/org.gnome.shell.extensions.dynamic-island.gschema.xml

install-shell:
	$(INSTALL) -d '$(DESTDIR)$(EXTDIR)'
	$(INSTALL_DATA) $(EXT_FILES) '$(DESTDIR)$(EXTDIR)'/
	$(INSTALL) -Dm644 shell/modes/hypede.json '$(DESTDIR)$(MODESDIR)'/hypede.json

install-session: auth
	mkdir -p '$(BUILD)/session'
	$(SUBST) session/hypede.desktop > '$(BUILD)/session/hypede.desktop'
	$(SUBST) session/hypede-session.in > '$(BUILD)/session/hypede-session'
	$(SUBST) session/hypede-session-cleanup.in > '$(BUILD)/session/hypede-session-cleanup'
	$(SUBST) session/systemd/hypede-session.service > '$(BUILD)/session/hypede-session.service'
	$(SUBST) session/systemd/autostart-filter.conf > '$(BUILD)/session/autostart-filter.conf'
	$(INSTALL) -Dm644 '$(BUILD)/session/hypede.desktop' '$(DESTDIR)$(DATADIR)'/wayland-sessions/hypede.desktop
	$(INSTALL) -Dm644 session/hypede.session '$(DESTDIR)$(DATADIR)'/gnome-session/sessions/hypede.session
	$(INSTALL) -Dm755 '$(BUILD)/session/hypede-session' '$(DESTDIR)$(LIBEXECDIR)'/hypede-session
	$(INSTALL) -Dm755 '$(BUILD)/session/hypede-session-cleanup' '$(DESTDIR)$(LIBEXECDIR)'/hypede-session-cleanup
	$(INSTALL) -Dm755 session/hypede-autostart-filter '$(DESTDIR)$(LIBEXECDIR)'/hypede-autostart-filter
	$(INSTALL) -Dm755 session/hypede-android '$(DESTDIR)$(BINDIR)'/hypede-android
	$(INSTALL) -Dm755 install.sh '$(DESTDIR)$(BINDIR)'/hypede-update
	$(INSTALL) -Dm755 '$(BUILD)/hypede-auth' '$(DESTDIR)$(LIBEXECDIR)'/hypede-auth
	$(INSTALL) -Dm755 session/hypede-admin '$(DESTDIR)$(LIBEXECDIR)'/hypede-admin
	$(INSTALL) -Dm644 session/dev.hypede.admin.policy '$(DESTDIR)$(DATADIR)'/polkit-1/actions/dev.hypede.admin.policy
	$(INSTALL) -Dm644 session/pam-hypede '$(DESTDIR)$(SYSCONFDIR)'/pam.d/hypede
	$(INSTALL) -Dm644 session/dconf-profile '$(DESTDIR)$(DATADIR)'/dconf/profile/hypede
	$(INSTALL) -Dm644 session/systemd/hypede.session.conf \
		'$(DESTDIR)$(SYSTEMDUSERDIR)'/gnome-session@hypede.target.d/hypede.session.conf
	$(INSTALL) -Dm644 '$(BUILD)/session/hypede-session.service' '$(DESTDIR)$(SYSTEMDUSERDIR)'/hypede-session.service
	$(INSTALL) -Dm644 '$(BUILD)/session/autostart-filter.conf' \
		'$(DESTDIR)$(SYSTEMDUSERDIR)'/app-.service.d/hypede-autostart-filter.conf

install-connect:
	$(INSTALL) -d '$(DESTDIR)$(CONNECTDIR)'
	$(INSTALL_DATA) apps/connect/connect.py apps/connect/look.py '$(DESTDIR)$(CONNECTDIR)'/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# Hype Connect' 'import sys' \
		'sys.path.insert(0, "$(CONNECTDIR)")' 'from connect import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-connect'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-connect' '$(DESTDIR)$(BINDIR)'/hypede-connect
	$(INSTALL) -Dm644 data/applications/dev.hypede.Connect.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Connect.desktop

install-data: mo install-connect
	$(INSTALL) -Dm644 data/schemas/dev.hypede.shell.gschema.xml \
		'$(DESTDIR)$(DATADIR)'/glib-2.0/schemas/dev.hypede.shell.gschema.xml
	$(INSTALL) -Dm644 data/schemas/90_hypede.gschema.override \
		'$(DESTDIR)$(DATADIR)'/glib-2.0/schemas/90_hypede.gschema.override
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/hypede/wallpapers
	$(INSTALL_DATA) $(WALLPAPERS) '$(DESTDIR)$(DATADIR)'/hypede/wallpapers/
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/hypede/avatars
	$(INSTALL_DATA) data/avatars/*.svg data/avatars/LICENSE '$(DESTDIR)$(DATADIR)'/hypede/avatars/
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/hypede/live
	$(INSTALL_DATA) data/live/*.jpg '$(DESTDIR)$(DATADIR)'/hypede/live/
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/plymouth/themes/hypede
	$(INSTALL_DATA) data/plymouth/hypede/* '$(DESTDIR)$(DATADIR)'/plymouth/themes/hypede/
	$(INSTALL) -Dm644 data/backgrounds/hypede.xml '$(DESTDIR)$(DATADIR)'/gnome-background-properties/hypede.xml
	mkdir -p '$(BUILD)/fastfetch'
	$(SUBST) data/fastfetch/config.jsonc.in > '$(BUILD)/fastfetch/config.jsonc'
	$(INSTALL) -Dm644 '$(BUILD)/fastfetch/config.jsonc' '$(DESTDIR)$(XDGDIR)'/fastfetch/config.jsonc
	$(INSTALL) -Dm644 data/applications/dev.hypede.Files.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Files.desktop
	$(INSTALL) -Dm644 data/applications/dev.hypede.Settings.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Settings.desktop
	$(INSTALL) -Dm644 data/applications/dev.hypede.Tweaks.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Tweaks.desktop
	cd assets/icons && find hicolor -type f \( -name '*.svg' -o -name '*.png' \) ! -name 'dev.hypede.Launcher*' -exec \
		$(INSTALL) -Dm644 '{}' '$(DESTDIR)$(DATADIR)/icons/{}' ';'
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/icons/HypeDE/symbolic
	$(INSTALL_DATA) data/icons/HypeDE/index.theme data/icons/HypeDE/LICENSE '$(DESTDIR)$(DATADIR)'/icons/HypeDE/
	$(INSTALL_DATA) data/icons/HypeDE/symbolic/*.svg '$(DESTDIR)$(DATADIR)'/icons/HypeDE/symbolic/
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/icons/HypeDE/apps
	$(INSTALL_DATA) data/icons/HypeDE/apps/*.svg '$(DESTDIR)$(DATADIR)'/icons/HypeDE/apps/
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/sounds/hypede/stereo
	$(INSTALL_DATA) data/sounds/hypede/index.theme '$(DESTDIR)$(DATADIR)'/sounds/hypede/
	$(INSTALL_DATA) data/sounds/hypede/stereo/*.oga '$(DESTDIR)$(DATADIR)'/sounds/hypede/stereo/
	$(INSTALL) -Dm644 branding/hypede-symbolic.svg '$(DESTDIR)$(DATADIR)'/icons/hicolor/symbolic/apps/hypede-symbolic.svg
	cd data/seasonal && find . -type f -exec $(INSTALL) -Dm644 '{}' '$(DESTDIR)$(DATADIR)/hypede/seasonal/{}' ';'
	for l in $(LANGS); do $(INSTALL) -Dm644 '$(BUILD)'/locale/$$l/LC_MESSAGES/hypede.mo '$(DESTDIR)$(DATADIR)'/locale/$$l/LC_MESSAGES/hypede.mo; done

install-files:
	$(INSTALL) -d '$(DESTDIR)$(FILESDIR)'/hypede_files
	$(INSTALL_DATA) $(FILES_PY) '$(DESTDIR)$(FILESDIR)'/hypede_files/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' \
		'# «Файлы» HypeDE' \
		'import sys' \
		'sys.path.insert(0, "$(FILESDIR)")' \
		'from hypede_files.application import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-files'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-files' '$(DESTDIR)$(BINDIR)'/hypede-files
	$(SUBST) data/dbus/org.freedesktop.FileManager1.service.in > '$(BUILD)/org.freedesktop.FileManager1.service'
	$(INSTALL) -Dm644 '$(BUILD)/org.freedesktop.FileManager1.service' '$(DESTDIR)$(FM1SERVICE)'

# ИИ-помощник
install-assistant:
	$(INSTALL) -d '$(DESTDIR)$(ASSISTANTDIR)'/hypede_assistant
	$(INSTALL_DATA) $(ASSISTANT_PY) '$(DESTDIR)$(ASSISTANTDIR)'/hypede_assistant/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' \
		'# ИИ-помощник HypeDE' \
		'import sys' \
		'sys.path.insert(0, "$(ASSISTANTDIR)")' \
		'from hypede_assistant.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-assistant'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-assistant' '$(DESTDIR)$(BINDIR)'/hypede-assistant
	$(INSTALL) -Dm644 data/applications/dev.hypede.Assistant.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Assistant.desktop
	$(INSTALL) -d '$(DESTDIR)$(ASSISTANTDIR)'/local
	$(INSTALL_DATA) apps/assistant/local/chat.html apps/assistant/local/knowledge.*.md '$(DESTDIR)$(ASSISTANTDIR)'/local/
	printf '%s\n' '#!/usr/bin/env python3' '# Локальный ИИ HypeDE: llama.cpp и Gemma' 'import sys' \
		'sys.path.insert(0, "$(ASSISTANTDIR)")' 'from hypede_assistant.localai import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-ai'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-ai' '$(DESTDIR)$(BINDIR)'/hypede-ai

# «Пароли» и «Погода»
install-passwords:
	$(INSTALL) -d '$(DESTDIR)$(PASSWORDSDIR)'/hypede_passwords
	$(INSTALL_DATA) $(PASSWORDS_PY) '$(DESTDIR)$(PASSWORDSDIR)'/hypede_passwords/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# «Пароли» HypeDE' 'import sys' \
		'sys.path.insert(0, "$(PASSWORDSDIR)")' 'from hypede_passwords.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-passwords'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-passwords' '$(DESTDIR)$(BINDIR)'/hypede-passwords
	$(INSTALL) -Dm644 data/applications/dev.hypede.Passwords.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Passwords.desktop

# «Диспетчер задач»
install-school:
	$(INSTALL) -d '$(DESTDIR)$(SCHOOLDIR)'/hypede_school/lessons
	$(INSTALL_DATA) $(SCHOOL_PY) '$(DESTDIR)$(SCHOOLDIR)'/hypede_school/
	$(INSTALL_DATA) apps/school/hypede_school/lessons/*.json '$(DESTDIR)$(SCHOOLDIR)'/hypede_school/lessons/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# Школа Linux HypeOS' 'import sys' \
		'sys.path.insert(0, "$(SCHOOLDIR)")' 'from hypede_school.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-school'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-school' '$(DESTDIR)$(BINDIR)'/hypede-school
	$(INSTALL) -Dm644 data/applications/dev.hypede.School.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.School.desktop

install-typofix:
	$(INSTALL) -d '$(DESTDIR)$(TYPOFIXDIR)'/hypede_typofix
	$(INSTALL_DATA) $(TYPOFIX_PY) '$(DESTDIR)$(TYPOFIXDIR)'/hypede_typofix/
	mkdir -p '$(BUILD)/typofix'
	printf '%s\n' '#!/usr/bin/env python3' '# Исправление опечаток в командах терминала' 'import sys' \
		'sys.path.insert(0, "$(TYPOFIXDIR)")' 'from hypede_typofix.fix import main' \
		'sys.exit(main())' > '$(BUILD)/typofix/hypede-did-you-mean'
	$(INSTALL) -Dm755 '$(BUILD)/typofix/hypede-did-you-mean' '$(DESTDIR)$(LIBEXECDIR)'/hypede-did-you-mean
	$(SUBST) data/shell/hypede-did-you-mean.fish > '$(BUILD)/typofix/hypede-did-you-mean.fish'
	$(SUBST) data/shell/hypede-did-you-mean.bash > '$(BUILD)/typofix/hypede-did-you-mean.bash'
	$(SUBST) data/shell/bashrc > '$(BUILD)/typofix/bashrc'
	$(INSTALL) -Dm644 '$(BUILD)/typofix/hypede-did-you-mean.fish' '$(DESTDIR)$(DATADIR)'/fish/vendor_conf.d/hypede-did-you-mean.fish
	$(INSTALL) -Dm644 '$(BUILD)/typofix/hypede-did-you-mean.bash' '$(DESTDIR)$(TYPOFIXDIR)'/hypede-did-you-mean.bash
	$(INSTALL) -Dm644 '$(BUILD)/typofix/bashrc' '$(DESTDIR)$(TYPOFIXDIR)'/bashrc
	$(INSTALL) -Dm644 '$(BUILD)/typofix/hypede-did-you-mean.bash' '$(DESTDIR)$(SYSCONFDIR)'/profile.d/hypede-did-you-mean.sh

install-installer:
	$(INSTALL) -d '$(DESTDIR)$(INSTALLERDIR)'/hypede_installer
	$(INSTALL_DATA) $(INSTALLER_PY) '$(DESTDIR)$(INSTALLERDIR)'/hypede_installer/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# Установщик HypeDE с живого ISO' 'import sys' \
		'sys.path.insert(0, "$(INSTALLERDIR)")' 'from hypede_installer.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-installer'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-installer' '$(DESTDIR)$(BINDIR)'/hypede-installer

install-tasks:
	$(INSTALL) -d '$(DESTDIR)$(TASKSDIR)'/hypede_tasks
	$(INSTALL_DATA) $(TASKS_PY) '$(DESTDIR)$(TASKSDIR)'/hypede_tasks/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# «Диспетчер задач» HypeDE' 'import sys' \
		'sys.path.insert(0, "$(TASKSDIR)")' 'from hypede_tasks.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-tasks'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-tasks' '$(DESTDIR)$(BINDIR)'/hypede-tasks
	$(INSTALL) -Dm644 data/applications/dev.hypede.TaskManager.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.TaskManager.desktop

install-weather:
	$(INSTALL) -d '$(DESTDIR)$(WEATHERDIR)'/hypede_weather
	$(INSTALL_DATA) $(WEATHER_PY) '$(DESTDIR)$(WEATHERDIR)'/hypede_weather/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# «Погода» HypeDE' 'import sys' \
		'sys.path.insert(0, "$(WEATHERDIR)")' 'from hypede_weather.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-weather'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-weather' '$(DESTDIR)$(BINDIR)'/hypede-weather
	$(INSTALL) -Dm644 data/applications/dev.hypede.Weather.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Weather.desktop

install-terminal:
	$(INSTALL) -d '$(DESTDIR)$(TERMINALDIR)'/hypede_terminal
	$(INSTALL_DATA) $(TERMINAL_PY) '$(DESTDIR)$(TERMINALDIR)'/hypede_terminal/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# «Терминал» HypeDE' 'import sys' \
		'sys.path.insert(0, "$(TERMINALDIR)")' 'from hypede_terminal.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-terminal'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-terminal' '$(DESTDIR)$(BINDIR)'/hypede-terminal
	$(INSTALL) -Dm644 data/applications/dev.hypede.Terminal.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Terminal.desktop

# Тур при первом входе
install-welcome:
	$(INSTALL) -d '$(DESTDIR)$(WELCOMEDIR)'/hypede_welcome
	$(INSTALL_DATA) $(WELCOME_PY) '$(DESTDIR)$(WELCOMEDIR)'/hypede_welcome/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# Тур по HypeDE' 'import sys' \
		'sys.path.insert(0, "$(WELCOMEDIR)")' 'from hypede_welcome.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-welcome'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-welcome' '$(DESTDIR)$(BINDIR)'/hypede-welcome
	$(INSTALL) -Dm644 data/applications/dev.hypede.Welcome.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Welcome.desktop
	$(INSTALL) -Dm644 data/autostart/dev.hypede.Welcome.desktop '$(DESTDIR)$(SYSCONFDIR)'/xdg/autostart/dev.hypede.Welcome.desktop

# Темы
install-studio:
	$(INSTALL) -d '$(DESTDIR)$(STUDIODIR)'/hypede_themestudio
	$(INSTALL_DATA) $(STUDIO_PY) '$(DESTDIR)$(STUDIODIR)'/hypede_themestudio/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# Студия тем HypeDE' 'import sys' \
		'sys.path.insert(0, "$(STUDIODIR)")' 'from hypede_themestudio.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-theme-studio'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-theme-studio' '$(DESTDIR)$(BINDIR)'/hypede-theme-studio
	$(INSTALL) -Dm644 data/applications/dev.hypede.ThemeStudio.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.ThemeStudio.desktop

# Аккаунт HypeDE
install-account:
	$(INSTALL) -d '$(DESTDIR)$(ACCOUNTDIR)'/hypede_account
	$(INSTALL_DATA) $(ACCOUNT_PY) '$(DESTDIR)$(ACCOUNTDIR)'/hypede_account/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' '# Аккаунт HypeDE' 'import sys' \
		'sys.path.insert(0, "$(ACCOUNTDIR)")' 'from hypede_account.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-account'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-account' '$(DESTDIR)$(BINDIR)'/hypede-account
	$(INSTALL) -Dm644 data/applications/dev.hypede.Account.desktop '$(DESTDIR)$(DATADIR)'/applications/dev.hypede.Account.desktop

install-theme:
	$(INSTALL) -Dm644 apps/theme/hypede_theme.py '$(DESTDIR)$(THEMEDIR)'/hypede_theme.py
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/hypede/themes
	$(INSTALL_DATA) data/themes/*.json '$(DESTDIR)$(DATADIR)'/hypede/themes/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' \
		'# Темы HypeDE' \
		'import sys' \
		'sys.path.insert(0, "$(THEMEDIR)")' \
		'from hypede_theme import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-theme'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-theme' '$(DESTDIR)$(BINDIR)'/hypede-theme

# Рабочий стол
install-desktop:
	$(INSTALL) -d '$(DESTDIR)$(DESKTOPDIR)'/hypede_desktop
	$(INSTALL_DATA) $(DESKTOP_PY) '$(DESTDIR)$(DESKTOPDIR)'/hypede_desktop/
	mkdir -p '$(BUILD)'
	printf '%s\n' '#!/usr/bin/env python3' \
		'# Рабочий стол HypeDE' \
		'import sys' \
		'sys.path[:0] = ["$(DESKTOPDIR)", "$(FILESDIR)"]' \
		'from hypede_desktop.app import main' \
		'sys.exit(main())' > '$(BUILD)/hypede-desktop'
	$(INSTALL) -Dm755 '$(BUILD)/hypede-desktop' '$(DESTDIR)$(BINDIR)'/hypede-desktop

install-settings:
	$(INSTALL) -Dm755 '$(BUILD)/settings/release/hypede-settings' '$(DESTDIR)$(BINDIR)'/hypede-settings
	$(INSTALL) -d '$(DESTDIR)$(DATADIR)'/color-schemes
	$(INSTALL_DATA) apps/settings/colors/*.colors '$(DESTDIR)$(DATADIR)'/color-schemes/

# Только оболочка — в домашний каталог
install-user:
	$(INSTALL) -d '$(HOME)/.local/share/gnome-shell/extensions/$(UUID)'/schemas
	$(INSTALL_DATA) $(EXT_FILES) '$(HOME)/.local/share/gnome-shell/extensions/$(UUID)'/
	$(INSTALL_DATA) data/schemas/dev.hypede.shell.gschema.xml '$(HOME)/.local/share/gnome-shell/extensions/$(UUID)'/schemas/
	glib-compile-schemas '$(HOME)/.local/share/gnome-shell/extensions/$(UUID)'/schemas/
	@echo "Готово. Перезайдите в сеанс и выполните: gnome-extensions enable $(UUID)"

uninstall-user:
	rm -rf '$(HOME)/.local/share/gnome-shell/extensions/$(UUID)'

clean:
	rm -rf '$(BUILD)'
