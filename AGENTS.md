# HypeDE: заметки для ИИ-агентов

Этот файл читают агенты (Claude Code, Mistral Vibe, Codex и другие), которые
продолжают работу над HypeDE. Подробности — в `docs/ru/`. Здесь только то,
что нужно знать с первой минуты.

**С пользователем говорите по-русски**, даже если он пишет по-английски.
Комментарии в коде и документация в `docs/ru/` тоже на русском, сообщения
коммитов — на английском.

## Что это

HypeDE — рабочий стол в стиле Chrome OS поверх GNOME Shell 48–51 для Arch
Linux, CachyOS и Arch Linux ARM. Это отдельный сеанс рядом с обычным GNOME
со своим режимом оболочки, расширением и программами. Пакеты GNOME и KDE не
трогаются. Устройство описано в `docs/ru/architecture.md`.

## Репозитории

| Репозиторий | Что в нём |
|---|---|
| `RBXLU/devHypeDE` (закрытый) | Разработка. Всё новое делается здесь и сливается в `main` через PR. |
| `hypede/hypede` (открытый) | Публичная версия. Изменения из dev туда пока не перенесены (см. «Открытые задачи»). |
| `hypede/hypede.github.io` | Сайт hypede.xyz, вики `wiki/` и демо в браузере `try/`. |
| `hypede/wiki` | wiki.hypede.xyz. |
| `hypede/extensions` | extensions.hypede.xyz: каталог расширений и тем. API в `server/` (Vercel, `api.extensions.hypede.xyz`). |

Параллельно может работать другой агент (например, Mistral) в своей ветке.
Новые функции кладите в новые файлы, а общие (`Makefile`, README, `po/`,
`extension.js`, схема) меняйте точечно: так меньше конфликтов.

## Где что лежит

- **`shell/extension/hypede-shell@hypede.dev/`** — расширение оболочки, GJS,
  по модулю на функцию. Модули подключаются в `extension.js`: в `enable()`
  создаются, в `disable()` уничтожаются в обратном порядке, список там
  же. Стили собираются из шаблона: `make css` (`tools/gen-shell-css.py`).
- **`shell/island/`** — Dynamic Island, отдельное расширение.
- **`apps/`** — программы на Python, GTK4 и libadwaita: `files`, `terminal`,
  `assistant`, `tasks`, `welcome`, `weather`, `passwords`, `desktop`, `theme`,
  `installer` (установщик с ISO), `school` (Школа Linux), `typofix`
  (исправление опечаток в командах терминала), `themestudio` («Студия тем»,
  `hypede-theme-studio`).
- **`apps/settings/`** — «Настройки» на C++, Qt6 и QML с модулями KDE.
  Страницы и поиск по ним — в `qml/Catalog.qml`.
- **`data/schemas/dev.hypede.shell.gschema.xml`** — все ключи GSettings
  (`dev.hypede.shell`, `.session`, `.assistant`…). Новый ключ: схема, затем
  строка в `Catalog.qml`, если его нужно показать в «Настройках».
- **`session/`** — запуск сеанса (`hypede-session`, юниты, dconf-профиль).
- **`packaging/PKGBUILD`** — пакет `hypede-git`.
- **`tools/`** — генераторы (значки, обои, звуки), `i18n/`, `dev/`
  (проверка без экрана), `repo/`, `iso/` и `touch/` (сборка в CI).

## Правила

- **Видимые строки — только через перевод.** В Python и JS это `_()`, в QML
  `qsTr()`. Языки — русский, украинский и немецкий: перевод добавляйте в
  `tools/i18n/po_{ru,uk,de}.py` (оболочка и программы на Python) или в
  `tools/i18n/settings_{ru,uk,de}.py` («Настройки»), затем обновите каталоги:
  `make pot` и `python3 tools/i18n/fill-ts.py
  apps/settings/translations/hypede-settings_<язык>.ts` для каждого языка.
  Непереведённых строк в `po/*.po` быть не должно (см. `docs/ru/building.md`).
- **Версия GNOME.** Код должен работать на GNOME Shell 48–51. Для частей
  оболочки, которых может не быть, проверяйте наличие, а не номер версии.
