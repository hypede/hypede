# Полка, лаунчер и трей: ash (Chromium main) против HypeDE

Дата: 12.12.2026. Исходники ash скачаны с raw.githubusercontent.com/chromium/chromium/main/ash/... в этот же день, код HypeDE — ветка `pycodder/brave-ptolemy-jrwvtx`. Ничего не менялось. Единицы: dip в ash, px в HypeDE (при масштабе 1 это одно и то же). Все пути ash даны от `ash/`. «Клемшел» — обычный ноутбучный режим без планшета.

Важное про ash: в клемшеле `is_dense_ = true` (`shelf_config.cc: UpdateConfig`), поэтому там действуют «плотные» размеры: полка 48, кнопка 48, значок 36. Числа 56/44 относятся к планшету.

| Параметр | ash (файл:константа, значение) | HypeDE (файл:строка, значение) | Совпадает? | Что поменять |
|---|---|---|---|---|
| Высота полки, клемшел | `public/cpp/shelf_config.cc: GetShelfSize` → 48 | `data/schemas/dev.hypede.shell.gschema.xml:31` `shelf-size` = 48 | да | — |
| Кнопка / значок на полке | `shelf_config.cc: shelf_button_size_dense_` 48, `shelf_button_icon_size_dense_` 36 | `style.js:241` `min(icon+12, shelf)` = 48; схема :37 `shelf-icon-size` = 36 | да | — |
| Промежуток между кнопками | `shelf_config.cc: shelf_button_spacing_` 8 | `stylesheet.css.in:120` `.hypede-shelf-apps spacing: 8px` | да (шаг 56) | — |
| Планшет: полка / значок | `shelf_config.cc: kSystemShelfSizeTabletModeNormal` 56, `shelf_button_icon_size_` 44, плотная 48/36 при экране ≤600 | `tablet.js:17-18` 56 и 44 | да, без плотной ветки | Плотный вариант для экранов ≤600 не нужен, пока нет таких планшетов |
| Показ скрытой полки | `shelf/shelf_layout_manager.cc: kMaxAutoHideShowShelfRegionSize` 10 | `shelf.js:32` `AUTOHIDE_EDGE` = 2 | нет | Увеличить полосу у края до 10 (или хотя бы 6): в 2 px курсор попадает с трудом |
| Задержка автоскрытия | `shelf_layout_manager.cc: kAutoHideDelayMS` 200 | `shelf.js:30` `AUTOHIDE_HIDE_DELAY` 200 | да | — |
| Анимация полки | `shelf_config.cc: shelf_animation_duration` 300 мс | `shelf.js:29` 300; `stylesheet.css.in:16` 300ms | да | — |
| Видимая часть спрятанной полки | `shelf_config.cc: hidden_shelf_in_screen_portion_` 3; `workspace_area_auto_hide_inset_` 5 | не нашёл в `shelf.js` (полка уезжает целиком, `_setHidden`) | не проверено | Если полка прячется полностью, оставить 3 px не требуется: это решение дизайна |
| Индикатор запущенного | `shelf/shelf_app_button.cc: kStatusIndicatorRunningSizeJellyEnabled` 6, `…ActiveSize…` 12, `kStatusIndicatorThickness` 2, отступ от края `status_indicator_offset_from_shelf_edge_` 1 | `stylesheet.css.in:158-165` `.indicator-line` 6×2 и 12×2; `.hypede-shelf-dot margin-bottom: 1px` (:137); умолчание `shelf-running-indicator` = 'line' (схема :303) | да | — |
| Карточка окон над значком | `shelf_config.cc: shelf_preview_height_` 200, `shelf_preview_max_width_` 300, отношение 1,5…0,666 | `windowpreviews.js:14-15` миниатюра 220×140; задержки 400/120/300 мс (:11-13) | нет, свой формат | Это не значения ash, а выбор дизайна; в ash 300 мс «долгого» показа тут не берётся, сравнивать нечего |
| Фон полки | `shelf_config.cc: GetShelfBaseLayerColorId` → `system-base-elevated` = `surface3` с α 0,9 (`ui/chromeos/styles/cros_sys_colors.json5`); блюр `shelf_blur_radius_` 30 | `schema :282` `shelf-opacity` = 80; база RGB 18,19,21 (тёмная) и 242,244,248 (светлая) в `style.js:19-20`; шаблон 0,78/0,80 (`gen-shell-css.py:18,54`) | почти | Поднять α до 90, если нужен тот же вид без блюра; с блюром оставить 80 |
| Высота пилюли трея | `shelf_config.cc: control_size()` 36 (клемшел), отступы `(shelf_size-control_size)/2` = 6 | `stylesheet.css.in:83` `.panel-button margin: 8px 0` → высота 32 | нет | `margin: 6px 0` даст 36 как в ash |
| Скругления пилюль трея | `tray/tray_background_view.cc: GetRoundedCorners` → `control_border_radius` = 18 снаружи, `kUnifiedTrayNonRoundedSideRadius` 4 внутри (`tray/tray_constants.h`) | `stylesheet.css.in:288-291` 16 снаружи, 4 внутри | почти | 16 → 18 вместе с высотой 36 |
| Иконка и отступы в трее | `tray_constants.h: kUnifiedTrayIconSize` 18, `kUnifiedTraySpacingBetweenIcons` 6, `kUnifiedTrayContentPadding` 12 | `stylesheet.css.in:317` `icon-size: 20px`, :322 `spacing: 6px`, `-natural-hpadding` 14 (:270) | иконка нет, отступ да | Иконки 20 → 18 |
| Кнопка лаунчера | `shelf/home_button.cc`: круг `control_size` 36, при `is_in_app_` без фона | `stylesheet.css.in:102-117` кольцо 14 px с рамкой 2, `margin: 8px 4px 8px 2px`, фон `tray_bg` | близко | Вместе с трей-пилюлями поставить margin 6 px, тогда круг станет 36 |
| Ширина панели быстрых настроек | `system/unified/unified_system_tray_bubble.cc: preferred_width = kWideTrayMenuWidth` 400 (`tray_constants.h:32`) | `stylesheet.css.in:1225` `.quick-settings.hypede-m3 width: 368px` | нет | 368 → 400. Старый отчёт и AGENTS.md пишут про «плитки 180×64», в CSS этого нет |
| Плитка: размер | `tray_constants.h: kPrimaryFeatureTileWidth` 180, `kFeatureTileHeight` 64, `kCompactFeatureTileWidth` 86 | `stylesheet.css.in:1233` `min-height: 72px`; базовое правило :372-375 `min-width/max-width: 13em` | нет | Высота 72 → 64; ширину не задавать жёстко, пусть считается от панели 400 (две плитки по ~180) |
| Плитка: радиус, иконка | `unified/feature_tile.cc: kDefaultCornerRadius` 16, `kIconSize` 20, `kIconButtonCornerRadius` 12 | `stylesheet.css.in:1234` радиус 20; иконка 20 (:1259) | радиус нет | 20 → 16 (и в :398-403 для плиток с меню) |
| Плитка: зазоры | `unified/feature_tiles_container_view.cc: kFeatureTileMargins` по 4 по бокам, `kRowContainerMargins` 4 сверху/снизу (итого 8 между плитками), внутренние 16 | `stylesheet.css.in:1227-1230` spacing 8; `.quick-settings padding: 16px` (:363) | да | — |
| Плитка: шрифт | `style/typography.cc: kCrosButton2` Google Sans 13/500 (название), `kCrosAnnotation1` 12/400 (подпись) | `stylesheet.css.in:1262-1268` 13px/500 и 12px | да | — |
| Радиус панели быстрых настроек | `unified/unified_system_tray_bubble.cc: kSystemTrayBubbleCornerRadius` 24 | шаблон :364 = 24, но `style.js:260` перекрывает `radius + 4` = 20 при `corner-radius` 16 | нет в живом сеансе | Убрать правило из `style.js` или считать `radius + 8` |
| Ползунок | `unified/quick_settings_slider.cc: kFullSliderRoundedRadius` 16 → высота 32; полоса 2; `unified_slider_view.cc: kQsSliderBorder` 4/4/4/16 | `stylesheet.css.in:889-890` `-barlevel-height: 32px`, ручка 16 | да | — |
| Верхняя / нижняя часть панели | `unified/quick_settings_header.cc: kHeaderPadding` 16,16,0,16; `quick_settings_footer.cc: kQuickSettingFooterPadding` 16, зазор 8 | `quicksettings.js:34-39` порядок плитки → ползунки → фон → нижний ряд | да по порядку | — |
| Календарь и центр уведомлений | `tray_constants.h: kWideTrayMenuWidth` 400, `kMessageCenterPadding` 8 | `stylesheet.css.in:523-526` `.datemenu-popover` радиус 20, GNOME-календарь внутри панели | нет | Ширину задать 400, радиус 24 как у ash-пузырей |
| Уведомления: ширина | `ui/message_center/public/cpp/message_center_constants.h: kNotificationWidth` 360; в центре `message_center_constants.h: kNotificationInMessageCenterWidth` 384 | в шаблоне ширина не задана (берётся GNOME) | не проверено | Можно закрепить 360 для баннера |
| Уведомления: скругления | `notification_center/message_center_constants.h: kMessagePopupCornerRadius` 16; внутри списка `…InnerCornerRadius` 4, `…ScrollViewCornerRadius` 16; зазор в списке 2 | `stylesheet.css.in:535-538` `.message` радиус 16, но `style.js:263` ставит `radius − 4` = 12 | нет | Убрать перекрытие в `style.js` или не вычитать 4 |
| Уведомления: зазор между баннерами и их число | `message_center_constants.h (ui): kMarginBetweenPopups` 8 (ChromeOS), `kMaxVisiblePopupNotifications` 3 | `#notification-container margin: 8px` (:586) | близко | — |
| Размер пузыря лаунчера | `app_list/views/…`: 640, при рабочей области ≤1200 → 544; высота 688 (по отчёту 1-shelf-launcher.md, п. 2.2; исходник с этими константами в этом заходе не нашёл) | `launcher.js:40-41` 688 и 544; CSS :669 `width: 640px`; формула высоты `min(688, work−48)` (`launcher.js:603`) | да, кроме высоты | Высоту считать как `work − полка − 16`, как в ash |
| Радиус пузыря лаунчера | `ash/bubble/bubble_constants.h: kBubbleCornerRadius` 16 (`app_list_bubble_view.cc` берёт его же) | `stylesheet.css.in:645` 24, но `style.js:259` перекрывает `radius − 4` = 12 при умолчании | нет | В `style.js` вернуть `radius` (16); шаблон 24 убрать |
| Появление пузыря | `app_list_bubble_view.cc`: 150 мс, снизу +8 px и высота 75 → 100 %, α линейно; закрытие 100 мс; боковая полка 100 мс | `launcher.js:560` 150 мс (полный экран 200), старт `scale 0.95`, подъём 8, EASE_OUT_CUBIC; закрытие в жесте 220 мс (:584) | да, кроме закрытия | Закрытие сделать 100 мс |
| Поле поиска | `search_box/search_box_constants.h: kSearchBoxPreferredHeight` 48, `kSearchBoxBorderCornerRadius` 24, `kBubbleLauncherSearchBoxIconSize` 20, кнопки 36; кольцо фокуса 2 при отступе 4, радиус 28 | `stylesheet.css.in:1304-1311` высота 48, плоское без фона; :694 значок 18 px; в полном экране пилюля :674 | значок нет | 18 → 20 |
| Сетка: плитка и значок | `public/cpp/app_list/app_list_config.cc` (плотный, его использует пузырь, `app_list_bubble_view.cc:90`): ширина 80, высота 88, значок 48, подпись 18 | `style.js:243,265` ширина = `launcher-icon-size + 48` = 96; высота из отступов (:752-757) | нет | Ширину 96 → 80 и высоту 88; значок 48 уже совпадает |
| Фокус плитки и папка | `app_list_config.cc: grid_focus_corner_radius_` 8; папка: подложка 56, радиус 16, видимая часть 44; `app_list_folder_view.cc: kFolderBackgroundRadius` 12, `kFolderTransitionDuration` 250 мс | `stylesheet.css.in:772` радиус значка папки 18, плитки `radius−4` = 12 (`style.js:265`) | нет | Фокус плитки 12 → 8, значок папки 18 → 16 |
| Недавние приложения | `app_list/views/recent_apps_view.cc: kMinRecommendedApps` 4, `kMaxRecommendedApps` 5 | `launcher.js:38-39` 4 и 5 | да | — |
| «Продолжить» | `app_list_bubble_apps_page.cc: kContinueColumnCount` 2, отступы 16, зазор секций 16 | `launcher.js:35-37` 3–4 карточки | не сверял раскладку | Проверить, что карточки идут в два столбца |
| Градиент прокрутки | `app_list_bubble_apps_page.cc: kScrollViewGradientSize` 16 | не нашёл | нет | Мелочь: добавить 16 px затухания сверху и снизу |
| Строка результата поиска | `app_list/views/search_result_view.cc: kDefaultViewHeight` 40, `kPreferredIconViewWidth` 56, `kTextTrailPadding` 16 | `stylesheet.css.in:798-800` отступы 8/12 вокруг значка 32 (`launcher.js:31`) → ~48 | нет | Высоту 48 → 40 |
| Шрифт интерфейса | `style/typography.cc`: Google Sans / Google Sans Text, кегли 10–16, для тела 14/13, заголовок окна 16/500 | `stylesheet.css.in:5` Google Sans Flex, Google Sans, Roboto…; полка 10,5pt ≈ 14 px (:11) | да | — |
| Цвет плитки «вкл.» | `unified/feature_tile.cc: kCrosSysSystemPrimaryContainer` (в тёмной = смесь `primary30`+`secondary30`, в светлой `primary90`), текст `…OnPrimaryContainer` | `gen-shell-css.py:36-38,70-72` смесь акцента с белым 40 % (тёмная) и с чёрным 85 % + белый текст (светлая) | нет в светлой теме | Светлая тема: взять светлую заливку (`primary90`) и тёмный текст (`primary10`), как в ash |
| Фон выключенной плитки / трея | `kCrosSysSystemOnBase`: тёмная `rgba(neutralvariant40, 0.5)`, светлая `rgba(neutralvariant99, 0.6)` | `gen-shell-css.py:25,32` тёмная белая α 0,10 / 0,08; светлая белая 0,6 / 0,85 | светлая трей да, плитка нет | Светлая плитка 0,85 → 0,6 |

