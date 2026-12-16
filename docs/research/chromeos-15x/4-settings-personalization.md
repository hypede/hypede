# «Настройки», персонализация, вход и блокировка: ChromeOS 15x и HypeDE

Дата исследования: 24 ноября 2026. Метки: **[П]** — подтверждено источником (URL в разделе 4), **[Д]** — моё допущение или вывод. Исходники Chromium читались с `chromium.googlesource.com/.../refs/heads/main`, то есть это текущая ветка main, а не ровно стабильная ветка. Она может быть чуть впереди стабильной (сейчас стабильна ChromeOS 158).

## 1. Краткий итог: главные расхождения

0. **Что такое «ChromeOS 15x» на 24.11.2026.** ChromeOS 158 вышла 19.11.2026, 156 — 23.10, 152 — 9.09, 151 — 14.08 [П]. Номера растут на 2 каждые 4 недели с версии 154 [П]. Интерфейс ChromeOS в 150–158 почти не менялся: описаны только PWA, безопасность, enterprise, «Talk to Type» и инвертированный цвет курсора [П]. Базой остаётся дизайн Material You («Jelly»), который появился в 117 и в 124 (апрель 2024) дошёл до «Настроек» [П]. Отдельно с 4.10.2026 продаётся **Googlebook OS** (бывший «Aluminium») на Android-стеке. Её «Настройки» «идентичны Pixel», а быстрые настройки и уведомления стоят в правом верхнем углу [П]. ChromeOS при этом поддерживается до середины 2034 [П]. **Ориентир для HypeDE — ChromeOS, а не Googlebook.** Из Googlebook стоит взять разве что виджеты на рабочем столе, они в HypeDE уже есть.
1. **Боковое меню.** В ChromeOS пункт высотой 60 px, скругление 16, подпись под названием, выбранный пункт залит `primary`, значки невыбранных окрашены `primary` [П]. В HypeDE высота 44–52, скругление 12, значки серые.
2. **Раздел персонализации.** В «Настройках» ChromeOS это одна строка-ссылка на отдельное приложение «Wallpaper & style» [П]. В HypeDE это свалка из 15 блоков: темы, магазин, обои, остров, виджеты, шрифты, окна. Нет сетки ChromeOS «аватар + обои + тема + заставка».
3. **Тема «Авто».** В ChromeOS и на экране первого запуска три варианта: светлая, тёмная, авто (закат–рассвет) [П]. В HypeDE `ThemePicker.qml` и тур знают только светлую и тёмную. Авто спрятано в другом разделе.
4. **Цвет.** В ChromeOS схемы Tonal Spot, Neutral, Expressive, Vibrant из обоев плюс четыре статичных цвета [П]. В HypeDE 9 акцентов GNOME и любой цвет, а тона считаются простым смешиванием в `Theme.qml`, без палитры Material.
5. **Заставка (Screen saver).** В ChromeOS есть, в HypeDE нет совсем.
6. **Экран блокировки.** В ChromeOS обои размыты с σ=30, по центру аватар 96 dp, имя и поле пароля, время стоит в полке снизу, больших часов нет [П/Д]. В HypeDE большие часы, цветные волны и карточки заряда и процессора. Это красиво, но на ChromeOS не похоже.
7. **Экран входа.** Это обычный GDM без оформления. Нет кнопок «Выключить / Гость / Добавить человека» в стиле ChromeOS.
8. **Специальные возможности.** В ChromeOS пять подстраниц и около 40 настроек [П]. В HypeDE две карточки и 11 переключателей. Нет цвета курсора, подсветки, автоклика, цветокоррекции и других.
9. **Ширина страницы и заголовки карточек.** В ChromeOS страница шириной 640–958 px, заголовок карточки стоит над карточкой, 13 px, цвет `primary` [П]. В HypeDE фиксированно 720 px, заголовок внутри карточки, 15 px.
10. **Первый запуск.** В ChromeOS есть экран «Выбор темы» с тремя карточками-иллюстрациями, по умолчанию выбрано «Авто» [П]. В HypeDE экран «Make it yours» с одной кнопкой «Dark style».

## 2. Как устроено в ChromeOS 15x

### 2.1. Приложение «Настройки» (OS Settings)