- **В фоне — без опроса.** Нужны события, а не таймеры раз в секунду. Лёгкий
  режим и режим батареи (`battery.js`) отключают тяжёлые эффекты, и новые
  эффекты должны их учитывать.
- **Внешние команды** запускайте с аргументами списком, без подстановки
  строк в shell (см. `appstore.js`).
- **Сообщение коммита** — на английском: заголовок и абзац «что и почему».
  PR — только если пользователь просит. В `main` сливайте после зелёного CI.

## Сборка и проверка

```bash
make check                       # синтаксис JS и Python, тесты, схема, перевод
cd packaging && makepkg -si      # собрать и поставить пакет
```

Оболочку можно проверить без экрана (подробнее — `docs/ru/building.md`):

```bash
tools/dev/shell-headless.sh start 1600x900
tools/dev/shell-headless.sh eval 'Main.panel.toggleQuickSettings()'
tools/dev/shell-headless.sh shot /tmp/shot.png
```

Удобнее всего в контейнере `archlinux:latest`:

- В Docker добавьте `DisableSandbox` в `/etc/pacman.conf`: песочница pacman
  там не работает.
- Ставьте пакеты только через `pacman -Syu …`. Частичное обновление
  (`-Sy` без `-u`) ломается, когда в Arch меняются библиотеки: так было с
  переходом на openssl 4.1 в ноябре 2026.

## CI и выпуск

- **`repo.yml`** собирает пакет для x86_64 и aarch64 на каждый push. С `main`
  он выкладывает pacman-репозиторий в релизы `repo-x86_64` и `repo-aarch64`
  этого же репозитория.
- **Имя файла пакета.** В PKGBUILD есть `epoch=2`, поэтому версия выглядит
  как `2:0.9.0ALPHA.rN.gHASH`. Двоеточие не принимают ни артефакты, ни релизы
  GitHub, поэтому `tools/repo/build.sh` переименовывает файл (`:` → `.`) до
  `repo-add`.
- **`iso.yml`** (ISO для x86_64) и **`touch.yml`** (образы UTM для aarch64)
  запускаются, только когда меняются их скрипты.
- **`alpha-release.yml`** — версия альфы в своём релизе `vX.Y.Z-alpha`: ISO,
  пакет и `SHA256SUMS`, чтобы можно было откатиться. Запуск — тег
  `v*-alpha` или вручную с полным хешем коммита и номером версии.
  Версия — `HYPEDE_RELEASE` в `apps/settings/CMakeLists.txt`, `pkgver` в
  PKGBUILD и `__version__` программ; 8.0.0ALPHA теперь называется 0.8.
- **Установка новой версии у пользователя.** Репозиторий закрытый, поэтому
  нужен `gh auth login`, затем:
  ```bash
  gh release download repo-x86_64 -R RBXLU/devHypeDE -p 'hypede-git-*.pkg.tar.zst' --clobber
  sudo pacman -U hypede-git-*.pkg.tar.zst
  ```
  После этого — выйти из сеанса и войти снова.

## Сайт (`hypede.github.io`)

- **`try/`, `ru/try/`** — демо HypeDE в браузере (`assets/try/demo.js`,
  `demo.css`). Что браузер не умеет (Wi‑Fi, установка программ, часть
  настроек), открывает окно «Установите полную версию».
- **Значки демо** берутся из этого репозитория:
  `python3 tools/build-try-icons.py ../devHypeDE`.
- **Вики.** `python3 tools/build-wiki.py` собирает вики из `wiki-src/` и
  проставляет версии `?v=` файлам сайта и демо. Нужен `pip install markdown`.

## Состояние на 12 ноября 2026

