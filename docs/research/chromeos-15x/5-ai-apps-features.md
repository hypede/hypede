# ChromeOS 15x: ИИ, свои программы и «фирменные» функции — сравнение с HypeDE

Дата исследования: 24 ноября 2026. Репозитории не менялись.
Пометки: **[подтв.]** — прочитано в источнике (URL в разделе 4), **[предп.]** — моё предположение или знание вне прочитанных страниц.

## 1. Краткий итог

Главное наблюдение: в ChromeOS 15x почти нет новых «видимых» функций. Выпуски 140–152 в основном обслуживающие (Chrome Unboxed о 140, 142, 146, 151; официальная страница заметок о 156: «только безопасность и исправления»). Ощущение «актуальной ChromeOS» создают функции, выпущенные в 2024–2026 годах: Gemini на полке и в Chrome, Quick Insert, Help me read, Select to search / Text capture, Focus, Recorder. Их и стоит повторять. Отдельно: с 4 октября 2026 продаются «Googlebook» (Android-ОС, преемник Chromebook). Ожидания пользователей от «новой ChromeOS» теперь задаёт он: Magic Pointer, Rambler, виджеты.

Что даст HypeDE больше всего «ChromeOS-ности» к альфе:

| # | Функция | Объём | Приоритет |
|---|---|---|---|
| 1 | Кнопка Gemini/помощника на полке и в трее (плавающая панель поверх окон) | мало | **обязательно** |
| 2 | Quick Insert (Super+F): эмодзи, буфер, ссылки, калькулятор/единицы/дата, «Help me write» | средне | **обязательно** (урезанная версия) |
| 3 | «Поиск по экрану» (Lens) + Text capture: область экрана → tesseract → «копировать / спросить помощника / искать» | средне | **обязательно** для OCR, Lens-поиск — желательно |
| 4 | Help me read: «Кратко / Проще / Перевести» над выделением, а не только «Объясни» | мало | желательно |
| 5 | Focus в быстрых настройках: таймер, цель, звуки, «Не беспокоить» (поверх уже имеющихся режимов) | средне | желательно |
| 6 | Выбор моделей локального ИИ получше (Gemma 3 4B и т. п.) и режим «диктовка» (whisper.cpp) | средне | желательно |
| 7 | Приложения по умолчанию: Snapshot, Loupe, Papers как Camera/Gallery/Media App | мало | желательно |
| 8 | Phone Hub / Quick Share через GSConnect или LocalSend | много | после альфы |
| 9 | Recorder с расшифровкой, Live captions, Smart grouping, Google Drive с офлайном, Android-приложения | много | после альфы |

## 2. Как устроено в ChromeOS 15x

### 2.1. ИИ

**Gemini.**
- С ChromeOS 134 «ассистентные» сценарии Chromebook идут через Gemini, Assistant уходит; Gemini — это PWA и значок на полке [подтв., Android Central, 9to5Google 2025-03-18]. В октябре 2024 Google писал, что чат Gemini закрепляется на полке на каждом Chromebook (на не-Plus — тоже) [подтв., блог Google Oct 2024].
- «Gemini in Chrome» (страница, вкладки, Gemini Live) пришёл на Chromebook Plus в ChromeOS 144 (27 января 2026, сначала США) [подтв., Chrome Unboxed, 9to5Google 2026-02-08].
- В M148 (июнь 2026) в системном трее, рядом с Phone Hub и Tote, появилась постоянная кнопка Gemini. Она открывает панель в отдельном окне поверх остальных, даже при свёрнутом Chrome или внутри PWA [подтв., Chrome Unboxed 2026-06-10].
- ChromeOS 156 (23 октября 2026): «Talk to Type» — Gemini-диктовка в любое текстовое поле (убирает слова-паразиты и поправки на ходу, поэтапная выдача по аккаунтам); понимание аудио/видео из вкладки на Plus; квизы по страницам, PDF и видео; загрузка файлов; «агентные» входы (Gemini Spark) с биометрией. Обработка в облаке — прямо не сказано [подтв., Chrome Unboxed, gHacks].
- Выделенной «кнопки Gemini» на клавиатуре я не нашёл. Есть клавиша Quick Insert (на Galaxy Chromebook Plus), у остальных — Launcher+F [подтв., 9to5Google 2024-10-01].
- Оговорка: многое выше — только Chromebook Plus и США/англоязычные регионы.