**Состав и порядок меню** (`os_settings_menu.ts`, пункты фильтруются по доступности) [П]: Network, Bluetooth, Connected devices, Accounts, Kerberos (редко), **Device**, **Personalization** (в интерфейсе «Wallpaper & style»), **Privacy and security**, Apps, **Accessibility**, **System preferences**, **About ChromeOS**. «Wallpaper & style» и «System preferences» появились в редизайне 124 (апрель 2024). В «System preferences» перенесли поиск и помощника, хранилище, питание и бывшее «Дополнительно» [П, 9to5Google]. «Экран блокировки» не отдельный раздел, а подстраница Privacy and security (`r.LOCK_SCREEN`, родитель `OS_PRIVACY`) [П]. Настроек полки там нет: автоскрытие и положение полки меняются в её контекстном меню [П, `shelf_context_menu_model.cc`].

**Пункт меню** (`menu_item.html`) [П]:
- высота 60 px, скругление 16 px, отступы по бокам 12 px, пункты через 8 px;
- название шрифтом `button_1` (14 px / 500), подпись `body_2` (13 px) цветом `on_surface_variant`, одна строка с многоточием;
- невыбранный: значок цвета `primary`, наведение `hover_on_subtle`;
- выбранный: фон `primary`, текст и значок `on_primary`;
- фокус: рамка `focus_ring`.

Подписи динамические: у Wi-Fi это состояние сети, у Bluetooth «Вкл/Выкл», у Accounts число аккаунтов. Ширину меню (`--settings-menu-width`) **найти не удалось**. Известно только, что при ширине окна меньше 980 px меню превращается в выдвижную панель (drawer) [П].

**Страница** (`os_settings_main.html`, `settings_card.html`, `os_settings_subpage.html`) [П]:
- контейнер шириной от 640 до 958 px, внутри отступ 16 px;
- карточка: скругление **16 px**, без рамки, фон `app_base` в светлой теме и `surface1` в тёмной, между карточками 16 px;
- заголовок карточки стоит **над** карточкой, шрифт `button_2` (13 px / 500), цвет `primary`, отступ 8 px;
- подстраница: стрелка «назад», заголовок `button_1` цвета `primary`, строки внутри одной карточки.

**Панель и поиск** [П]:
- заголовок «Settings» шрифтом `title_1` (16/500) цвета `primary`;
- поле поиска по центру, фон `input_field_on_shaded`, в фокусе поднимается тенью;
- результаты выпадают **под полем** (радиус 20 px, тень), а не заменяют страницу.

**Цвета**: токены `cros.sys.*` построены по тонам Material 3: `primary` = `primary40` в светлой и `primary80` в тёмной теме, `surface1` = `primary` 5% поверх `neutral99` или `neutral10` [П, `cros_sys_colors.json5`].

**Типографика** (`cros_gm3_typography.json5`) [П]. Шрифты: Google Sans для заголовков, Google Sans Text для текста, запасные Roboto и sans-serif. Размеры и высоты строки:

| Токен | Шрифт | Размер / строка |
|---|---|---|
| display_0 | Google Sans Medium | 52/60 |
| display_1 | Google Sans Medium | 44/52 |
| display_2 | Google Sans Medium | 36/44 |
| display_3 | Google Sans Medium | 32/40 |
| display_4 | Google Sans Medium | 28/36 |
| display_5 | Google Sans Medium | 24/32 |
| display_6 | Google Sans Medium | 22/28 |
| display_7 | Google Sans Medium | 18/24 |
| title_1 | Google Sans Text Medium | 16/24 |
| headline_1 | Google Sans Text Medium | 15/22 |
| button_1 | Google Sans Text Medium | 14/20 |
| button_2 | Google Sans Text Medium | 13/20 |
| body_0 | Google Sans Text Regular | 16/24 |
| body_1 | Google Sans Text Regular | 14/20 |
| body_2 | Google Sans Text Regular | 13/20 |
| annotation_1 | Google Sans Text Regular | 12/18 |

Google Sans проприетарен. **Google Sans Flex** выложен в Google Fonts под OFL в ноябре 2025 [П]. Он основа «Rounded»-варианта Material 3 Expressive, но в нём пока нет китайских иероглифов. Что он в 15x стал системным шрифтом ChromeOS, я не нашёл. Для Googlebook это не проверялось тоже.

