# ChromeOS и HypeDE: программы, настройки, поведение (декабрь 2026)

Ветка `pycodder/brave-ptolemy-jrwvtx`, репозиторий не менялся. Зона: «Настройки», «Файлы»,
терминал, помощник, Диспетчер задач, тур, сочетания, жесты, специальные возможности, телефон,
пользователи. Оболочку (полка, трей, анимации, значки) не трогал.

Не повторяю то, что уже есть в `docs/research/chromeos-15x*` и `chromeos-gap-2026-11.md` и
сделано (поиск в «Настройках», аватар, тема «Авто», Alt+Tab по окнам, столы Super+[ ], диспетчер
задач, Waydroid в «Приложениях», исправление опечаток). Пункты, которые прошлые отчёты уже
называли, но в коде всё ещё нет, помечены «повтор».

Пометки: **[подтв.]** — прочитал на странице по ссылке в конце; **[не проверено]** — знание вне
прочитанных страниц или отзыв поисковика без страницы; **[код]** — проверено по файлам.

Что в ChromeOS 14x–15x по версиям: 143 — в основном для админов (USB-принтеры), 144 — Gemini в
Chrome на Chromebook Plus и «Class Tools», 145 — только исправления безопасности [подтв., по
ChromeUnboxed/ghacks, ссылки внизу]. Для обычного пользователя за год почти ничего нового в
программах и настройках. Поэтому главные расхождения — давние функции, а не свежие.

## Таблица (по важности)