**Quick Insert.**
- Меню открывается без фокуса в поле. Содержимое [подтв., 9to5Google 2024-10-01 и блог Google]:
  - поиск ИИ («Help me write», позже — генерация картинок);
  - эмодзи (отдельный верхний ряд) и GIF;
  - недавно открытые сайты (вставка ссылок);
  - поиск по Google Drive;
  - даты, конвертер единиц, простой калькулятор.
- В исходниках Chromium `ash/quick_insert/` есть провайдер истории буфера, вставка медиа, смена регистра [подтв., chromium.googlesource.com]. Какие части работают на устройстве, не сказано; облачный — только ИИ-поиск [предп.].
- На Googlebook клавиша Quick Insert «как суперпамять буфера» плюс Rambler [подтв., Computerworld].

**Help me read / Mahi.**
- Правый клик на странице → «Summarize» в карточке; выделение более 100 символов → «Simplify»; поле «Ask a question». Нужны Chromebook Plus, 18+, вход в Google, страница от 400 символов; языки: даны 12. Текст, содержимое и URL уходят в Google [подтв., support.google.com/chromebook/answer/16352596].
- «Mahi» — внутреннее имя в Chromium (`ash/mahi/`); исходник я не читал, связь с «Help me read» — из моих знаний [предп.].

**Select to search (Lens) и Text capture.**
- Запуск: лаунчер → значок Lens → выделить область, либо «Снимок экрана → Частичный → Search with Google». На Plus есть «More actions» [подтв., support.google.com/chromebook/answer/16353586]. Долгое нажатие клавиши лаунчера — по описанию анонса 2025 [подтв., 9to5Google 2025-06-23].
- Text capture (Plus, 18+): копировать текст, копировать с форматированием, создать контакт, Google Doc, Google Sheet, событие в Календаре. Выделенное «отправляется на серверы Google AI» — **облако, офлайн нет** [подтв., answer/16355371].

**Smart grouping.** Раскладывает вкладки и окна по задачам; в анонсе июня 2025 — эксклюзив Lenovo Chromebook Plus 14, «на устройстве» (on-device ML) [подтв., блог Google 2025-06-23]. Позже описывается как предложение собрать связанное на один виртуальный рабочий стол [подтв., вторичный источник по поиску].

**Generative wallpaper.** «Wallpaper & style» → «Create your own» (Plus, интернет) [подтв., google.com/chromebook/whatsnew]. Фоны для видеозвонков — там же.

**Live Translate / Live captions.** Переведённые субтитры для звука на устройстве, 100+ языков, Chromebook Plus [подтв., блог Google Oct 2024]. Где идёт обработка — не сказано.

**Recorder.** Появился в ChromeOS 130. Транскрипция работает на любом Chromebook, **на устройстве**, после загрузки модели (~100 МБ по одному из отчётов); метки спикеров только en-US; ИИ-резюме и название — только Plus, модель до 2 ГБ, тоже локально [подтв., support.google.com/chromebook/answer/15612685; 9to5Google 2024-10].

**Welcome Recap.** Обзор «где вы были» при входе: встречи, погода, недавние сайты; можно отключить в Настройках [подтв., блог Google Oct 2024, 9to5Google ChromeOS 129]. Доступно всем Chromebook.

**Что работает офлайн (по прочитанным источникам):** Recorder (транскрипция и резюме), Smart grouping, ИИ-правка в Gallery (всё — «on-device»). Облако: Gemini, Quick Insert (ИИ-часть), Help me read/write, Text capture, Lens, generative wallpaper.

### 2.2. Свои программы