**Material 3 Expressive.** Для ChromeOS в источниках нет ничего: Expressive отмечен для Android 16, Chrome на Android (карточки в «Настройках», Chrome 146) и Googlebook [П]. Для ChromeOS 15x — **не найдено**.

### 2.2. Персонализация («Wallpaper & style»)

Правый клик по рабочему столу → «Set wallpaper & style». Сетка страницы: колонки `1fr 24px minmax(500px,1020px) 24px 1fr`, ряды `132px auto 1fr auto 24px`; сверху **превью пользователя** (аватар), под ним баннер «Time of day», затем два столбца (минимум 318 px, зазор 20): **превью обоев + тема** и **превью заставки**, ниже подсветка клавиатуры (если есть) [П, `personalization_main_element.html`].

- **Обои.** Источники: Radiance (светлые и тёмные), My Images, Google Photos, Daily refresh, **Time of day / Dawn to Dark** (только Chromebook Plus), **Create with AI** (только Plus; «Inspire me» и «Create», до 4 картинок за раз) [П, справка Google]. Общей настройки «обои экрана блокировки» нет: обои блокировки те же, размытые [П/Д].
- **Тема** (`personalization_theme_element.html`) [П]: три кнопки Light / Dark / Auto в ряд, высота 60 px, фон `tab_slider_track`. Auto = «закат–рассвет» (`kDarkModeScheduleType == kSunsetToSunrise`).
- **Dynamic color** (`dynamic_color_element.html`) [П]: заголовок и переключатель, под ними **4 плитки** в ряд (зазор 12 px). Плитка 76 px высотой, радиус 16 px, фон `app_base_shaded`, значок 48 px из трёх цветов, выбранная помечена галочкой 20 px. Схемы: `kStatic`, `kTonalSpot`, `kNeutral`, `kExpressive`, `kVibrant` [П, `color_scheme.mojom`]. Статичных цветов четыре: Google Blue `#4285F4`, светло-розовый `#FFD6D6`, тёмно-зелёный `#485045`, светло-фиолетовый `#CBBFFF` [П]. На странице показаны плитки производных схем от цвета обоев; точный состав четырёх плиток не выяснен.
- **Заставка (ambient)** [П]: переключатель; темы Slideshow, Feel the breeze, Float on by (+ видео в enum `kVideo`); источники Google Photos, Art gallery; длительность при зарядке 5 / 10 / 30 / 60 минут / «Forever» (по умолчанию).
- **Аватар**: картинка пользователя в блоке `user-preview` сверху; выбор есть из камеры, галереи и Google-аккаунта [Д по структуре `user/`].

### 2.3. Вход и блокировка (`ash/login/ui`, `ash/shelf/login_shelf_view.cc`)

Числа из исходников [П]:
- **Аватар**: 96 dp (крупный стиль), 74 (малый), 60 (очень малый). Ширина блока пользователя 306 / 304 / 282. Верхний отступ от блока до аватара 24. Минимальная высота блока 346.
- **Поле пароля**: ряд шириной 204 px + кнопка «отправить» 32 px (с рамкой фокуса 3 px), значки 20 px, радиус «Jelly» 8 dp. Пароль скрыт глифами (шаг 6), пароль очищается через 30 с, показанный пароль скрывается через 5 с. Расстояние аватар → пароль 24, → PIN 32.
- **PIN**: цифровая панель, кнопка 64×60 с кругом 48, радиус круга при нажатии 24; поле PIN максимум 280 px, ячейка 24 + зазор 8, автоотправка от 6 до 12 цифр. Расстояние от панели до низа блока 50.
- **Размытие обоев** на входе и блокировке: σ = **30** (`kLockLoginBlur`), так же в OOBE.
- **Кнопки полки на входе**: Shut down, Sign out (при блокировке), Browse as guest, Add person, Cancel; корпоративные (Enrollment, OS install) скрыты. Выключение при блокировке есть тоже.
- **Время и сеть** — в статус-области полки, больших часов на экране нет [Д, по устройству ash; в login_ui часов нет].
- **Медиа** (`lock_screen_media_view`): карточка с обложкой, закрывается кнопкой 20×20. **Уведомления** на блокировке — настройка в «Apps → Notifications» [Д].
- **Анимации**: смена пользователя 300 мс, полупрозрачный пользователь (0,63) исчезает за 180 мс. Отдельных «волн» или приветствия при входе в ChromeOS нет, пользователь сразу видит рабочий стол [Д].
- **Подстраница «Lock screen and sign-in»** [П]: «Show lock screen when waking from sleep», выбор PIN или пароль, автоотправка PIN, отпечатки, восстановление.
- **150**: локальные PIN и пароль для managed-устройств [П].