| # | В ChromeOS | В HypeDE | Важн. | Как исправить |
|---|---|---|---|---|
| 1 | Нет красной карточки пожертвований в меню настроек | Карточка `SupportCard.qml` показывается: `show-support-card` по умолчанию `true` [код: схема, стр. 725]. Прошлый отчёт назвал это P0, не сделано (повтор) | P0 | В схеме поставить `false`, строку перенести в «О HypeDE». Одна правка. |
| 2 | — | Последняя страница тура говорит «Super+V — уведомления» (`apps/welcome/hypede_welcome/app.py:139`), а Super+V открывает историю буфера, уведомления — Super+M [код]. Помощник тоже говорит про Super+V как про буфер, значит ошибка только в туре | P0 | Заменить на «Super+M уведомления, Super+V буфер обмена» и обновить `po_{ru,uk,de}.py`. |
| 3 | Скриншот: Ctrl+«Показать окна» (F5), частичный — Shift+Ctrl+«Показать окна»; на клавиатуре без такой клавиши — Ctrl+Shift+F5; запись экрана из того же меню; на планшете Power+Громкость вниз [подтв., 183101 и 10474268] | Только штатный Print у GNOME (`show-screenshot-ui`); Ctrl+(Shift)+F5 не назначены [код: grep по схеме и override] | P1 | В `90_hypede.gschema.override` добавить `<Primary>F5` и `<Primary><Shift>F5` в `show-screenshot-ui` (`screenshot`, `show-screenshot-ui`). Запись — тот же экран GNOME. |
| 4 | Remap клавиш: модификаторы, Esc, Backspace, Caps Lock; «верхний ряд как F-клавиши»; правый щелчок по Alt+клик; шесть клавиш (Home, End…) [подтв., 1047364 и 14803912] | Есть только пользовательские сочетания (`ShortcutsBlock.qml`) и раскладки (`InputSources.qml`); подмены клавиш нет [код] | P1 | Страница «Клавиатура»: переключатели, пишущие `xkb-options` в `org.gnome.desktop.input-sources` (`caps:escape`, `ctrl:nocaps`, `altwin:swap_alt_win`). F-ряд — отдельно, через udev/hid-параметр, «не проверено». |
| 5 | Caps Lock = Alt+Search, потому что на Chromebook нет отдельной клавиши [подтв., 1047364 и 183101] | Нет ни сочетания, ни индикатора Caps Lock в OSD [код: `osd.js`] | P1 | Привязка `<Alt>Super_L` через `Main.wm.addKeybinding` или `xkb-options` `caps:...`, показать OSD. Без этого на Chromebook-железе с HypeDE заглавные буквы только через Shift. |
| 6 | Специальные возможности: Mouse keys, Bounce keys, Slow keys в «Клавиатура и ввод» [подтв., google.com/chromebook/whatsnew]; автоклик в настройках тачпада [подтв., google.com/chromebook/accessibility] | В Catalog только залипание и дребезг [код: стр. 666–668]. Slow keys, Mouse keys, автоклик (dwell) — нет (повтор отчёта 4) | P1 | Три строки: `org.gnome.desktop.a11y.keyboard` `slowkeys-enable`, `mousekeys-enable`; `org.gnome.desktop.a11y.mouse` `dwell-click-enabled`. 15 минут работы. |
| 7 | Специальные возможности: «Выбор для чтения» (Select-to-speak), Диктовка в любое поле, Mono audio, цветовые режимы, ChromeVox Ctrl+Alt+Z [подтв., google.com/chromebook/accessibility] | Есть Orca, лупа, экранная клавиатура. Остального нет. Ctrl+Alt+Z и Super+Ctrl+M не назначены [код] | P1 | Назначить Ctrl+Alt+Z на `screen-reader-enabled`, Ctrl+Super+M на лупу (в override). Mono audio — через PipeWire, способ не проверял. Диктовка — whisper.cpp + `wtype`. |
| 8 | Quick Insert (Launcher+F): ИИ, эмодзи, GIF, ссылки, калькулятор, файлы [подтв., laptopmag и Google «whatsnew»] | У HypeDE Super+F — поиск файлов (Index), поэтому место занято; эмодзи-подборщика нет (Ctrl+. только внутри GTK) [код] | P1 | Сделать Super+F окном «Вставить» с разделами «Файлы», «Буфер», «Эмодзи», «Калькулятор». Эмодзи-данные уже лежат в `data/emoji`. Search+Shift+Space тоже открывает эмодзи [подтв., 183101]. |
| 9 | Буфер обмена Search+V: до 5 элементов, вставка по выбору [подтв., 183101] | `extras.js`: 25 текстовых записей в памяти, картинок и HTML нет, после выхода из сеанса пусто [код]. Окно — модальное; Ctrl+Shift+V (без форматирования) не трогали | P1 | Хранить картинки (`St.Clipboard` `image/png`), запоминать закреплённые записи в `~/.local/state/hypede`. Не обязательно 5 элементов, но стоит держать компактным. |
| 10 | Планшет: жесты на сенсорном экране — свайп вверх с полки домой/обзор, «назад» от края, hotseat, закрепление окон перетаскиванием [не проверено: страница Google не прочитана; поиск вернул только общие статьи] | `tablet.js` лишь переключает профиль (лаунчер на весь экран, полка 56, экранная клавиатура) и не обрабатывает касания. В `overview.js` только TOUCH_BEGIN для закрытия [код]. Для образа HypeDE Touch это главный пробел | P1 | Модуль `touchgestures.js` на `Clutter.TouchpadGesture`/`SwipeTracker` GNOME: свайп вверх от нижнего края — обзор, от левого — «назад» (Alt+Left), долгое нажатие на значок полки — меню. |
| 11 | Звук/питание: автояркость, «Сон при закрытой крышке», адаптивная зарядка, Battery Saver на 20 % [подтв. по 15x-отчёту 5; на странице помощи не проверял] | Питание: проценты, затемнение, сон от сети/батареи, кнопка питания. Нет «крышки», автояркости (`ambient-enabled`), лимита зарядки [код: Catalog, стр. 139–158] (повтор) | P1 | Добавить `lid-close-ac-action`, `lid-close-battery-action`, `ambient-enabled` в `org.gnome.settings-daemon.plugins.power`. Лимит заряда — через `charge_control_end_threshold` с polkit. |
| 12 | Files: Quick View по пробелу, «Сжать в zip», «Поделиться», подключение сетевой папки, свойства [не проверено: страница справки по Files не прочитана; опираюсь на отчёт 5 и поведение приложения] | `apps/files`: есть извлечение, вкладки, поиск, панель сведений, корзина. Нет `compress`, пробела-просмотра, окна свойств, подключения к SMB/SFTP, «Отправить» [код: grep по `hypede_files/*.py`] | P1 | В `window.py` три действия: `compress` (через `zip`/`file-roller` в `operations.py`), `quick-look` (Gtk.Popover с `details.py` на пробел), `connect-server` (Gtk.AppChooser → `Gio.AppInfo` `gvfs` URI, `mount_enclosing_volume`). |
| 13 | Phone Hub («Подключённые устройства»): уведомления телефона, недавние фото, поиск телефона, раздача сети, потоковые приложения; настройка в Settings → Connected devices [подтв., support.google.com/chromebook/answer/10480029] | В `Catalog.qml` раздела нет; в коде только `BluetoothBlock` [код]. Ветка другого агента делает Tote/Nearby, поэтому не дублировать | P1 | Согласовать с веткой `vibe/tote-nearby-guest-updates-04a755`. Основа — KDE Connect/GSConnect, раздел «Подключённые устройства» в «Настройках» с QR-сопряжением. |
| 14 | Quick Share (Nearby Share): отправка файлов телефону из меню «Поделиться» [не проверено, страницу не читал; в отчёте 5 — со ссылкой на TechCrunch] | Нет ни в «Файлах», ни в трее [код] | P1 | LocalSend или `rquickshare` как «Отправить на телефон» в «Файлах» и в быстрых настройках. Тоже зона чужой ветки. |
| 15 | Сочетания: Ctrl+Shift+Q (дважды) — выход; Ctrl+Alt+. / , — смена пользователя; Shift+Alt+M — «Файлы»; Alt+1…8 — значки на полке; Ctrl+Shift+Пробел — смена раскладки; Ctrl+Shift++/− — масштаб экрана [подтв., 183101] | В шпаргалке (`keyboard.js`) значки — Super+1…9, раскладка — штатная GNOME (Super+Space), «Файлы» — только `home`; Ctrl+Shift+Q, Ctrl+Alt+., Shift+Alt+M, Ctrl+Shift+± нет [код] | P2 | В `90_hypede.gschema.override` добавить `logout=['<Primary><Shift>q']` (`media-keys`), `switch-input-source=['<Super>space','<Primary><Shift>space']`, `home=['<Shift><Alt>m', ...]`. Alt+цифра конфликтует с вкладками в браузерах и терминалах Linux: оставить Super. |
| 16 | Несколько пользователей и гостевой режим; «Ограничить вход», «Гость» на экране входа; родительский контроль через Family Link [подтв., support.google.com/chromebook/answer/1059242 и 7680868] | Только `kcm_users` из Plasma [код]. Гостя нет, быстрой смены пользователя в трее нет (оболочка лишь прячет пункт `activateSwitchUser`, `session.js`), родительского контроля нет | P2 | Гость — временная учётная запись на tmpfs (`hypede-guest`, PAM + удаление при выходе). Родительский контроль — `malcontent` (`malcontent-control` + `accounts-service`), показывать как раздел «Семья». Работы много. |
| 17 | Тур первого запуска (OOBE): язык и клавиатура, Wi‑Fi, вход, синхронизация, тема, ассистент [подтв. по отчёту 4, §2.4 — страницу Google не перечитывал] | Тур HypeDE: 8 страниц (`app.py`), без Wi‑Fi, раскладки и направления прокрутки тачпада. Установщик (`apps/installer`) сам следит за сетью, но не предлагает выбрать Wi‑Fi | P2 | Две страницы: «Сеть» (`Gio.NetworkMonitor` + кнопка `hypede-settings --page network`) и «Тачпад» (переключатель `natural-scroll` с анимацией-подсказкой). |
| 18 | Диспетчер задач: столбцы память, ЦП, сеть, PID; «Диагностика» в «О ChromeOS» (батарея, ЦП, память, проверка клавиш) [подтв. частично: Diagnostics упомянута в 1047364] | `apps/tasks`: «Задача», «ЦП», «Память», кнопка «Завершить процесс» [код]. Диагностики нет. Второго сочетания Super+Esc нет | P2 | Добавить столбцы PID и «Сеть» (`/proc/<pid>/net`, примерно), вкладку «Диагностика» с `upower` и `stress-ng`. |
| 19 | Gemini на полке и «Help me read/write»: Gemini в Chrome с 144 на Chromebook Plus; «Help me read» (PDF, статьи) [подтв., ghacks, Google «whatsnew»] | `apps/assistant`: панель справа, вопрос по выделению Super+A (только текст PRIMARY), провайдеры, HypeDE Cloud. Нет правого клика «Сократить/Исправить», нет режима «прочитай этот PDF/страницу» [код] | P2 | Мини-меню над выделением (Island `ai.js` уже имеет шаблоны) + кнопка «Передать окно» в чат (скриншот окна → `--file`). |
| 20 | Select to search (Lens) по долгому нажатию на лаунчер; Text capture копирует текст с картинки [подтв., google.com/chromebook/whatsnew] | OCR есть только в Dynamic Island (`capture.js`); из снимка экрана GNOME текст не копируется [код] | P2 | Пункт «Скопировать текст» в меню скриншота: tesseract из Island. Lens заменить на вопрос помощнику. |
| 21 | Записать экран: окно/область/весь экран, запись микрофона, из того же меню [подтв., 10474268]. GIF в этом описании не упомянут | GNOME Screenshot UI записывает так же; мышь/микрофон — по настройкам GNOME. В Catalog пункт о записи отсутствует [код] | P2 | Ничего срочного. |
| 22 | Терминал: Chromebook-«Linux» через Debian-контейнер (Crostini/Baguette), ChromeVox работает в нём [подтв., support.google.com/chromebook/answer/9145439] | `apps/terminal` на VTE: вкладки, разделение, поиск, ссылки [код]. Контейнера нет, он и не нужен; нет профилей и настройки шрифта в самом приложении | P2 | Добавить «Профили» (шрифт, цвет) в `schemes.py`/меню. Debian-контейнер — `distrobox` как пункт «Другой дистрибутив» по желанию. |
| 23 | Мышь/перо: «Настроить кнопки мыши» (обмен, назначить комбинацию клавиш), планшет с пером [подтв., 14803912] | В «Мышь»: скорость, ускорение, смена кнопок. Назначения кнопок нет. Стилуса нет [код] | P2 | Страница «Перо и планшет» (через `libinput`/`wacom` GNOME); кнопки мыши — через `input-remapper`. |
| 24 | Wi‑Fi: раздача сети с телефона (Instant Tethering), синхронизация Wi‑Fi [не проверено: страницу не читал] | `NetworkBlock.qml` показывает Wi‑Fi и VPN; «Точки доступа», `hotspot` в `Catalog` нет [код] | P2 | Кнопка «Включить точку доступа» через `nmcli device wifi hotspot`. Без аккаунта Google синхронизации сетей не будет, и не нужно. |
| 25 | Печать: «Управление принтерами» и USB-принтеры без драйвера (143) [подтв., helentech.jp / ChromeUnboxed по 143] | Страница «Принтеры» — KDE-модуль `kcm_printer_manager`; ставится из пакета Plasma, если его нет, строка бесполезна [код] | P2 | Проверить на чистой Arch, что пакет в зависимостях; если нет, показать подсказку установки через `appstore.js`. |
| 26 | Блокировка: PIN, отпечаток, Smart Lock (разблокировка телефоном) [не проверено; в отчёте 4 — PIN после альфы] | PAM-стек `include login` (`session/pam-hypede`); PIN и отпечаток в «Экран блокировки» не настраиваются [код] | P2 | Строка «Отпечаток пальца»: `fprintd-enroll` в окне, если демон есть. PIN — отдельным PAM-модулем после альфы. |
| 27 | Раскладки и ввод: Ctrl+Shift+Пробел, подсказки эмодзи, автокоррекция, свой словарь [подтв., 1047364] | `InputSources.qml` умеет добавлять раскладки; автокоррекции и словаря нет (в GNOME такой службы нет) | P2 | Ничего в оболочке; в туре назвать Ctrl+. для эмодзи. Автокоррекцию не делать. |
| 28 | Фокус: таймер, цель, звуки, не беспокоить [подтв., отчёт 5; страницы Google не перечитывал] | `modes.js`: режимы Work/Game/Study; таймера нет (grep по «timer» пуст) [код] (повтор) | P2 | Таймер 25 минут (`GLib.timeout_add_seconds`) и кольцо в трее. |
| 29 | Android-приложения (ARC) с установкой из Play и общим уведомлением [подтв. косвенно, support.google.com/chromebook/answer/9145439 про Linux; про Android — по отчёту 5] | Waydroid через `hypede-android`: настройка один раз, значки в лаунчере [код: `Catalog.qml:601`]. Уведомления Android приходят в Waydroid-окне, а не в центре HypeDE | P2 | Проверить, что `waydroid` ставится одной командой, и пересылать `notification-listener` позже. Не срочно. |
| 30 | Раздел «Подключённые устройства» отдельным пунктом боковой панели [подтв., 10480029: «Settings → Connected devices»] | В боковой панели «Настроек» такого пункта нет; «Bluetooth» — отдельно [код] | P2 | Заготовка раздела `connected` с Bluetooth, телефоном и «Поделиться» сразу, чтобы ветка Nearby легла в готовое место. |
| 31 | Родительский контроль для детей в Settings → «Люди → Родительский контроль» [подтв., 7680868] | Нет (см. п. 16) | P2 | См. п. 16: `malcontent`. |
| 32 | Клавиатурная шпаргалка Ctrl+Alt+/ с поиском [подтв., 183101 — открывает «Сочетания клавиш»] | Есть: `keyboard.js`, окно с поиском и двумя колонками, по Ctrl+Alt+/ и Super+/ [код]. В списке нет ряда: «Скриншот» без Ctrl+F5, «Выход», «Эмодзи» | P2 | Добавить строки по мере п. 3, 8, 15. |
| 33 | Ctrl+Alt+Z, Ctrl+Search+H (высокий контраст), Ctrl+Search+M (лупа), Ctrl+Alt+стрелки (двигать лупу) [подтв., 183101] | Лупа и высокий контраст — только переключателями [код] | P2 | Три записи в override `org.gnome.desktop.wm.keybindings`/`media-keys` (`magnifier`, `screenreader`, `on-screen-keyboard`). |