Сделано и слито в `main` (PR #5):

- **Полировка:** встряхивание курсора, прячущаяся полка, скругления окон,
  перетаскивание в «Файлах», управление с клавиатуры.
- **Помощник и сеть:** ИИ-помощник меняет настройки HypeDE с подтверждения
  пользователя, VPN (WireGuard и файлы), магазин тем.
- **Исправления:** fastfetch показывает HypeDE, AppImage на полке, свои обои,
  Dynamic Island на новом GNOME.
- **Меньше нагрузки в фоне:** индексатор GNOME выключен, malloc настроен
  только для оболочки.
- **Новое:**
  - режим батареи (`battery.js`);
  - «Файлы» как `org.freedesktop.FileManager1`;
  - эскизы окон над полкой (`windowpreviews.js`);
  - Диспетчер задач по Ctrl+Shift+Esc (`apps/tasks`, `tasks.js`);
  - установка программ из лаунчера через pacman и Flathub (`appstore.js`).

Работа к альфе (план — `docs/research/chromeos-15x.md`, отчёты — в
`docs/research/chromeos-15x/`). Сделаны все обязательные пункты, кроме
двух, перечисленных в плане:

- полка: 48, шаг 56, штрих;
- лаунчер: недавние приложения, пузырь 16, открытие 150 мс;
- окна: анимации 200 мс без пружин, меню раскладки 0,5 с и четыре
  варианта, Alt+Tab по окнам, Super+[ ] для столов, кнопки заголовка
  без меню приложения;
- быстрые настройки: плитки сверху, ряд питания внизу, светлый акцент,
  плитки 180×64, ползунки 32;
- трей сегментами и кнопка лаунчера в круге;
- тема «Авто» в «Настройках» и в туре;
- экран блокировки «Chrome OS» (по умолчанию): поле пароля сразу, аватар 96,
  имя, время и кнопки на полке (`ChromeLockDecoration` в `lockscreen.js`);
- «Фото и имя» в начале «Персонализации»: 20 своих аватаров
  (`data/avatars`, `tools/gen-avatars.py`) и своё фото, через AccountsService
  (`apps/settings/src/account.cpp`, `qml/AvatarBlock.qml`);
- графический установщик на ISO: `apps/installer` (GTK4, libadwaita), движок —
  `tools/iso/airootfs/usr/local/bin/hypede-install --batch`; проверка без
  дисков — `hypede-installer --dry-run`;
- HypeOS — имя системы с ISO (`/etc/os-release` пишет `tools/iso/build.sh`),
  HypeDE — её рабочий стол; пакет, ключи и пути по-прежнему `hypede`;
- Школа Linux (`apps/school`): 10 уроков, тексты — в `lessons/ru.json` и
  `lessons/en.json` (одинаковое устройство проверяет тест), прогресс —
  `~/.local/share/hypede/school.json`;
- исправление опечаток в терминале (`apps/typofix`, ключ `terminal-typo-fix`):
  fish — через `vendor_conf.d`, bash — в терминале HypeDE и `profile.d`.

PR #6 — локальный ИИ: понятные ошибки установки и запуска `llama.cpp`
(`apps/assistant/hypede_assistant/localai.py`, тур `apps/welcome`, чат
`apps/assistant/local/chat.html`); служба больше не перезапускается без
конца. Проверьте, слит ли он.

## Открытые задачи

- **Ветка другого агента** `vibe/tote-nearby-guest-updates-04a755`
  конфликтует с `main` в `Makefile`, `README.md`, `README.ru.md` и
  `po/hypede.pot`. С обеих сторон только добавлялись строки: оставьте обе
  части, а затем выполните `make pot`.
- **Публичная версия.** Изменения из `main` dev ещё не перенесены в
  `hypede/hypede`. Раньше их переносили слиянием, см. коммит «Merge prod
  (hypede/hypede) into the dev branch». В dev у пакета `epoch=1`, а в
  открытом репозитории его нет, поэтому до переноса pacman считает пакет
  из dev новее.
- **Вики опережает выпуск.** На hypede.xyz/wiki уже описаны функции из dev
  (VPN, управление с клавиатуры, каталог), которых в публичной версии пока нет.
- **Локальный ИИ после частичного обновления.** `llama-cpp` из Arch собран
  под openssl 4 (`libssl.so.4`). Если система обновлена не полностью, он не
  запускается. Решение — `sudo pacman -Syu` и перезагрузка. Проверка —
  `hypede-ai status` (поле `engine_error`) и `hypede-ai serve`.