### 2.4. Первый запуск (OOBE)

Экраны в `chrome/browser/resources/chromeos/login/screens`: welcome, network, update, gaia_signin, consolidated_consent, sync_consent, **theme_selection**, gesture_navigation, display_size, touchpad_scroll, multidevice_setup, drive_pinning, marketing_opt_in, perks_discovery, ai_intro, gemini_intro, choobe (выбор шагов), quick_start (перенос с телефона) [П]. **Экран темы**: заголовок, три карточки `cr-card-radio-button` (Light, Dark, Auto) с иллюстрациями 1x/2x, подпись и описание, по умолчанию выбрано `auto`; кнопки «Назад» и «Далее» (`oobe-adaptive-dialog`) [П]. Размеры диалога и радиусы не снимал.

### 2.5. Специальные возможности

Устройство страницы [П, `os_a11y_page`]. Сверху «Accessibility»: метки изображений, «Показывать настройки в меню», затем пять ссылок:
1. **Text-to-speech**: ChromeVox, Select-to-speak, голоса.
2. **Display and magnification**: цветокоррекция (тип дефицита зрения + сила), высокий контраст, лупа (режимы следования: continuous / centered / edge, следование за фокусом, масштаб), закреплённая лупа (docked), снижение анимаций, «всегда показывать полосы прокрутки».
3. **Keyboard and text input**: экранная клавиатура, **Dictation** (+ язык), Switch Access, залипание, подсветка фокуса, подсветка каретки, caret browsing, **медленные клавиши**, **клавиши против дребезга** (+ задержки).
4. **Cursor and touchpad**: крупный курсор (ползунок **25–128 dip**, по умолчанию 64), цвет курсора (чёрный, красный `#d93025`, жёлтый `#f29900`, зелёный `#1e8e3e`, голубой `#03b6be`, синий `#1a73e8`, пурпурный `#c61ad9`, розовый `#f50057`, **инвертированный**), подсветка курсора, **shake to locate**, автоклик (задержка, порог движения, возврат к левому клику), **Mouse keys**, **Face control (FaceGaze)**, отключение тачпада.
5. **Audio and captions**: титры, Live Caption, Live Translate.

Face control и Mouse/Bounce/Slow keys в Google анонсировали в июне 2025 [П]. Инвертированный курсор в 149/150 [П, Chrome Unboxed].

## 3. Сравнение с HypeDE

Шкала: объём — мало / средне / много; приоритет — **О**бязательно, **Ж**елательно, **П**осле альфы.

