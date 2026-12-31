# HypeDE и ash (Chromium OS): окна, анимации, жесты, клавиши

Дата: 12 декабря 2026. Код HypeDE — ветка `pycodder/brave-ptolemy-jrwvtx`, ничего не менялось.
Chromium — `main`, файлы читались с `raw.githubusercontent.com/chromium/chromium/main/<путь>` (ниже `C:<путь>`).
Проверялась и прошлая работа `docs/research/chromeos-15x/3-windows.md` (24 ноября): что с тех пор исправлено, а что осталось.

Условные обозначения: Search = Super в HypeDE (так сказано в `data/schemas/90_hypede.gschema.override:23-24`).
`kAcceleratorData` — полный список в `C:ash/public/cpp/accelerators.h`. В Chromium Search называется `COMMAND`.

## Что изменилось с ноября (проверка прошлого исследования по текущему коду)

| Пункт из 3-windows.md | Тогда | Сейчас в HypeDE | Статус |
|---|---|---|---|
| Меню раскладки через 2 с | `snap-menu-delay`=2000 | 500 (`dev.hypede.shell.gschema.xml:189-193`), в коде минимум 300 (`snaplayouts.js:342`) | исправлено, совпадает с `kPieAnimationHoverDuration`=500 мс |
| Состав меню | 6 схем | по умолчанию 2 схемы (половины, 2/3+1/3) + «Во весь экран» + «Float» (`snaplayouts.js:131-148`); остальные четыре за ключом `snap-menu-more`=false | исправлено, ближе к ash |
| Анимации окон | 0,86, пружина 520 мс | `DROP_SCALE`=0.95, 200 мс, EASE_OUT_CUBIC (`windows.js:18-23, 141-178`) | исправлено |
| Кнопки заголовка | `appmenu:minimize,maximize,close` | `:minimize,maximize,close` (`90_hypede.gschema.override:20`) | исправлено |
| Alt+Tab | приложения | `switch-windows=<Alt>Tab`, приложения на Super+Tab (`override:27-30`) | исправлено (по смыслу; внешний вид — родной GNOME) |
| Сочетания столов | не назначены | Super+[ / ], Shift+Super+[ / ], Shift+Super+1…8 (`override:31-42`) | исправлено частично (см. таблицу 2) |
| 4-пальцевые жесты | нет горизонтальных | см. таблицу 1 | не доделано, см. ниже |

## Таблица 1. Поведение и параметры

