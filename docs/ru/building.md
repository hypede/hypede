# Сборка и запуск

## Готовым пакетом (Arch, Arch Linux ARM, CachyOS)

Каждый коммит в `main` собирается на GitHub для x86_64 и aarch64 и
попадает в pacman-репозиторий `hypede` — собирать ничего не нужно, что
особенно важно на ARM (например, в виртуальной машине UTM на Mac с M1+).
Добавьте в конец `/etc/pacman.conf`, чтобы этот репозиторий не мог
подменить системные пакеты:

```ini
[hypede]
SigLevel = Optional TrustAll
Server = https://github.com/hypede/hypede/releases/download/repo-$arch
```

и поставьте пакет:

```bash
sudo pacman -Sy hypede-git
```

Дальше HypeDE обновляется вместе с системой (`pacman -Syu`). Сборку
делает `.github/workflows/repo.yml` через `tools/repo/build.sh`; если в
секрете `REPO_GPG_KEY` лежит закрытый ключ, пакеты и база подписываются
им — тогда `SigLevel` можно оставить по умолчанию, импортировав ключ
(`pacman-key --recv-keys` и `--lsign-key`).

## Пакетом (CachyOS, Arch)

```bash
cd packaging
makepkg -si
```

Затем выйти из системы и выбрать сеанс **HypeDE**.

## Готовые «Настройки»

`make` и `makepkg` не собирают «Настройки», а скачивают готовую программу
(9 МБ вместо Rust и нескольких минут сборки). Её делает CI после каждого
изменения `apps/settings` в `main` и кладёт в релиз `settings`. Имя файла —
хеш исходников, а контрольные суммы лежат в git, в `packaging/settings.sha256`.
Поэтому скачивается только программа из ровно таких же исходников, и подмена
файла на GitHub не пройдёт.

Если исходники изменены, файла нет, сумма не совпала или программа не
запускается со здешней Qt, `make` собирает её сам. Всегда собирать самим —
`make PREBUILT=0` (или `PREBUILT=0 makepkg -si`), скачивать с другого адреса —
переменная `PREBUILT_URL`.

## Вручную

Для сборки «Настроек» (если нет готовых): `rust` 1.92 или новее, `qt6-base`, `qt6-declarative`,
`qt6-tools`, `kcmutils`, `kcolorscheme`, `kconfig`,
`kcoreaddons`, `gettext`. Для работы: `gnome-shell` 48–51, `gnome-session`,
`python-gobject`, `gtk4`, `libadwaita` ≥ 1.7, `gvfs`, `kirigami`,
`qqc2-desktop-style`, `ttf-roboto`.

```bash
make                     # «Настройки» (скачать или собрать) и переводы
sudo make install        # всё в /usr
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
```

## Из исходников, без установки

```bash
./apps/files/hypede-files                       # «Файлы»
make settings && ./build/settings/release/hypede-settings --page personalization
make install-user                               # только полка — в обычный GNOME
```

«Настройки» понимают `--page network|bluetooth|devices|personalization|
privacy|apps|accessibility|system|about` и `--kcm <модуль>`. Повторный
запуск не открывает второе окно, а переключает первое (D-Bus
`dev.hypede.Settings`).

## Проверки

```bash
make check      # синтаксис JS, тесты «Файлов» и калькулятора, схема, перевод
```

## Отладка без экрана

`tools/dev/shell-headless.sh` запускает GNOME Shell с виртуальным монитором
(удобно в контейнере или по SSH), `tools/dev/screenshots.sh` снимает все
скриншоты документации в светлой и тёмной теме:

```bash
tools/dev/shell-headless.sh start 1600x900
tools/dev/shell-headless.sh eval 'Main.panel.toggleQuickSettings()'
tools/dev/shell-headless.sh shot /tmp/shot.png
tools/dev/screenshots.sh docs/images
```

Для этого нужен режим `hypede-dev` (`tools/dev/hypede-dev.json`) и
расширение `tools/dev/hypede-devkit@hypede.dev` — они включают небезопасный
режим оболочки и в пакет не входят.

## Перевод

HypeDE переведён на русский, украинский и немецкий (`ru`, `uk`, `de`).

```bash
make pot                                 # шаблон «Файлов» и оболочки + po/ru.po, uk.po, de.po
for l in ru uk de; do python3 tools/i18n/fill-ts.py apps/settings/translations/hypede-settings_$l.ts; done
```

Строки переводятся в `tools/i18n/po_<язык>.py` и `tools/i18n/settings_<язык>.py`,
уроки Школы Linux — в `apps/school/hypede_school/lessons/<язык>.json`, названия
программ — строками `Name[<язык>]` в `.desktop`-файлах. Новый язык: словари,
строка в `LANGUAGES` (`tools/i18n/make-po.py`), `LANGS` в `Makefile`,
список языков в `apps/settings/build.rs` и локаль в
`tools/iso/airootfs/usr/local/bin/hypede-live-setup`.