- **Files.** Недавние, поиск, предпросмотр (Quick Look по пробелу — **[предп.]**), Drive в боковой панели; на Chromebook Plus один переключатель делает весь «Мой диск» доступным офлайн (авто-отключается при нехватке места) [подтв., support.google.com/chromebook/answer/2809731]. «Tote» на полке — до трёх последних загрузок/снимков/закреплённых файлов; закрепление через «Pin to shelf» в Files [подтв., support.google.com + блог Google].
- **Gallery / Media App.** Просмотр и правка фото, видео; PDF: заполнение форм, текстовые заметки, выделение, подпись [подтв., answer/12453461]. Lens в Gallery [подтв., answer/15424571, по заголовку]. «Magic Editor» — через Google Photos, Plus [подтв., Google Photos Help].
- **Camera.** Режимы фото, видео, «Scan» (документ в PDF/JPEG, QR) [подтв., answer/4487486].
- **Screencast / Recorder / GIF-запись.** Запись GIF с опциональной «селфи»-камерой — Plus [подтв., блог Google]. Состояние Screencast в 2026 году я не подтвердил.
- **Explore, Diagnostics.** Explore — встроенная справка и знакомство, преемник Get Help. Diagnostics — тесты батареи, ЦП, памяти, журнал для поддержки [подтв., блог Google 2020, Digital Trends]. «Print management» подтвердить не удалось.
- **Task Manager** — Search+Esc [подтв., Samsung support, Beebom].
- **Terminal (Linux).** Debian в виртуальной машине. «Baguette» (без контейнеров) — по умолчанию с M147 для новых установок; убираются UI-обновление Debian и UI-установка .deb; графическое ускорение и IME «не поддерживаются» [подтв., developers.google.com/chromeos/app-development/develop/news].
- **Steam.** Бета завершена 1 января 2026 [подтв., Chrome Unboxed, PC Gamer]. Остаётся облачный гейминг (GeForce NOW, Xbox Cloud и др.) [подтв., google.com/chromebook/chromebookplus].

### 2.3. Телефон и экосистема

- **Phone Hub:** уровень сигнала и заряд, быстрые команды (хотспот, беззвучный, найти телефон), вкладки Chrome с телефона, уведомления, последние фото, **стриминг приложений** (Pixel 4a+, Nothing Phone, часть Xiaomi, Android 13+, общая Wi-Fi или Instant Tethering); только Android; работает по Bluetooth [подтв., support.google.com/chromebook/answer/10480029].
- **Smart Lock:** разблокировка Chromebook телефоном Android (тот же аккаунт, Bluetooth, экран блокировки на телефоне) [подтв., answer/9617782].
- **Quick Share** (бывший Nearby Share) — отдельная служба. Совместимость с AirDrop началась с Pixel 10 (ноябрь 2025); про Chromebook в источниках речи нет [подтв., Chrome Unboxed, TechCrunch].
- **File sync** — офлайн-копии Drive (см. Files).
- **Android-приложения (ARCVM)** — прямых источников 2026 года я не получил [не подтв.].

### 2.4. Фокус и повседневное

- **Focus mode:** «Быстрые настройки → Focus»; таймер (с продлением), цель или задача из Google Tasks, четыре плейлиста (Nature, Ambiance, Classical, Flow), «Не беспокоить» включено по умолчанию, настройки запоминаются [подтв., support.google.com/chromebook/answer/15642977]. YouTube Music — только по подписке Premium, в анонсе 2024 «скоро»; на странице справки не упомянут [подтв., блог Google Oct 2024].
- **Glanceables:** виджеты в меню даты (Календарь, Google Tasks, Classroom); Launcher+C открывает календарь [подтв., Chrome Unboxed 2023, 9to5Google 2024, справка Classroom]. Свежих сведений за 2025–2026 не нашёл.
- **Adaptive charging** (замедление на 80%, ML-предсказание) и фиксированный лимит 80% [подтв., support.google.com/chromebook/answer/14236882]. **Battery Saver** (Energy Saver, автоматически на 20%) — старый источник 2022, статус сейчас не подтверждён. Night Light и DND как функции ChromeOS — источников не искал (в Chromebook они давние) [предп.].

### 2.5. Что нового в M140–M158 и «Aluminium»

