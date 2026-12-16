# Статусная область ChromeOS 15x и HypeDE: быстрые настройки, уведомления, календарь

Дата исследования: 24 ноября 2026. Код HypeDE не менялся.

**Как читать пометки.** [И] — подтверждено исходником Chromium (`main`, `chrome/VERSION` = 160.0.8183.0; стабильная ChromeOS сейчас 156). Числа в 15x с высокой вероятностью те же, но по каждой версии отдельно я их не сверял. [Док] — подтверждено справкой или статьёй (URL в конце). [?] — предположение или противоречие в источниках.

---

## 1. Краткий итог: главные расхождения

1. **Нижний ряд вместо верхнего.** В ChromeOS 15x порядок такой: плитки, медиа-карточка, ползунки, **нижний ряд** (кнопка питания с меню, пилюля батареи, шестерёнка). Верхнего ряда с датой, замком, «Выйти» и «Обратной связью» нет. В GNOME и HypeDE порядок обратный: системный ряд, потом ползунки, потом плитки. Это самое заметное структурное отличие. [И]
2. **Цвет включённой плитки и ползунка в светлой теме.** В ChromeOS это светло-голубая заливка `primary80` (#a8c7fa) с тёмным текстом `primary10` (#041e49), причём в обеих темах. У HypeDE в светлой теме тёмный акцент с белым текстом. [И]
3. **Размеры плиток и панели.** Панель 400 px, плитка 180×64, скругление 16, иконка 20. У HypeDE плитка около 13em и 60 px высотой, панель ≈ 420+ px. [И]
4. **Статусная область.** Это сегментные пилюли: высота 36, внешний радиус 18, внутренний 4. Открытая пилюля заливается голубым `primary-container`. У HypeDE пилюли полностью круглые (999px), открытое состояние серое. [И]
5. **Уведомления.** В ChromeOS это отдельная пилюля со счётчиком, отдельный пузырь 400 px с радиусом 24 и стек до 3 всплывающих уведомлений (360 px, радиус 16). В GNOME и HypeDE список уведомлений слит с календарём, а баннер показывается один. [И]
6. **Календарь.** В ChromeOS это отдельный пузырь 400 px: заголовок с месяцем, «Today» и стрелками, вертикальная прокрутка месяцев, «Up Next», задачи и Classroom сверху. В GNOME внутри календаря ещё погода и мировые часы, которых в ChromeOS нет. События у HypeDE по умолчанию выключены. [И][Док]
7. **Focus mode.** В ChromeOS это таймер (по умолчанию 25 мин, от 1 до 300, продление +10), задача, звуки, «Не беспокоить» и кольцо прогресса на полке. «Фокус» в HypeDE (`modes.js`) — набор профилей без таймера и без индикатора. [И][Док]
8. **Ползунки.** В ChromeOS это «пилюля» высотой 32 px с иконкой внутри и стрелкой в подменю. У HypeDE дорожка 22 px, иконка отдельно. [И]
9. **Набор плиток.** В ChromeOS есть «Скриншот/запись», DND (компактная пара 86×64), Cast, Quick Share, Hotspot, Accessibility, VPN, Privacy screen. Night Light и Dark theme переехали в подменю яркости. В GNOME 48 нет плитки DND, нигде нет плитки записи экрана. [И]
10. **Стратегия.** ChromeOS 14x–15x в статусной области почти не менялась: M117 (2023) дал Material You, дальше шли AI и школьные функции. Редизайна Material 3 Expressive для оболочки ChromeOS я не нашёл. Aluminium/Googlebook OS — отдельная Android-платформа с другой раскладкой (Quick Settings сверху справа), и её копировать не нужно. [Док][И]

---

## 2. Как устроено в ChromeOS 15x

### 2.0. Версии и новости
- Стабильная ChromeOS сейчас 156 (справка администратора, обновлена 11.11.2026). С ChromeOS 154 номера идут с шагом 2 каждые 4 недели, а Chrome с сентября 2026 выходит раз в 2 недели. ChromeOS 150 — 20.07.2026, 156 — 23.10.2026. [Док]
- В релизах 144–156 нет изменений быстрых настроек, уведомлений, календаря или полки. Это Gemini in Chrome, Talk to Type, Class Tools, PIN, инвертированный курсор и диагностика сети. [Док]
- Последний крупный редизайн этой области — ChromeOS 117 (27.09.2023): плитки-прямоугольники вместо кругов, отдельная панель уведомлений, ползунки с Live Caption, нижний ряд. [Док]
- **Aluminium → Googlebook OS.** Анонс Googlebook 12.05.2026 (Android Show: I/O Edition), название ОС — Googlebook OS (кодовое имя Aluminium) подтверждено к 21.09.2026, продажи с 04.10.2026. Это Android 17, а не ChromeOS. Quick Settings и уведомления там сверху справа, как в Pixel; Таскбар только для приложений; часы и дата в верхней полосе (Engadget) или слева сверху (Thurrott) — источники расходятся. [Док][?]
- Google обновляет ChromeOS по крайней мере до середины 2034. «Многие новейшие» Chromebook смогут перейти на Googlebook OS, список моделей не опубликован. [Док]
- **Вывод:** оставаться на раскладке ChromeOS 15x (полка снизу, пузыри вверх). Googlebook можно рассматривать только как идею на будущее.

### 2.1. Статусная область на полке [И]
- Порядок в коде (слева направо): overflow, video-conference, Focus, **Holding space**, logout, диктовка, IME-меню, виртуальная клавиатура, stop recording, annotation, palette, media, **Phone Hub**, **пилюля уведомлений**, **пилюля даты**, **системная пилюля**.
- Системная пилюля содержит: время, IME-метку, значок управляемого устройства, Hotspot, сеть, **батарею**. Порядок внутри контейнера в коде именно такой, но на скриншотах время, возможно, справа [?].
- Дата — **отдельная пилюля** «Oct 2» (`MD::Medium`: короткий месяц и число без нуля). Формат совпадает с HypeDE (`%b %-d`). Её клик открывает календарь.
- Пилюли: высота `control_size` = 36 px, радиус 18, соседние стороны 4. У пилюли уведомлений и даты скруглена только «начальная» сторона, у системной только «конечная». Если пилюля уведомлений видна, у даты скруглений нет вовсе.
- Зазор между трей-кнопками 8 px, внутри «основного набора» 4 px. Внутренний отступ пилюли 12 px, иконки сети и батареи 18–20 px, зазор между значками 6.
- Фон: `system-on-base` (в светлой теме rgba(#fafdfb, 0.6)), либо `system-base-elevated`, когда полка прозрачная. Открытая пилюля: `system-primary-container` (#a8c7fa).
- Пилюля **уведомлений**: до 2 иконок важных уведомлений, затем счётчик (круг радиуса 8 px, цифра Roboto 11 px), либо иконка «Не беспокоить». Иконки показываются только на экранах шире 768 px. Пилюля скрыта, когда нечего показывать.
- **Индикаторы приватности** живут в пилюле уведомлений: точка 8 px, при появлении раскрывается в пилюлю 24×50 (68 со шарингом экрана) на 3 с, анимация 333–400 мс. Иконки 16 px. [И]
- **Video-conference tray** показывает тумблеры камеры и микрофона, точка-индикатор радиусом 3 px. **Stop recording** — отдельная красная кнопка. [И]

### 2.2. Пузырь быстрых настроек [И]
- Ширина **400**, радиус **24**, фон `system-base-elevated` (поверхность `surface3` с альфой 0.9) + размытие подложки σ=30. Тени у пузыря по умолчанию выключены (`kSystemTrayShadow` off).
- Блоки сверху вниз: header (только для управляемых/детских устройств), плитки (страницы), точки пагинации (отступ снизу 8), медиа-карточка, ползунки (отступ сверху 4), футер.
- **Плитка:** primary — 180×64, радиус 16, иконка 20; compact — 86×64 (пара равна одной primary). Подпись: Roboto 13/500 (`button_2`), подпись снизу 12/400, у compact 11 px Google Sans. Зазор между плитками 8, поля страницы 16. До 4 рядов на страницу (3, если показана медиа).
- Поведение: плитка-переключатель, плитка-вход в подменю (стрелка 20 px справа) или «значок включает, остальное открывает подменю» (сеть, Bluetooth; значок 36×52 и радиус 12).
- Цвета: выкл — `system-on-base` (светлая: #fafdfb @60%, тёмная: neutralvariant40 @50%); вкл — `primary80` #a8c7fa, текст и иконка `primary10` #041e49. Основа для Material You: акцент из обоев; без него в коде зашит синий (primary40 #0b57d0).
- Состав плиток (порядок в коде): Network; Screen capture и DND (парой compact, если обе есть); Bluetooth; Cast и Auto-rotate (пара compact); Accessibility; Hotspot; Focus; Nearby/Quick Share; Locale; IME; Autozoom; VPN; Privacy screen. **Night Light и Dark theme** открываются по стрелке рядом с ползунком яркости (подменю Display).
- **Подменю** (detailed view) заменяет всю панель: заголовок 64 px с кнопкой «Назад», полоса прогресса 2 px.
- **Ползунки** (громкость, яркость): дорожка-«пилюля» 32 px (радиус 16), иконка внутри слева, отступы (4,4,4,16). Заливка `primary80`, дорожка `system-on-base`. У громкости стрелка в подменю «Звук» (выходы/входы, Live Caption, шумоподавление, усиление микрофона). У яркости — кнопка Night Light или стрелка в подменю Display.
- **Футер:** отступ 16, зазор 8. Слева — кнопка питания 32 px (меню: адрес почты, «Выключить», «Перезапустить», «Выйти», «Заблокировать»; радиус 16). Справа — пилюля батареи (процент; при Battery Saver — жёлтый «warning container», автовключение на 20 %) и шестерёнка Settings. Кнопки «Обратная связь» в QS нет.
- **Медиа:** карточка 400×150 над ползунками, листается точками. Показывается, если плеер не закреплён отдельной кнопкой Media tray на полке.
- **Ползунок-тост** при нажатии клавиш громкости/яркости: пузырь с радиусом 28 над системной областью, тот же слайдер.

### 2.3. Focus mode [И][Док]
- Открывается плиткой «Focus» (подпись — длительность, по умолчанию **25 мин**). Подменю: таймер (кнопки −/+, поле ввода; допустимо от 1 до **300** минут), задача (своя или из Google Tasks), звуки (Nature, Ambiance, Classical, Flow; YouTube Music), «Не беспокоить» (включён по умолчанию).
- На полке появляется кнопка с **кольцом прогресса** (120 шагов), по клику — +10 мин или завершение; финальный экран «ending moment» 9 с с поздравлением.

### 2.4. Уведомления [И]
- **Всплывающие:** ширина 360, радиус 16, поле от правого края 8, до **3** одновременно; автозакрытие 6 с (короткие), 8 с (обычные), 25 с (важные). Над полкой справа.
- **Центр уведомлений** (клик по пилюле уведомлений): пузырь радиус 24, ширина 384+2×8, список с радиусом 16, зазор между карточками 2, внутри группы радиус 4. **Stacked bar** высотой 32 при прокрутке: до 3 иконок скрытых уведомлений и кнопка «Clear all».
- Карточка: иконка приложения 24/16, заголовок 13, текст 12, строка заголовка с временем, кнопка раскрытия, ряд действий, **inline reply**, прогресс, большая картинка, **группировка** (родитель + дети). Анимации 50–300 мс.
- DND — плитка, в пилюле уведомлений при включении иконка «луна»; индикаторы приватности остаются.

### 2.5. Календарь и Glanceables [И][Док]
- Клик по дате открывает **glanceables-пузырь** шириной 400 (если доступны) или календарь внутри QS-пузыря (с кнопкой «назад»). Шорткат `Launcher+C` — [Док] (справка Classroom).
- Календарь высотой 340 (экран ниже 800 px) или 368. Заголовок 32 px: название месяца, кнопка «Today», стрелки вверх/вниз. Месяцы прокручиваются **вертикально**, клик по дню показывает список событий. «Up Next» — карточка ближайшей встречи с кнопкой Join для Meet. Отступы контента 20.
- Над календарём: **Tasks** и **Classroom** (контейнеры с радиусом 24, зазор 8); списки Due soon / No due date / Missing / Done. Несколько календарей — с M125 за флагом. Фича-флаги Tasks/Classroom в `main` включены по умолчанию.
- Нет ни погоды, ни мировых часов.

### 2.6. Экран блокировки [И]
- Основной элемент — «карточка пользователя»: аватар 96 dp (74 и 60 на малых экранах), ширина карточки 306/304/282, затем поле пароля или PIN. Внизу полка со статусной областью и кнопками «Выключить»/«Выйти». Никаких огромных часов по центру.

---

## 3. Сравнение с HypeDE

Эталон = пункты раздела 2. «Совпадает» — только если сверено с кодом.

| Элемент | ChromeOS 15x | HypeDE (файл) | Что сделать | Объём | Приоритет |
|---|---|---|---|---|---|
| Размер пузыря, плитки | 400 px, плитка 180×64, r16 | `stylesheet-*.css`: `.quick-toggle` 13em×~3.6em (m3: min-height 60, r16), пузырь r24, padding 16 совпадают | Задать плитке px-размеры: 180×64, зазор 8, ширина 400 | мало | обязательно |
| Цвет включённой плитки (светлая тема) | primary80 #a8c7fa + текст #041e49 | `gen-shell-css.py`: light `tile_on` = тёмный акцент, `tile_on_fg` белый; dark уже близко (смесь с белым, тёмный текст) | Взять для light те же формулы, что и для dark; то же для слайдера | мало | обязательно |
| Цвет выключенной плитки | светлее пузыря (#fafdfb@60%) | `tile_off` rgba(0,0,0,.06): темнее пузыря | Светлая тема: белёсая заливка, тёмная: светлее фона | мало | желательно |
| Порядок блоков QS | плитки → медиа → ползунки → футер | GNOME: system-row → ползунки → плитки (`quicksettings.js` порядок не меняет) | В `_apply()` переставить `_grid` (system-item в конец, ползунки после плиток) | средне | обязательно |
| Футер | питание (меню Выкл/Перезапуск/Выйти/Заблок.), батарея-пилюля, шестерёнка; нет скриншота, замка, «Обратной связи» | GNOME system-item: батарея, скриншот, настройки, замок, питание; шестерёнка уже ведёт в «Настройки» HypeDE (`shelf.js:_redirectSettingsButton`) | Спрятать кнопки скриншота и замка, питание слева, добавить «Перезапустить» и «Выйти» в меню | средне | обязательно |
| Ползунки | пилюля 32 px, иконка внутри, стрелка в подменю | m3: `-barlevel-height: 22px`, ручка r11, иконка отдельно | Сначала высота 32 и r16 (CSS), потом иконка внутри (кастом) | мало → средне | обязательно (высота) |
| Набор плиток | Network, Capture, DND, BT, Cast, A11y, Hotspot, Focus, Quick Share, VPN, Privacy screen | GNOME: Wi-Fi, BT, профиль питания, Night Light, Dark style, DND (с GNOME 49), авиарежим; «Фокус» (`modes.js`) | Добавить плитку «Скриншот/запись» (`Main.screenshotUI.open()`), плитку DND для GNOME 48 (`show-banners`) | мало | обязательно |
| Compact-плитки | пары 86×64 (Capture+DND, Cast+Rotate) | 2 колонки (tiles) или 3 (round, `quicksettings.js`) | Сетка в 4 колонки, primary занимает 2, compact 1 | средне | желательно |
| Night Light, Dark theme | в подменю яркости | отдельные плитки GNOME | Оставить плитками; перенос — после альфы | средне | после альфы |
| Подменю | заменяют панель, заголовок 64 px, «Назад» | GNOME-овый overlay `quick-toggle-menu` (r20); по замыслу близко | Подогнать заголовок и радиус до 24 | мало | после альфы |
| Поведение плитки | значок включает, остальное открывает подменю | GNOME наоборот: тело включает, стрелка открывает | Не трогать | много | после альфы |
| Страницы плиток | до 4 рядов + точки | нет пагинации | — | много | после альфы |
| Медиа-карточка в QS | 400×150, листается | в GNOME медиа в списке уведомлений (`MediaMessage`); у HypeDE ещё остров на полке и виджет рабочего стола | Остров считать аналогом; позже карточка | много | после альфы |
| Пилюли трея | h36, r18/4, фон on-base, открытая — голубая | `.hypede-tray-date-button`, `.hypede-tray-status`: r999, rgba(0,0,0,.05), checked серый | Радиус 18/4 по сторонам, у открытой пилюли цвет плитки «вкл» | мало | обязательно |
| Дата и время | «Oct 2», отдельная пилюля | `shelf.js:_arrangeTray`: «%b %-d» + время в статус-пилюле | Совпадает; порядок значков/времени сверить на живом устройстве | — | есть и совпадает |
| Пилюля уведомлений | иконки + счётчик + DND-луна | значок-колокол в кнопке даты (`dateMenu._indicator`) | Отдельная кнопка со счётчиком | много | желательно |
| Центр уведомлений | отдельный пузырь 400, r24, «Clear all» | список слит с календарём в `dateMenu` | Минимум: перестилизовать `.message`, `message-list`; полное разделение — позже | средне / много | желательно / после альфы |
| Всплывающие | 360 px, до 3 штук, 6/8/25 с, снизу справа | `notifications.js`: снизу справа ✓, r16 ✓, один баннер | Стек из трёх — переписывать MessageTray | много | после альфы |
| Содержимое карточки | заголовок, раскрытие, действия, inline reply, группы | GNOME-карточки (группы по приложению, действия, ответ) | Только стили | мало | после альфы |
| Календарь | отдельный пузырь 400, Today-пилюля, прокрутка вертикальная, Up Next | GNOME Calendar, r16; `calendar.js` включает события (`calendar-events` выкл) | Скрыть погоду и мировые часы, пилюля «Today», радиус 24 | мало | желательно |
| События, Tasks, Classroom | Google Calendar, Tasks, Classroom | события только через EDS (`calendar.js`) | Tasks/Classroom — после альфы | много | после альфы |
| Focus mode | таймер 25 мин (1–300), +10, задача, звуки, кольцо на полке | `modes.js`: профили Work/Game/Study без таймера | Добавить таймер, кольцо в трее, DND включён по умолчанию | средне | желательно |
| Индикаторы приватности | точка 8 px → пилюля 24×50 | GNOME-индикаторы камеры/микрофона/геопозиции (`modes/hypede.json`: `screenRecording`, `screenSharing`) | Подогнать стиль под точку | мало | желательно |
| Запись экрана | красная кнопка «Stop» на полке | GNOME-индикатор записи в той же панели | Стилизовать | мало | желательно |
| IME-метка | в системной пилюле (EN) | `keyboard` — отдельная кнопка панели | Подогнать стиль, перенести внутрь пилюли | мало | после альфы |
| Тост громкости/яркости | пузырь r28 над системной областью | `showOsd` / `.osd-window` (999px, GNOME OSD) | Позже | средне | после альфы |
| Фон меню | блюр σ30, альфа 0.9 | `menublur.js`: готовая подложка вместо живого блюра | Совпадает по виду, сделано дешевле | — | есть, отличается |
| Экономия заряда | авто на 20 %, пилюля батареи жёлтая | `battery.js`: лёгкий режим по батарее; плитки/пилюли не меняет | Добавить жёлтый вид пилюли | мало | после альфы |
| Phone Hub, Holding space | есть значки в полке | нет; ветка другого агента `vibe/tote-nearby-guest-updates-04a755` | Согласовать, не дублировать | много | после альфы |
| Cast, Quick Share, Hotspot, A11y | плитки | нет (A11y — отдельный значок панели; Nearby в ветке другого агента) | Согласовать с веткой Nearby | средне | после альфы |
| Экран блокировки | карточка пользователя 96 dp, поле пароля, полка внизу | `lockscreen.js`: огромные часы, волны, карточки (по мотивам Serpantinum) | Решение по дизайну: опция «в стиле Chrome OS» | много | после альфы |

---

## 4. Источники

**Исходники Chromium (`main`, M160; файлы читались `?format=TEXT`)**
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/chrome/VERSION
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/tray/tray_constants.h
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/unified/ (feature_tile.cc, feature_tiles_container_view.cc, quick_settings_view.cc, quick_settings_footer.cc, quick_settings_header.cc, quick_settings_slider.cc, unified_slider_view.cc, power_button.cc, date_tray.cc, unified_system_tray.cc, unified_system_tray_controller.cc, unified_system_tray_bubble.cc, unified_slider_bubble_controller.cc, notification_icons_controller.cc, notification_counter_view.cc, glanceable_tray_bubble.cc, glanceable_tray_bubble_view.cc)
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/notification_center/ (message_center_constants.h, notification_center_bubble.cc, notification_center_tray.cc, stacked_notification_bar.cc, ash_message_popup_collection.cc, views/)
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/time/ (time_view.cc, calendar_utils.h, calendar_view.cc, calendar_up_next_view.cc)
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/focus_mode/ (focus_mode_util.h, focus_mode_controller.cc, focus_mode_detailed_view.cc, focus_mode_tray.cc)
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/status_area_widget.cc, status_area_widget_delegate.cc, tray/tray_background_view.cc, tray/tray_bubble_view.cc, shelf/shelf_config.cc
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/system/privacy/privacy_indicators_tray_item_view.cc, video_conference/video_conference_tray.cc, media/quick_settings_media_view.cc, brightness/, audio/
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/login/ui/login_user_view.cc
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ui/chromeos/styles/ (cros_sys_colors.json5, cros_ref_colors.json5, cros_typography.json5)
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ui/message_center/public/cpp/message_center_constants.h
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/style/style_util.h (`kBackgroundBlurSigma` = 30)
- https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/constants/ash_features.cc

**GNOME Shell (для сравнения)**
- https://gitlab.gnome.org/GNOME/gnome-shell/-/raw/gnome-49/js/ui/panel.js, js/ui/status/system.js, js/ui/status/doNotDisturb.js (в gnome-48 файла нет — DND там в списке сообщений меню даты), js/ui/dateMenu.js, js/ui/calendar.js

**Справка и статьи**
- ChromeOS release notes (стабильная 156): https://support.google.com/chrome/a/answer/7679408
- ChromeOS 150: https://chromeunboxed.com/chromeos-150-rolls-out-with-gemini-in-class-tools-local-pin-support-and-more/
- ChromeOS 149: https://chromeunboxed.com/chromeos-149-is-rolling-out-with-new-features-and-a-massive-security-patch/
- ChromeOS 156: https://chromeunboxed.com/chromeos-156-is-rolling-out-with-rambler-like-voice-typing-and-video-summaries/
- Нумерация версий: https://chromeunboxed.com/chromeos-releases-will-soon-skip-odd-numbers-to-keep-up-with-chrome-updates/
- ChromeOS 117, Material You QS: https://9to5google.com/2023/09/27/chromeos-117-material-you/
- Focus mode: https://support.google.com/chromebook/answer/15642977
- Classroom/календарь: https://support.google.com/chrome/a/answer/15210733
- Несколько календарей (M125): https://chromeunboxed.com/chromeos-125-enables-multiple-calendars-in-quick-settings/
- Googlebook (Wikipedia): https://en.wikipedia.org/wiki/Googlebook ; Aluminium OS: https://en.wikipedia.org/wiki/Aluminium_OS
- Googlebook hands-on: https://9to5google.com/2026/09/21/googlebook-os-hands-on/
- Поддержка ChromeOS до 2034: https://chromeunboxed.com/google-re-confirms-chromeos-will-get-regular-updates-through-mid-2034/
- Верхняя полоса Googlebook: https://chromeunboxed.com/googlebook-os-top-bar-needs-to-move-to-the-bottom-of-the-screen-for-desktop-mode/

**Не подтверждено / отброшено**
- Material 3 Expressive для оболочки ChromeOS: поиск ничего не дал, в `ash_features.cc` и `chromeos_features.cc` слов Expressive/GM3-для-QS нет. Это не доказательство отсутствия.
- Статья Chrome Geek (9.02.2026) про «Material You Settings и Tasks в QS» по ссылке ведёт на материал 2023 года, я её не использую.
- Порядок «время/сеть/батарея» внутри системной пилюли и полная раскладка окружения Googlebook: [?].