| Поведение / параметр | ash (файл, значение) | HypeDE (файл:строка) | Совпадает? | Что поменять |
|---|---|---|---|---|
| Открытие окна | масштаб 0,95, прозрачность, `kWindowAnimation_ScaleFactor=.95f` (`C:ui/wm/core/window_animations.cc:209`) | 0,95, 200 мс, EASE_OUT_CUBIC (`windows.js:21,146-153`) | да | ничего |
| Закрытие окна | обратная анимация, в ash те же 200 мс по умолчанию (в `window_animations.cc` значения 150 мс — только для меню, `kDefaultAnimationDurationForMenuMS`, стр. 204) | 0,95, 200 мс (`windows.js:172-175`) | да | ничего |
| Сворачивание | 200 мс (`kLayerAnimationsForMinimizeDurationMS`, `C:ash/wm/window_animations.cc:65`); EASE_IN при показе, EASE_IN_OUT при скрытии (стр. 479); при скрытии прозрачность не меняется первые 3/4 длительности, потом гаснет за 1/4 (`C:ash/wm/window_animations.cc`, около стр. 484-495) | 200 мс; сворачивание EASE_IN_OUT_CUBIC, разворот EASE_OUT_CUBIC (`windows.js:187-193`) | в основном да | разворот: у ash EASE_IN, у HypeDE EASE_OUT_CUBIC. Мелочь; пауза прозрачности 3/4 не воспроизведена |
| Перекрёстное растворение при смене размера (разворот, прикрепление) | 200 мс, предел 400 мс (`kCrossFadeDuration`, `kCrossFadeMaxDuration`, `C:ash/wm/window_animations.cc:68-70`) | не нашёл: окно меняет размер средствами Mutter | не проверено, скорее нет | как расширение, не срочно |
| Подъём окна из-под курсора, «джинн», «желе» | в ash нет | `minimize-genie`, `window-wobbly`, оба по умолчанию выключены (схема) | расхождение, но безвредное (выключено) | оставить выключенными |
| Скругление окна | 12 dp при «rounded windows» (из прошлого исследования, `C:chromeos/ui/base/chromeos_ui_constants.h`; в этот раз файл скачал, но значение сверял по прошлому отчёту) | 12 (`schema window-corner-radius`, default 12; `corners.js` ставит шейдер только окнам без собственных скруглений, `corners.js:116-121`, и отключает для X11, стр. 150-170) | да | окна X11 (Steam, игры) остаются без скруглений; в ash так не бывает, но на Linux это осознанная плата |
| Тень окна | высота 24 у активного, 12 у неактивного (`C:ui/wm/core/shadow_types.h:32-36`) | два слоя: (3 px, dy 1, 0,3) и (10 px, dy 4, 0,16), неактивное окно — половина силы (`corners.js:141`) | нет | у ash размытие в 24 dp. Если хотите «как в Chrome OS» — слои вида (24, 24, ~0,24) и (24, 0, ~0,10); цифры из прошлого отчёта, на экране не сверял |
| Меню раскладки: открытие | наведение 500 мс, долгое нажатие 150 мс (`C:chromeos/ui/frame/caption_buttons/frame_size_button.cc:47,56-57`) | наведение 500 мс (`snaplayouts.js:342`); долгого нажатия нет, показывается через `GLib.timeout_add` по движению указателя | частично | добавить открытие по долгому нажатию (150 мс) и по сенсору; клавиатурного открытия тоже нет (см. таблицу 2, Search+Z) |
| Меню раскладки: состав | Half, Partial, Fullscreen, Float (`C:chromeos/ui/frame/multitask_menu/multitask_menu_view.cc`) | половины, 2/3+1/3 (и ещё 1/3+2/3), «Во весь экран», «Float» (`snaplayouts.js:131-148`) | да, по умолчанию | у ash Partial — одна кнопка с двумя вариантами; у HypeDE это отдельные карточки. Менять не нужно |
| Размеры кнопок меню | 108×72, радиус 7, внутренний 4 (`C:chromeos/ui/frame/multitask_menu/multitask_menu_constants.h:13-18`) | 92×58 (`snaplayouts.js:21-22`) | нет | CARD_W=108, CARD_H=72 |
| Прикрепление перетаскиванием | зона 10 % по главной оси, отступ 12 dp, подсветка 25 %, окно едет 250 мс (`C:ash/wm/splitview/split_view_constants.h`) | `edge-tiling=true` (`override:66`), то есть родной Mutter: зона и анимация Mutter | нет (не сверено значениями) | при желании подгонять через собственную подсветку; не критично |
| Разделитель между прикреплёнными окнами | 6 dp, при перетаскивании 8; ручка 2×16, при наведении 4×48; минимум 15 % (`split_view_constants.h`, `C:chromeos/ui/wm/constants.h:23`) | нет (Mutter не умеет) | нет | единственный путь — свой разделитель на сцене; крупная работа |
| Прикрепление клавишей | Alt+[ и Alt+] — `kWindowCycleSnapLeft/Right` (`C:ash/public/cpp/accelerators.h`); порядок долей в коде не нашёл (`C:ash/accelerators/accelerator_commands.cc:1908-1950` ушло в `WM_EVENT_CYCLE_SNAP_PRIMARY`, реализация в window_state.cc, не читал) | Alt+[ / ], цикл 1/2 → 2/3 → 1/3 (`keyboard.js:21, 317-331`) | сочетание да, порядок не проверен | сверить порядок долей с window_state.cc, если нужно точное совпадение |
| Float: размер | 1/3 ширины × 70 % высоты (`kFloatedWindowClamshellWidthRatio`, `...HeightRatio`, `C:ash/wm/float/float_controller.cc:63-64`); отступ 8 dp (`kFloatedWindowPaddingDp`, `C:chromeos/ui/wm/constants.h:14`); если окно уже меньше — остаётся своего размера (стр. 628-631) | 36 % × 42 %, отступ 16, всегда правый нижний угол (`extras.js:31-34`) | нет | 1/3 × 0,7, отступ 8; не уменьшать окно, которое уже меньше; запоминать угол (в ash несколько углов) |
| Float: размещение | прилипание к углам (`float_controller.cc`, `GetFloatBounds`), «убираться» в край на планшете (tuck) | всегда правый нижний угол; поверх всех окон через `make_above` | частично | прилипание к четырём углам при перетаскивании |
| Alt+Tab: порядок и вид | MRU, плашка с радиусом 16, поле 40, вертикальное 60, промежуток между эскизами 12 (`C:ash/wm/window_cycle/window_cycle_view.cc:64-76`); появление 100 мс, слайд 120 мс (стр. 94-97) | `switch-windows` в родном переключателе GNOME (`override:27-28`); внешний вид — `.switcher-list` из `style.js:98` | по порядку да, по виду нет | эскизы крупнее и «Current desk / All desks» — только своим переключателем; в первую очередь не нужен |
| Alt+Tab: циклы окон одного приложения | `kCycleSameAppWindowsForward/Backward` в `accelerator_actions.h` (сочетание в списке kAcceleratorData не нашёл) | `switch-group` в шпаргалке (`keyboard.js:101`) | не проверено | — |
| Столы: максимум и панель | панель с превью высотой 64 dp, радиус превью 8, максимум 8 (`C:ash/wm/desks/desks_constants.h`; про 8 — прошлый отчёт, `GetMaxNumberOfDesks` в `desks_util.h:36` не читал) | динамические рабочие области GNOME (`override:67 dynamic-workspaces=true`), без лимита | нет | не критично; а вот «Save desk for later», кнопка стола на полке и объединение столов отсутствуют |
| Переключение столов жестом | 4 пальца вбок; непрерывная анимация: старт после 5 единиц (`kContinuousGestureMoveThresholdDp`), длина жеста 420 (`kTouchpadSwipeLengthForDeskChange`, `C:ash/wm/desks/desks_constants.h:26`), быстрая анимация 150 мс, обычная 300 мс (`C:ash/wm/desks/root_window_desk_switch_animator.cc:54-58`) | у HypeDE горизонталь не обрабатывается, если пальцев не три в браузере (`gestures.js:101-104`); дальше жест отдаётся GNOME, `gestures.js:62-69`. Сколько пальцев у GNOME для столов — по умолчанию, не проверено | неясно | проверить на экране, сколько пальцев переключают столы; если три, то это расхождение с ash (там 3 пальца вбок в обзоре двигают выбор, а столы — 4) |
| 3 пальца вверх | входит в обзор, порог 300 dp по вертикали (`kVerticalThresholdDp`, `C:ash/wm/gestures/wm_gesture_handler.h:27`), решается по окончании жеста | вверх отдаётся GNOME (`gestures.js:95-97`), у GNOME обзор идёт за пальцами | да по смыслу | — |
| 3 пальца вниз | только выход из обзора (`wm_gesture_handler.cc:33-62`); «показать рабочий стол» нет | сворачивает все окна, вертикаль по DISTANCE=300, THRESHOLD=0,3 (`gestures.js:9-11`) | нет (у HypeDE больше) | убрать, если нужна точность; у ash этого жеста нет. В схеме ключа `touchpad-gestures` описано как «как в Chrome OS» — это неточно |
| 3 пальца вбок | в обзоре двигает выбор на шаг (порог 330 dp, `kHorizontalThresholdDp`); вне обзора ничего (`wm_gesture_handler.cc:208-224`) | в браузере — Ctrl+Tab / Ctrl+Shift+Tab, шаг 110 (`gestures.js:12, 118-134`); вне браузера отдаётся GNOME | нет | в ash вкладками браузера занимается сам Chrome; можно оставить как бонус |
| 4 пальца | только горизонталь: столы. Вертикали нет | вверх — лаунчер, вниз — рабочий стол (`gestures.js:105-110`) | нет | вверх на 4 пальцах для лаунчера в ash отсутствует (лаунчер — Search и клавиша); оставить как удобство, но не писать «как в Chrome OS» |
| Порог начала жеста | 5 (continuous) / 300 и 330 (разовые) | DECIDE=12 | нет | не критично |
| Снимки экрана | `kTakeScreenshot` = Ctrl+F5 (overview key), `kTakePartialScreenshot` = Ctrl+Shift+F5, `kTakeWindowScreenshot` = Ctrl+Alt+F5 (в списке «Ctrl+MEDIA_LAUNCH_APP1»); Print и Alt+Print — тоже (`C:ash/public/cpp/accelerators.h`). Панель захвата: кнопки 32×32, высота панели 64, отступ снизу 16 (`C:ash/capture_mode/capture_mode_constants.h:19,128-131`); запись ВЕБМ, GIF только для области (`capture_mode_controller.cc:200-205`); остановка записи — Search+Shift+X | родное окно снимков GNOME (`Main.screenshotUI`, `actions.js:192`, `edgepanel.js:98`, `quicksettings.js:54`); сочетания — GNOME по умолчанию: Print и т. д. (`keyboard.js:93`) | нет по оформлению, да по смыслу | сочетание Ctrl+F5 и Ctrl+Shift+F5 не привязаны (см. таблицу 2); панель захвата как в ash — отдельная большая работа |
| Буфер обмена: размер | 5 записей (`kMaxClipboardItems`, `C:ash/clipboard/clipboard_history_util.h:32-38`); текст, HTML, изображения, файлы | 25 записей только текста, хранится в памяти (`extras.js:11, 38-41`) | нет | по размеру у HypeDE больше, а вот изображения и HTML не поддержаны; в ash элементы ещё и вставляются по Enter и цифрами |
| Буфер: сочетания | Search+V открывает меню; Search+Shift+V — вставка простым текстом, когда меню открыто (`kPasteClipboardHistoryPlainText`) | Super+V открывает модальное окно (`extras.js:54`); вставка простым текстом отсутствует (вставка и так простая) | да по открытию | добавить цифры 1–5 и Enter для вставки; окно с модальной сеткой отличается от выпадающего меню у каретки |
| Восстановление закрытого окна | Ctrl+Shift+T — вкладка браузера (`kRestoreTab`) | Super+Shift+T — окно приложения, 10 закрытых (`extras.js:12, 120-143`) | другое | в ash такого действия для окон нет; это свой бонус |
| Восстановление сеанса | «informed restore» / window restore | `session.js`, режимы always/ask/never | по смыслу да | — |
| Скорость анимаций | константы | множитель `animation-speed` (схема) | своё | — |