- 140–142, 146, 148: тихие обновления; 141 — управление зарядкой/состоянием батареи [подтв., Chrome Unboxed]. 144 — Gemini in Chrome. 148 — кнопка Gemini в трее. 150 — Gemini для учебных классов, локальный PIN, IWA. 151 — автоскрытие панели закладок, проверки безопасности для Gemini. 152 — автоматический перехват ссылок в PWA. 154 — нумерация версий растёт на 2 каждые 4 недели. 155 не выходил. 156 — Talk to Type, видео-резюме. 158 (19 ноября) — функций нет [подтв., Chrome Unboxed, страница заметок Chrome Enterprise].
- **Googlebook OS (бывший «Aluminium»).** Объявлен 12 мая 2026, продажи с 4 октября (США) и 5 октября (ещё 6 стран), пять моделей от $899 до $1299, год Google AI Pro в комплекте [подтв., блог Google, Computerworld, Wikipedia]. В Википедии даты объявления расходятся (12 и 21 мая).
  - ОС на основе Android: нативные Android-приложения, рабочий стол, настраиваемые виджеты, виджет «Create My Widget», **Magic Pointer** (встряхнуть курсор — вызвать Gemini; распознавание объектов на экране локально, содержимое уходит в облако после вашего запроса), **Rambler** (диктовка Gemini), Quick Insert, полоса glowbar, Debian-терминал, Chrome с расширениями, поиск картинок в Files по содержимому; обновления 10 лет, без совместимости с Windows [подтв., Computerworld, блог Google, Android Authority].
  - ChromeOS поддерживается: корпоративная справка называет срок до 2034 [подтв., Engadget]. Часть новых Chromebook сможет перейти на Googlebook OS, подробности не объявлены [подтв., Computerworld, Android Authority].
  - Что ждут пользователи: Gemini «по умолчанию» в системе, Android-приложения «из коробки», телефон и ноутбук как одно целое, но за $899+ и без Windows-эмуляции. Это рассуждение по обзорам (PCWorld, Computerworld) [предп.].

## 3. Сравнение с HypeDE

Состояние HypeDE: **есть и совпадает** / **есть, но отличается** / **нет**. Файлы смотрел в `/home/user/devHypeDE`.