| Элемент | ChromeOS | HypeDE (файл) | Что сделать | Объём | Приор. |
|---|---|---|---|---|---|
| Пункт бокового меню | 60 px, радиус 16, подпись 13 px, значок `primary` | отличается: 44–52 px, радиус 12, значок серый (`NavItem.qml`) | высота 60, радиус 16, значок цвета акцента, подпись 13 px; подсветку в `Main.qml` — радиус 16 | мало | **О** |
| Порядок разделов | Network, Bluetooth, Devices, Accounts, Device, Wallpaper & style, Privacy, Apps, Accessibility, System prefs, About | отличается: добавлены «Полка и лаунчер», «Экран блокировки», «ИИ-помощник» (`Catalog.qml` `pages`) | экран блокировки перенести подстраницей в «Безопасность и конфиденциальность»; полку оставить (у ChromeOS её нет), но после «Персонализации» | мало | Ж |
| Карточка страницы | радиус 16, заголовок над карточкой, 13 px, цвет `primary` | отличается: радиус 16 ✓, заголовок внутри, 15 px (`Card.qml`) | вынести заголовок над карточку, 13 px/500, отступ 8 | мало | Ж |
| Ширина страницы | 640–958 px | отличается: фиксированно 720 (`Theme.contentWidth`) | `min(958, width-32)`, нижняя граница 640 | мало | Ж |
| Тёмная тема страницы | карточки `surface1` на общем фоне | отличается: ещё большая «подложка» pane в стиле FydeOS (`Theme.pane`, `Main.qml`) | убрать pane или сделать по умолчанию без неё | мало | П |
| Панель и поиск | заголовок 16 px `primary`, поиск по центру, результаты выпадают под полем | отличается: заголовок 20 px (`TitleBar.qml`), результаты — страница-список (`SearchResults.qml`) | заголовок 16/500; выпадающий список с цепочкой «Раздел › Страница» — позже | средне | П |
| Узкое окно | меньше 980 px меню в drawer | отличается: меню сжимается до 232 px и остаётся (`Main.qml`) | drawer при ширине меньше 980 | средне | П |
| Карточка «Support Me!» под меню | нет | есть (`SupportCard.qml`) | убрать из бокового меню, перенести в «О системе» | мало | Ж |
| Шрифт интерфейса | Google Sans (+Text), Roboto запасной | есть, но отличается: `main.cpp` берёт Google Sans, иначе Roboto; в схеме `Roboto 11`, в зависимостях `ttf-roboto` | оставить; **Google Sans Flex** (OFL) положить в пакет как «похожий на Google Sans» вариант | мало | П |
| Размеры текста | 13/14/16 px, строка 20/24 | близко: 14 px строки, 12 px подписи, заголовок 15 | подписи 13, заголовок карточки 13/500 | мало | Ж |
| Раздел «Персонализация» | тонкая ссылка на приложение «Wallpaper & style» | отличается: 15 блоков в одной странице | первыми поставить: аватар, обои, тема, цвет, заставка; остальное (остров, виджеты, шрифты, окна) вынести в подраздел «Рабочий стол» | средне | **О** |
| Тема «Авто» | три кнопки Light / Dark / Auto 60 px | отличается: две карточки 180×104 (`ThemePicker.qml`), авто — отдельный `adaptive-dark-style` | третья карточка «Авто», запись в `adaptive-dark-style` | мало | **О** |
| Схемы цвета (Tonal/Neutral/Vibrant/Expressive) | 4 плитки по 76 px + переключатель | нет: 9 акцентов GNOME + любой цвет, тона — линейное смешивание (`AccentPicker.qml`, `Theme.qml`) | порт `material-color-utilities` (HCT), 4 плитки, цвет из обоев; результат в `accent-custom` | много | П |
| Статичные цвета | 4 фикс. цвета | есть частично: 9 акцентов | добавить `#4285F4` как цвет по умолчанию «Chromebook» (тема `chromebook.json` — `#0b57d0`) | мало | Ж |
| Обои: коллекции | Radiance, Time of day, Google Photos, My images, Daily refresh | есть, но отличается: плоская сетка 39 обоев (`WallpaperGrid.qml`), «Мои» ✓, адаптивные по времени и погоде ✓ (`adaptive.js`), живые ✓ | заголовки коллекций; «Daily refresh» (раз в сутки случайные); адаптивные переименовать в «Время суток» | средне | Ж |
| Обои от ИИ | Create with AI (только Plus) | нет (есть локальный ИИ, но не генерация картинок) | не делать в альфе | много | П |
| Google Photos | да | нет | нет API без аккаунта | много | П |
| Заставка | ambient: 3 темы, альбомы, 5/10/30/60/∞ | нет | сначала простая: слайд-шоу своих обоев при бездействии и зарядке; позже темы | много | П |
| Аватар | превью в верхней строке, выбор камера и картинки | нет в «Персонализации», есть в KCM «Пользователи» (`Catalog.qml` ~707) | строка с аватаром сверху и запись `AccountsService IconFile` | средне | Ж |
| Экран блокировки | σ 30, аватар 96, имя, поле пароля, время в полке, кнопка выключения | отличается: большие часы, волны, карточки заряда; аватар и поле пароля от GNOME (`lockscreen.js`, CSS `hypede-lock-dialog`); поле — «пилюля» (999) вместо радиуса 8; размытие по умолчанию 60 % | вариант «Chrome OS»: аватар 96, имя, поле 204+32 px, время и дата в полке, кнопка «Выключить» (уже есть в `shelf.js`) и выбрать по умолчанию; часы/волны оставить как стиль «HypeDE» | средне | **О** |
| PIN при входе | PIN-панель 64×60, автоотправка 6–12 | нет: пароль через PAM (`hypede-auth`) | PIN — после альфы | много | П |
| Медиа и уведомления на блокировке | карточка медиа, уведомления | есть: родные GNOME, переключатель в «Экран блокировки» | оформить карточку медиа под 16 px | мало | П |
| Экран входа | пользователи, кнопки «Выключить / Гость / Добавить» | нет: обычный GDM без оформления | тема GDM (обои, размытие) — через gresource, хрупко; кнопки не получатся | много | П |
| Анимации входа | без приветствия, смена пользователя 300 мс | отличается: приветствие с волнами и печатью текста (`greeting.js`, ключ `greeting`) | включить по умолчанию «только первый раз» и сократить | мало | Ж |
| Первый запуск | Выбор темы Light/Dark/Auto с иллюстрациями, по умолчанию Auto | отличается: тур 720×640, одна кнопка «Dark style» (`apps/welcome/app.py` ~137) | страница с тремя карточками и ключом `adaptive-dark-style`; добавить выбор акцента и обоев | средне | **О** |
| Окна OOBE | Диалог `oobe-adaptive-dialog`, кнопки «Назад/Далее» | близко: pill-кнопки, но без иллюстраций | пересобрать шапку: значок 32, заголовок, подзаголовок | средне | Ж |
| Курсор | размер 25–128, цвет 9 вариантов, подсветка | отличается: 5 размеров (`Catalog.qml` ~270), цвета нет | ползунок + цвет через gsettings курсора невозможен напрямую; нужна тема курсора, перекрашенная скриптом, или шейдер в оболочке | средне | Ж |
| Встряхнуть, чтобы найти | `shake_to_locate_enabled` | есть, но отличается: на странице «Устройство» (`shake.js`, ключ `shake-to-find`) | показать ту же строку и в «Специальных возможностях» | мало | Ж |
| Лупа | continuous/centered/edge, docked | есть: переключатель GNOME `screen-magnifier-enabled` | подстраница с режимами GNOME (`mag-factor`, `mouse-tracking`) | мало | Ж |
| Цветокоррекция, режимы цвета | тип + сила | нет | шейдер в оболочке; в GNOME нет готового ключа [Д] | много | П |
| Читалка, голос, титры | ChromeVox, Select-to-speak, Dictation, captions | есть частично: Orca | Select-to-speak и Dictation — после альфы | много | П |
| Face control | FaceGaze | нет | нужна камера + ML | много | П |
| Клавиши: залипание, дребезг, медленные, Mouse keys | все четыре | есть частично: залипание и дребезг | добавить `slowkeys-enable`, `mousekeys-enable` (ключи `org.gnome.desktop.a11y.keyboard`) | мало | Ж |
| Автоклик | да | нет | `org.gnome.desktop.a11y.mouse` `dwell-click-enabled` | мало | Ж |
| Структура страницы | 5 подстраниц с подписями | отличается: 2 карточки (`Catalog.qml` ~642) | разбить на 5 подстраниц, как в ChromeOS | средне | Ж |