## Таблица 2. Сочетания клавиш: ash против HypeDE

Ашевские — по списку `kAcceleratorData` (`C:ash/public/cpp/accelerators.h`, извлечено скриптом, 171 запись, включая Search-комбинации и системные клавиши). Системные клавиши и функции с физической кнопкой (яркость, громкость, питание, медиа-клавиши) здесь не перечисляются: их обрабатывает GNOME settings-daemon. Отладочные комбинации (`kDebugModifier`) отброшены.
«HypeDE» — по `data/schemas/90_hypede.gschema.override`, `dev.hypede.shell.gschema.xml` и `keyboard.js`.

| Сочетание ash | Действие в ash | Есть ли в HypeDE |
|---|---|---|
| Alt+Tab, Shift+Alt+Tab | Переключение окон по давности | да, `override:27-28` |
| Overview-клавиша (F5), `MEDIA_LAUNCH_APP1` | Обзор (`kToggleOverview`) | нет: в схеме только Super+W (`schema overview-key`); привязки F5/XF86LaunchA не нашёл. Super+W в ash не встречается |
| Search (одиночный) / Shift+Search / `ALL_APPLICATIONS` / `BROWSER_SEARCH` | Лаунчер | да, `overview.js:140-151` (ключ `super-key-action`) |
| Alt+[ / Alt+] | Прикрепить влево/вправо | да, `schema snap-left/right` |
| Alt+= / Alt+− | Развернуть / свернуть | да, `toggle-maximize`, `minimize-window` |
| Alt+Search+F | Float (`kToggleFloating`) | нет: Float у HypeDE на Super+Z (`schema float-window`) |
| Search+Z | Меню раскладки окна (`kToggleMultitaskMenu`) | нет: Super+Z занят под Float. Меню по клавише открыть нельзя |
| Search+Shift+G / Search+Shift+D | Snap Group / сворачивание группы | нет (Snap Groups отсутствуют) |
| Search+Alt+M | Окно на другой монитор (`kMoveActiveWindowBetweenDisplays`) | нет такой привязки; в шпаргалке — родное `move-to-monitor-left/right` GNOME (`keyboard.js:111-112`) |
| Ctrl+Search+, / . / ; / / (`kTilingWindowResizeLeft/Right/Up/Down`) | Изменение размера прикреплённого окна по краям | нет |
| Search+[ / Search+] | Стол слева / справа | да, `override:31-32` |
| Shift+Search+[ / ] | Перенести окно на соседний стол | да, `override:33-34` |
| Shift+Search+1…8 | Перейти на стол 1…8 | да, `override:35-42` |
| Shift+Search+= (и Shift+F12) | Новый стол | нет (динамические столы, но явного действия нет) |
| Shift+Search+− (и Shift+F11) | Закрыть стол | нет |
| Shift+Search+A | Окно на всех столах (`kDesksToggleAssignToAllDesks`) | нет сочетания; `win.stick()` используется только внутри (`desktop.js:106`, `hype.js:100`) |
| Alt+1…8, Alt+9 | Открыть значок на полке по номеру, Alt+9 — последний | нет: у HypeDE Super+1…9 (подпись в шпаргалке `keyboard.js:120`; саму привязку делает GNOME, не проверял) |
| Alt+Shift+L | Фокус на полку | да, `focus-shelf` |
| Alt+Shift+S | Быстрые настройки | да, `focus-quick-settings` |
| Alt+Shift+N | Центр уведомлений | да, `focus-notifications` |
| Search+C | Календарь | нет (Super+M — панель сообщений, `override:85`) |
| Search+V | История буфера | да, `clipboard-history` |
| Search+Shift+V | Вставить простым текстом | нет (не нужно: вставка итак текстом) |
| Search+Esc | Диспетчер задач | нет: у HypeDE Ctrl+Shift+Esc (`schema task-manager`) |
| Ctrl+Search+Esc | Диагностика | нет |
| Ctrl+Search+S, F14 | Шпаргалка по сочетаниям | нет: у HypeDE Ctrl+Alt+/ и Super+/ (`schema shortcuts-overlay`). Старые Ctrl+Alt+/ у ash переведены в «устаревшие» (`kDeprecatedAccelerators`, `C:ash/accelerators/accelerator_table.h:118-127`): теперь там Ctrl+Search+S; Ctrl+/ — «Справка» |
| Search+H, `HELP` | Справка | нет |
| Search+F | Quick Insert (поиск вставок) | нет: у HypeDE Super+F — Index (поиск файлов, `schema file-index`) |
| Search+Space | Sunfish (`kStartSunfishSession`) | нет. Super+Space у GNOME — переключение ввода, HypeDE не меняет |
| Search+Shift+Space, `EMOJI_PICKER` | Эмодзи | не проверено |
| Ctrl+Space, Ctrl+Shift+Space | Смена языка ввода | нет: у GNOME Super+Space / Super+Shift+Space (шпаргалка `switch-input-source`, `keyboard.js:98`) |
| Ctrl+F5, Ctrl+Shift+F5, Ctrl+Alt+F5 | Снимок: экран / область / окно | нет; у GNOME Print и родное окно снимков |
| Print, Alt+Print | Снимок / область | Print — да (GNOME) |
| Search+Shift+X | Остановить запись экрана | нет |
| Search+L | Блокировка | да (`MEDIA screensaver`, шпаргалка `keyboard.js:94`) |
| Search+Shift+L | Сон (`kSuspend`) | не проверено |
| Alt+L / Alt+P (долгое нажатие) | Блокировка/питание | не проверено |
| Ctrl+Alt+T | Crosh | у HypeDE это GNOME-терминал (`media-keys terminal`) |
| Shift+Alt+M | Файлы | нет |
| Ctrl+Shift+Q | Выход | нет (GNOME: Ctrl+Alt+Del / меню) |
| Ctrl+N, Ctrl+Shift+N, Ctrl+T | Новое окно / инкогнито / вкладка | не относится к оболочке (браузер) |
| Ctrl+Shift+T | Вернуть вкладку | аналог — Super+Shift+T для окон, `reopen-window` |
| Ctrl+Shift+−, Ctrl+Shift+=, Ctrl+Shift+0 | Масштаб интерфейса | нет |
| Ctrl+Shift+Обновить (`BROWSER_REFRESH`), Ctrl+Shift+Alt+Обновить | Повернуть экран / окно | нет |
| Ctrl+Alt+Z | Экранный диктор (ChromeVox) | нет (у GNOME свои сочетания для Orca, не проверял) |
| Search+Ctrl+H | Высокий контраст | нет |
| Search+D | Диктовка | нет |
| Search+Shift+K | Меню IME | нет |
| Search+M, `MICROPHONE_MUTE_TOGGLE` | Выключить микрофон | Super+M у HypeDE — сообщения (`override:85`) |
| Search+X | Изменить размер PiP | нет (PiP нет) |
| Alt+Shift+V | Фокус на PiP | нет |
| Ctrl+Назад / Ctrl+Вперёд (`BROWSER_BACK/FORWARD`) | Фокус на предыдущую/следующую панель | нет (у HypeDE свои Alt+Shift+L/S/N) |
| Search+G | Game Dashboard | нет |
| Search+` (Search+Tilde) | Маркер Projector | нет |
| Search+Alt+C | Меню resize lock | нет |
| Search+Alt+S | Фокус на предпросмотр камеры | нет |
| Search+Shift+Esc | Снять закрепление окна | нет |
| Shift+Alt+I, Ctrl+Search+I | Отправить отзыв | нет |
| Ctrl+Alt+, и Ctrl+Alt+. | Сменить пользователя | нет |
| F4 / `ZOOM` | Во весь экран | в шпаргалке `toggle-fullscreen` (GNOME), собственной привязки в расширении нет |
| Ctrl+`ZOOM` | Зеркальный режим мониторов | нет |
| Alt+Zoom | Поменять основной монитор | нет |
| Shift+Alt+P | Инструменты стилуса | нет |

## Что бросается в глаза (кратко)

1. Float и меню раскладки поменялись местами: у ash Search+Z открывает меню раскладки (`kToggleMultitaskMenu`), а Float — Alt+Search+F. У HypeDE Super+Z включает Float, и открыть меню клавишей нельзя.
2. Overview-клавиши (F5) нет, обзор только на Super+W. Ctrl+F5 / Ctrl+Shift+F5 / Ctrl+Alt+F5 для снимков не привязаны.
3. Float: размер 36 % × 42 % и отступ 16 против 1/3 × 70 % и 8 у ash.
4. Жесты: «показать рабочий стол» тремя пальцами вниз и лаунчер четырьмя вверх — выдумка HypeDE, в ash их нет (там 3 вверх/вниз — обзор, 3 вбок в обзоре — выбор, 4 вбок — столы, 300/330/420 dp). Описание в схеме «как в Chrome OS» неточно.
5. Alt+1…9 для значков полки не привязано, у HypeDE Super+N.
6. Нет Shift+Search+=/−, Shift+Search+A, Search+C, Search+Esc, Search+F (Quick Insert), Ctrl+Search+S (новая шпаргалка).
7. Тени окон: (3+10) px против 24 dp у ash; карточки меню 92×58 против 108×72.
8. Нет: разделителя между прикреплёнными окнами, Snap Groups, панели захвата, истории буфера с изображениями (у ash 5 записей, у HypeDE 25 только текста).

## Не проверено

- Порядок долей при повторном нажатии Alt+[ (в `window_state.cc`).
- Сколько пальцев у GNOME для переключения столов.
- Размер максимального числа столов в текущем main (`GetMaxNumberOfDesks`).
- Значение «rounded windows» и радиус 12 по текущему `chromeos_ui_constants.h` (файл скачан, число сверено только по прошлому отчёту).
- Толщина теней на экране.