| Функция | ChromeOS | HypeDE (файл/программа) | Аналог на Linux и что сделать | Объём | Приоритет |
|---|---|---|---|---|---|
| Gemini на полке | Значок на полке; кнопка в трее, панель поверх окон (M148) | **Есть, но отличается.** `shell/.../assistant.js` ставит окно `hypede-assistant` панелью справа (440 px, `make_above`); кнопка «Спросить» только в лаунчере (`launcher.js`); отдельной кнопки на полке и в трее нет | Добавить `PanelMenu`-кнопку ассистента в трей и значок на полку; провайдер по умолчанию оставить, `gemini` уже в списке (`providers.py`) | мало | **обязательно** |
| «Спросить о выделенном» | Gemini видит страницу | **Есть, но отличается.** Super+A: только текст PRIMARY (`extras.js::_askSelection`), «Объясни это»; экран и картинки не передаются | Добавить скриншот области → файл (`--file` уже есть) | мало | желательно |
| Quick Insert | Клавиша / Launcher+F: ИИ, эмодзи, GIF, ссылки, Drive, калькулятор | **Есть, но отличается (частично).** История буфера Super+V (`extras.js`), калькулятор в лаунчере (`calculator.js`); эмодзи, ссылки, даты, единицы — нет | Одно меню (Super+F) = буфер + эмодзи (CLDR из `/usr/share/unicode`) + калькулятор/даты/единицы + «Help me write» через `hypede-assistant`. Вставка — уже есть `_paste` в `extras.js`. GIF/Drive — позже | средне | **обязательно** (без GIF/Drive) |
| Help me write / Simplify | Правый клик по тексту | **Нет** (только ручной вопрос) | Пункты «Кратко/Проще/Исправить/Перевести» над выделением (Super+A открывает мини-меню) → локальная Gemma или провайдер; `Island ai.js` уже имеет такие шаблоны | мало | желательно |
| Help me read / Mahi | Summarize страницы, Simplify | **Нет** | Для браузера нужно расширение, для приложений — через выделение; брать текст из PRIMARY. Резюме PDF — `pdftotext` → локальный ИИ (`chat.html` умеет читать файлы) | средне | после альфы |
| Select to search / Lens | Область → Google Lens | **Нет** в самом HypeDE. В Island есть выбор области и OCR (`island/.../capture.js`, tesseract) | Кнопка «Поиск по экрану» в лаунчере: область (`SelectionOverlay` из Island или `Main.screenshotUI`) → вместо Google Lens (облако) действия «Спросить помощника», «Искать в вебе» по тексту OCR [предп.] | средне | желательно |
| Text capture | Копировать текст, контакт, Doc, Календарь (облако) | **Есть, но отличается.** OCR с tesseract в Dynamic Island (`pages/tools.js`, `capture.js`) — офлайн, без действий | Вынести OCR в «Снимок экрана → Скопировать текст»; действия «в календарь» через `.ics`, «контакт» через `.vcf`, «в помощника» | средне | **обязательно** |
| Smart grouping | Группы окон/вкладок по задачам | **Нет** (рабочие столы по плану в `roadmap.md`) | Эвристика по `app_id` + заголовку; локальная модель для имён групп — после появления панели рабочих столов | много | после альфы |
| Generative wallpaper | «Create your own» | **Нет** (свои обои, живые обои `livewallpaper.js`) | Облачный генератор картинок у провайдера; локально — тяжело (Stable Diffusion) | много | после альфы |
| Live Translate / captions | Субтитры на устройстве | **Нет** | whisper.cpp потоково + оверлей; Island уже имеет `voice.js` (запись + whisper/vosk). Отдельный проект «Live Captions» (abb128, flatpak) — из моих знаний [предп.] | много | после альфы |
| Recorder | Запись + транскрипция + резюме (локально) | **Нет** как программы. Запись экрана через GNOME Screencast (`island/.../recorder.js`), голос в текст (`voice.js`) | Мини-программа «Диктофон»: GStreamer/PipeWire + whisper.cpp + Gemma для резюме | много | после альфы |
| Talk to Type / Rambler | Диктовка в любое поле | **Есть, но отличается.** `voice.js` в Island записывает и распознаёт, но не печатает в окно | Ввод через `wtype`/виртуальную клавиатуру Mutter, чистка текста локальной моделью | средне | желательно |
| Welcome Recap | Обзор при входе | **Есть, но отличается.** Лаунчер «Продолжить с того же места» (`recent.js`), приветствие (`greeting.js`), «Погода» | Карточка после входа: недавние файлы, погода, ближайшие события | средне | после альфы |
| Focus mode | Таймер, цель, звуки, DND | **Есть, но отличается.** «Режимы» Work/Game/Study (`modes.js`): DND, профиль питания, тема, приложения; таймера, цели и звуков нет | Добавить к режиму таймер (`GLib.timeout`), поле цели, звуки (шум, генерируются как `tools/gen-sounds.py`) и уведомление по окончании. Google Tasks — не нужен, локальные задачи | средне | желательно |
| Do Not Disturb | Переключатель в быстрых настройках | **Есть и совпадает.** `show-banners`, `actions.js`, `ModesBlock.qml`, Catalog | — | — | — |
| Night Light | Переключатель | **Есть.** `Catalog.qml` (night-light-enabled) | — | — | — |
| Battery Saver | Автоматически при 20% | **Есть, но отличается.** `battery.js`: лёгкий режим на батарее/в энергосбережении | Подтвердить порог 20% и переключатель в быстрых настройках | мало | желательно |
| Adaptive charging / лимит | ML-предсказание, лимит 80% | **Нет** (в моих файлах) | `charge_control_end_threshold` в sysfs через polkit-помощника; адаптивность — по расписанию | средне | после альфы |
| Glanceables | Календарь/Tasks/Classroom в меню даты | **Нет.** События календаря выключены осознанно (`calendar.js`, экономия памяти) | Включаемый виджет «События» через `calendar-events`; Tasks — локальный файл | средне | после альфы |
| Files: Недавние, вкладки, поиск, предпросмотр | Да | **Есть и совпадает/лучше.** `apps/files`: Недавние, вкладки, панель сведений с эскизом, рекурсивный поиск (`search.py`) | Быстрый просмотр по пробелу — не нашёл, добавить (мало) | мало | желательно |
| Files: Google Drive, офлайн | Drive в панели, «доступно офлайн» | **Нет** | GNOME Online Accounts / gvfs или `rclone mount` с VFS-кэшем; сверить с GNOME 49–51 [предп.] | много | после альфы |
| Tote (Quick Files) | Закрепить файл на полке, последние загрузки | **Нет** в моих файлах. В `AGENTS.md` упомянута чужая ветка `tote-nearby-guest-updates` | Не дублировать: дождаться ветки другого агента | — | согласовать |
| Gallery / Media App | Просмотр, правка, PDF-аннотации | **Нет** как своей программы | Loupe, Papers, Xournal++ по умолчанию + иконки/тема | мало | желательно |
| Camera | Съёмка, Scan | **Нет** | GNOME Snapshot; сканирование — Papers | мало | желательно |
| Screencast / запись экрана | Запись + GIF | **Есть, но отличается.** Средство GNOME (`screenshotUI`, `actions.js`), без GIF | GIF — ffmpeg из записи | мало | после альфы |
| Explore / Help | Знакомство и справка | **Есть, но отличается.** Тур `apps/welcome`; справки нет | Пункт «Советы» в лаунчере → тур с нужной страницей (`--page`) | мало | желательно |
| Diagnostics | Тесты ЦП/памяти/батареи | **Нет** (`apps/tasks` — только процессы) | Вкладка в `hypede-tasks`: `stress-ng`, `upower`, SMART | средне | после альфы |
| Print management | Очередь печати | **Есть, но отличается.** KDE-модуль принтеров в «Настройках» (`kcm_printer_manager`) | — | — | — |
| Task Manager | Search+Esc | **Есть и совпадает.** `apps/tasks`, Ctrl+Shift+Esc (`tasks.js`) | Добавить второе сочетание Super+Esc | мало | желательно |
| Terminal / Linux | Crostini/Baguette (Debian в ВМ) | **Есть, но отличается.** `apps/terminal` на VTE (вкладки, панели) — Linux родной, ВМ не нужна | Пункт «Debian-контейнер» через distrobox — по желанию | мало | после альфы |
| Steam | Бета закрыта (янв. 2026) | **Есть и лучше:** Steam нативно; в `modes.js` режим Game запускает `steam.desktop` | — | — | — |
| Android-приложения | ARCVM | **Нет** | Waydroid + Android-приложения как `.desktop`; тяжёлая интеграция | много | после альфы |
| Phone Hub | Уведомления, фото, хотспот, стриминг | **Нет** | GSConnect: в каталоге расширений GNOME строка «74» с оболочками до 51 [подтв., extensions.gnome.org по вторичной выдаче]; `guard.js` не пускает чужие расширения — нужна интеграция «как компонент». Стриминг приложений — scrcpy | много | после альфы |
| Quick Share / Nearby | Файлы на телефон | **Нет** (только `BluetoothBlock.qml`/Catalog; чужая ветка с «nearby») | LocalSend / rquickshare — из моих знаний [предп.]; KDE Connect | средне | после альфы |
| Smart Lock | Разблокировка телефоном | **Нет** (`locker.js` проверяет пароль через PAM) | Модуль PAM + Bluetooth-присутствие — рискованно | много | после альфы |
| Magic Pointer (Googlebook) | Встряхнуть курсор → Gemini | **Есть, но отличается.** Встряхивание в `shake.js` (`hype.js`) увеличивает курсор | Опция: встряхивание → панель помощника с выделением/снимком | мало | после альфы |
| Локальный ИИ | Gemini в облаке; Recorder и Smart grouping локально | **Есть.** `hypede-ai` (llama.cpp, Gemma 3 270M / 1B, `localai.py`), чаты провайдеров (`providers.py`), правки настроек с подтверждением (`tweaks.py`) | Добавить «medium» (Gemma 3 4B — моё предположение по размеру/качеству) для режима «Помоги написать/Упрости» | мало | желательно |