## Как проверено

- Файлы ash читались целиком, а не по описанию: `public/cpp/shelf_config.cc`, `shelf/shelf_layout_manager.cc`, `shelf/shelf_app_button.cc`, `shelf/home_button.cc`, `system/tray/tray_constants.h`, `system/tray/tray_background_view.cc`, `system/unified/feature_tile.cc`, `unified_system_tray_bubble.cc`, `feature_tiles_container_view.cc`, `quick_settings_slider.cc`, `quick_settings_header.cc`, `quick_settings_footer.cc`, `app_list/views/app_list_bubble_view.cc`, `app_list_bubble_apps_page.cc`, `app_list_folder_view.cc`, `recent_apps_view.cc`, `search_result_view.cc`, `search_box/search_box_constants.h`, `bubble/bubble_constants.h`, `public/cpp/app_list/app_list_config.cc`, `style/typography.cc`, `notification_center/message_center_constants.h`, `ui/message_center/public/cpp/message_center_constants.h`, `ui/chromeos/styles/cros_sys_colors.json5`.
- Не нашёл, где в `main` лежат размеры пузыря 640/544/688: в `app_list_bubble_view.cc` их нет. Эти три числа в таблице взяты из отчёта `docs/research/chromeos-15x/1-shelf-launcher.md`, сам исходник не открывал.
- Версия `main` на момент чтения — M16x (без точного номера; `chrome/VERSION` не открывал).
- Стили HypeDE смотрел в шаблоне `shell/theme/stylesheet.css.in` и в слое пользовательских настроек `style.js` (`_baseCss`). Второй перекрывает первый, поэтому реальные радиусы в сеансе берутся оттуда.
- Не запускал оболочку, поэтому проверка «в пикселях на экране» (например, высота пилюли трея 32) выведена из CSS и может отличаться на ±1–2 px из-за внутренних отступов St.

## Ссылки на исходники

- https://chromium.googlesource.com/chromium/src/+/main/ash/public/cpp/shelf_config.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_layout_manager.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_app_button.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/tray/tray_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/tray/tray_background_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/unified/feature_tile.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/unified/unified_system_tray_bubble.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/unified/quick_settings_slider.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/app_list_bubble_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/public/cpp/app_list/app_list_config.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/search_box/search_box_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/bubble/bubble_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/style/typography.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/notification_center/message_center_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ui/chromeos/styles/cros_sys_colors.json5