## Что в HypeDE уже лучше ChromeOS (не трогать)

- «Настройки» с поиском, который терпит опечатки и раскладку, и «ведёт к строке».
- «Файлы»: рекурсивный поиск, AppImage, панель сведений с эскизом.
- Терминал с разделением и поиском; нативный Linux без ВМ.
- Локальный ИИ без интернета и настройки HypeDE «через помощника» с подтверждением.
- Магазин тем, «Студия тем», аккаунт HypeDE.

## Коротко о том, чего нет и делать не стоит

- ChromeVox, Select-to-speak, Face control, Fast Pair: это закрытые службы Google, портировать
  нечего; брать Orca и свои мелкие замены.
- Синхронизация Wi‑Fi и настроек через аккаунт Google: у HypeDE свой аккаунт, но синхронизировать
  пока нечего.

## Источники

- Сочетания клавиш Chromebook (183101): https://support.google.com/chromebook/answer/183101
- Клавиатура Chromebook (1047364): https://support.google.com/chromebook/answer/1047364
- «Создать сочетания для устройств ввода» (14803912): https://support.google.com/chromebook/answer/14803912
- Скриншот и запись экрана (10474268): https://support.google.com/chromebook/answer/10474268
- Phone Hub (10480029): https://support.google.com/chromebook/answer/10480029
- Добавить человека, гость (1059242): https://support.google.com/chromebook/answer/1059242
- Аккаунт ребёнка, Family Link (7680868): https://support.google.com/chromebook/answer/7680868
- Linux на Chromebook (9145439): https://support.google.com/chromebook/answer/9145439
- «Что нового» в Chromebook (Quick Insert, Help me read, Mouse/Bounce/Slow keys, Face control): https://www.google.com/chromebook/whatsnew/
- Специальные возможности: https://www.google.com/chromebook/accessibility/
- ChromeOS 144, Gemini в Chrome: https://www.ghacks.net/2026/01/24/gemini-arrives-in-chrome-with-the-chromeos-144-update/
- ChromeOS 143 и 145 (тихие выпуски): https://chromeunboxed.com/chromeos-143-rolled-out-and-you-likely-didnt-even-notice-it/ , https://chromeunboxed.com/chromeos-145-is-rolling-out-and-its-another-quiet-update-for-the-masses/
- Quick Insert для всех Chromebook: https://www.laptopmag.com/laptops/chromebooks/all-chromebook-users-can-now-use-the-new-quick-insert-feature
- Прошлые отчёты репозитория: `docs/research/chromeos-15x.md`, `chromeos-15x/4-settings-personalization.md`, `chromeos-15x/5-ai-apps-features.md`, `chromeos-gap-2026-11.md`.

## Ограничения

- Страницы Google на русском, актуальные для 15x, я не открывал; версии 146–159 в поиске не
  нашлись (самое свежее по выпускам — 144 и 145), что в них нового — не проверено.
- Для жестов сенсорного экрана (п. 10), Quick Share (п. 14), Wi‑Fi/Instant Tethering (п. 24) и
  Files (п. 12) прямой страницы справки я не прочитал; пометки в таблице честные.
- Нет доступа к живой ChromeOS, поэтому расположение пунктов в её «Настройках» по версии 15x не
  сверял; опираюсь на отчёт 4.