## 4. Источники

Официальные и справочные:
- Справка Chromebook — Help me read: https://support.google.com/chromebook/answer/16352596
- Select to search / Lens: https://support.google.com/chromebook/answer/16353586
- Text capture: https://support.google.com/chromebook/answer/16355371
- Focus mode: https://support.google.com/chromebook/answer/15642977
- Recorder: https://support.google.com/chromebook/answer/15612685
- Phone Hub: https://support.google.com/chromebook/answer/10480029
- Smart Lock: https://support.google.com/chromebook/answer/9617782
- Drive офлайн: https://support.google.com/chromebook/answer/2809731
- Adaptive charging: https://support.google.com/chromebook/answer/14236882
- Gallery и PDF: https://support.google.com/chromebook/answer/12453461
- Camera и Scan: https://support.google.com/chromebook/answer/4487486
- Chromebook Plus: https://www.google.com/chromebook/chromebookplus/ ; что нового: https://www.google.com/chromebook/whatsnew
- Блог Google, июнь 2025: https://blog.google/products-and-platforms/devices/chromebooks/lenovo-chromebook-plus-14/
- Блог Google, октябрь 2024: https://blog.google/products-and-platforms/devices/chromebooks/google-chromebook-update-october-2024/
- Блог Google, «14 ways Chromebook Plus…»: https://blog.google/products-and-platforms/devices/chromebooks/14-ways-chromebook-plus-helps-you-get-things-done/
- Googlebook: https://blog.google/products-and-platforms/platforms/android/meet-googlebook/ ; https://blog.google/products-and-platforms/devices/googlebook/googlebook-built-in-intelligence/
- Заметки о выпусках: https://support.google.com/chrome/a/answer/7679408 ; Linux/Baguette: https://developers.google.com/chromeos/app-development/develop/news
- Исходники Chromium: https://chromium.googlesource.com/chromium/src/+/refs/heads/main/ash/quick_insert/
- Gemini in Chrome на Chromebook Plus (Workspace Updates): https://workspaceupdates.googleblog.com/2026/01/gemini-in-chrome-coming-to-chromebook-plus.html