## 4. Источники

**Официальные и справка**
- Google Chromebook «What's new», июнь 2025: https://www.google.com/chromebook/whatsnew/
- Обои и заставка: https://support.google.com/chromebook/answer/1251809?hl=en
- Обои от ИИ: https://support.google.com/chromebook/answer/16356051?hl=en

**Исходники Chromium** (`chromium.googlesource.com/chromium/src/+/refs/heads/main/…`, суффикс `?format=TEXT`)
- `chrome/browser/resources/ash/settings/`: `os_settings_menu/menu_item.html`, `os_settings_menu/os_settings_menu.ts`, `os_settings_main/os_settings_main.html`, `os_settings_page/settings_card.html`, `os_settings_page/os_settings_subpage.html`, `os_settings_ui/os_settings_ui.html`, `os_settings_ui/toolbar.html`, `os_settings_search_box/os_settings_search_box.html`, `os_settings_routes.ts`, `os_a11y_page/*`, `os_people_page/lock_screen_subpage.html`
- `ash/webui/personalization_app/mojom/personalization_app.mojom`, `ash/webui/personalization_app/resources/js/personalization_main_element.html`, `…/theme/personalization_theme_element.html`, `…/theme/dynamic_color_element.html`
- `ash/style/mojom/color_scheme.mojom`
- `ash/login/ui/` (`login_user_view.cc`, `login_password_view.cc`, `login_pin_view.cc`, `login_pin_input_view.cc`, `login_auth_user_view.cc`, `lock_contents_view_constants.h`, `login_constants.h`)
- `ash/shelf/login_shelf_view.cc`, `ash/shelf/shelf_context_menu_model.cc`
- `ash/wallpaper/wallpaper_constants.h`
- `ui/chromeos/styles/cros_gm3_typography.json5`, `cros_sys_colors.json5`
- `chrome/browser/resources/chromeos/login/screens/` (`common/theme_selection.html`, `.ts`), `chrome/browser/ash/login/wizard_controller.cc`, `…/screens/theme_selection_screen.cc`
- `ash/constants/ash_constants.h` (размеры крупного курсора)