Обзоры и новости:
- Chrome Unboxed: ChromeOS 156 https://chromeunboxed.com/chromeos-156-is-rolling-out-with-rambler-like-voice-typing-and-video-summaries/ ; 150 https://chromeunboxed.com/chromeos-150-rolls-out-with-gemini-in-class-tools-local-pin-support-and-more/ ; 151 https://chromeunboxed.com/chromeos-151-rolls-out-with-new-features-and-security-updates/ ; 152 https://chromeunboxed.com/chromeos-152-is-rolling-out-now-bringing-automatic-pwa-link-capture-and-key-security-tweaks/ ; 158 https://chromeunboxed.com/chromeos-158-has-arrived-and-is-rolling-out-now-to-most-chromebooks/ ; 144 https://chromeunboxed.com/gemini-officially-arrives-in-chrome-with-the-chromeos-144-update/ ; кнопка Gemini https://chromeunboxed.com/google-adds-a-persistent-gemini-in-chrome-button-on-chromebook-plus/ ; Steam https://chromeunboxed.com/google-officially-ends-support-for-steam-on-chromebooks/
- 9to5Google: Quick Insert https://9to5google.com/2024/10/01/chromebook-quick-insert-key/ ; Gemini in Chrome https://9to5google.com/2026/01/20/gemini-in-chrome-integration-chromebooks/ ; https://9to5google.com/2026/02/08/google-confirms-gemini-in-chrome-is-now-available-for-chromebook-plus-laptops/ ; Lens https://9to5google.com/2025/06/23/chromebook-plus-lens-search/
- gHacks (ChromeOS 156): https://www.ghacks.net/2026/10/24/google-releases-chromeos-156-with-gemini-talk-to-type-dictation-and-video-summaries-on-chromebook-plus/ (прочитать не удалось, 403; использована выдержка поиска)
- Googlebook: Computerworld FAQ https://www.computerworld.com/article/4224465/googlebook-android-chromeos-faq.html ; Wikipedia https://en.wikipedia.org/wiki/Googlebook ; PCWorld https://www.pcworld.com/article/3241100/googles-new-googlebook-os-is-basically-android-for-laptop.html ; Engadget (ChromeOS до 2034) https://www.engadget.com/2271249/google-will-support-chromeos-until-2034-as-it-shifts-to-googlebook-os/ ; Android Authority (Magic Pointer) https://www.androidauthority.com/googlebook-magic-pointer-local-cloud-processing-3715403/
- Quick Share и AirDrop: https://techcrunch.com/2025/11/20/androids-quick-share-now-works-with-iphones-airdrop-starting-with-the-pixel-10-lineup
- GSConnect: https://extensions.gnome.org/extension/1319/gsconnect/

## 5. Ограничения исследования

- Скриншоты интерфейса не смотрел: внешний вид (формы, цвета) Quick Insert, Focus и Gemini-панели в отчёте не описан. Для альфы лучше сверить по живой ChromeOS или официальным видео.
- «Mahi», Glanceables и Welcome Recap на 2026 год подтверждены слабо (старые источники).
- Размер Gemma 3 4B и пригодность локальных моделей для «Simplify/Help me write» не проверялись: текущие модели в HypeDE — 270M и 1B (`localai.py`).
- Все оценки объёма и приоритета — мои, исходя из срока в неделю до альфы.