**Новости и обзоры**
- 9to5Google, редизайн «Настроек» (ChromeOS 124): https://9to5google.com/2024/04/03/chromeos-material-you-settings-redesign/
- 9to5Google, Chrome Android M3 Expressive «Настройки» (не ChromeOS): https://9to5google.com/2026/04/02/chrome-material-3-expressive-settings/
- Chrome Unboxed, ChromeOS 150: https://chromeunboxed.com/chromeos-150-rolls-out-with-gemini-in-class-tools-local-pin-support-and-more/
- Chrome Unboxed, ChromeOS 151: https://chromeunboxed.com/chromeos-151-rolls-out-with-new-features-and-security-updates/
- Chrome Unboxed, ChromeOS 152: https://chromeunboxed.com/chromeos-152-is-rolling-out-now-bringing-automatic-pwa-link-capture-and-key-security-tweaks/
- Chrome Unboxed, ChromeOS 156: https://chromeunboxed.com/chromeos-156-is-rolling-out-with-rambler-like-voice-typing-and-video-summaries/
- Chrome Unboxed, ChromeOS 158: https://chromeunboxed.com/chromeos-158-has-arrived-and-is-rolling-out-now-to-most-chromebooks/
- Chrome Unboxed, поддержка ChromeOS до середины 2034 и Googlebook OS: https://chromeunboxed.com/google-re-confirms-chromeos-will-get-regular-updates-through-mid-2034/
- Chrome Unboxed, Googlebook через месяц: https://chromeunboxed.com/my-brutally-honest-thoughts-on-googlebook-after-one-month-video/
- Chrome Unboxed, лента ChromeOS (даты выпусков): https://chromeunboxed.com/chrome-os/
- Chrome Unboxed, ChromeOS 149 (инвертированный курсор): https://chromeunboxed.com/chromeos-149-is-rolling-out-with-new-features-and-a-massive-security-patch/
- 9to5Google, Googlebook OS hands-on: https://9to5google.com/2026/09/21/googlebook-os-hands-on/
- 9to5Google, запуск Googlebook: https://9to5google.com/2026/09/21/googlebook-launch/
- Google Sans Flex под OFL: https://9to5google.com/2025/11/18/google-sans-flex-font-available/
- 9to5Google о ChromeOS 117 Material You (динамический цвет): https://9to5google.com/2023/09/27/chromeos-117-material-you/

**Не удалось найти / не проверено**
- Ширина бокового меню (`--settings-menu-width`) и числа OOBE-диалога.
- Точные цвета/состав четырёх плиток Dynamic color, радиус карточек OOBE.
- Подтверждение, что в ChromeOS 15x где-то применён Material 3 Expressive.
- Выпуски 153, 154, 155, 157: отдельных статей нет.
- Как ChromeOS показывает время на экране блокировки: опирался на устройство `ash`, скриншот не снимал.
