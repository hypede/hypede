# Полка, лаунчер и поиск ChromeOS 15x: исследование и сравнение с HypeDE

Дата: 24 ноября 2026. Репозитории не менялись.

Как читать отчёт:
- **[И]** — подтверждено исходником Chromium (ветка `main`, скачана 24.11.2026, это примерно M159, а не стабильная M158; числа могут чуть отличаться от выпуска у пользователей).
- **[С]** — подтверждено статьёй или справкой Google (URL в разделе 4).
- **[?]** — моё предположение или то, что не удалось проверить.
- Размеры ChromeOS даны в dp (DIP). В GNOME Shell логические пиксели CSS (px) соответствуют им 1:1 при любом масштабе.
- Исходники, на которые я опирался, сохранены в `/tmp/claude-0/-home-user/39f47f1a-a1d7-5e75-bfa0-86d439694b44/scratchpad/chromeos-research/src/`.

## 1. Краткий итог: главные расхождения

1. **Геометрия полки.** ChromeOS: полка 48 dp, кнопка 48, значок 36, промежуток между кнопками 8, то есть шаг значков 56 dp [И]. HypeDE: полка 52 (`shelf-size`), ячейка значка 44, промежуток 2, шаг 46 (`style.js`, `stylesheet-*.css`). Полка выглядит ниже и теснее, чем в ChromeOS. Исправляется парой чисел.
2. **Индикатор запущенного приложения.** ChromeOS рисует штрих толщиной 2 dp: 6 dp у запущенного приложения, 12 dp у активного, смена длины 250 мс [И]. HypeDE по умолчанию рисует точку 4×4, у активного 12×4; штрих 10×3 и 20×3 включается отдельной настройкой.
3. **Кнопка лаунчера.** В ChromeOS у неё всегда есть светлый круг 36 dp (`system-on-base`), внутри кольцо; в открытом состоянии круг становится светло-синим `primary-container`, кольцо тёмное [И]. В HypeDE кнопка прозрачная, а при открытии заливается акцентом с белым кольцом.
4. **Фон и состояния полки.** ChromeOS: цвет `surface3` с прозрачностью 0,9 и размытие 30 px; при развёрнутом окне полка становится сплошной (`system-base`), углы квадратные, а в обычном состоянии скруглены (радиус shelf_size/2 = 24) со стороны рабочей области [И]. В HypeDE нет состояния «развёрнутое окно», а фон фиксированный: светлый `rgba(242,244,248,.8)`, тёмный `rgb(18,19,21)`. Для тёмной темы цвет ChromeOS ближе к `#2e3237` [расчёт по токенам].
5. **В статус-области нет «Tote» (Holding space) и кнопки Gemini.** В ChromeOS Tote и Gemini стоят слева от Phone Hub и даты [И][С]. В HypeDE ничего подобного нет.
6. **Лаунчер: нет ряда «Recent apps» и правил «Continue».** ChromeOS показывает «Continue where you left off» (2 колонки) только при трёх и более файлах, с переключателем-шевроном, а под ним ряд из 4–5 недавних приложений [И]. HypeDE показывает до 4 файлов при одном и более, без переключателя и без ряда приложений.
7. **Размеры и анимация пузыря.** ChromeOS: ширина 640, а если рабочая область не шире 1200 dp — 544; высота 688 с ограничениями; радиус 16; открытие 150 мс без отскока [И]. HypeDE: ширина всегда 640, радиус 24 (+4), открытие пружиной примерно 260×2 мс с отскоком.
8. **Quick Insert (Launcher+F, отдельная клавиша) отсутствует.** Это заметная особенность ChromeOS с M129 [С][И]. Объём большой, в альфу не входит.
9. **Поиск.** В ChromeOS есть меню фильтра категорий (Apps, App Shortcuts, Files, Games, Help, Images, Play Store, Web), кнопка очистки и ответы-карточки [И]. В HypeDE фильтра нет, нет категорий Help, Images и ярлыков приложений.
10. **Папки и сортировка.** Папки в ChromeOS собираются перетаскиванием, сортировка идёт по имени и по цвету через ПКМ с кнопкой «Отменить» [И][С]. В HypeDE папки автоматические по категориям `.desktop`, а сортировка только алфавит или частота запуска в настройках.

Отдельно: `shelf.js` проверяет автоскрытие таймером раз в 150 мс (`AUTOHIDE_CHECK_INTERVAL`), что нарушает правило «в фоне без опроса» из AGENTS.md. В ChromeOS задержка автоскрытия 200 мс, анимация 300 мс [И].

Про «Aluminium» кратко: проект стал официальным. Он называется Googlebook OS, вышел 4 октября 2026, заменяет ChromeOS для потребителей, а ChromeOS живёт для школ и бизнеса до середины 2034 [С]. Для альфы HypeDE ориентиром остаётся именно ChromeOS 15x, а не Googlebook (подробнее в 2.8).

## 2. Как устроено в ChromeOS 15x

### 2.1. Полка (shelf)

Все числа из `ash/shelf/shelf_config.cc` и `shelf_config.h` [И], если не указано иное.

**Размеры.**
- Режим ноутбука (clamshell): полка всегда 48 dp, режим плотный (`dense`).
- Кнопка приложения 48, значок 36; обычные значения без плотности — 56 и 44, средние — 52 и 40.
- Промежуток между кнопками (`shelf_button_spacing_`) 8. Шаг значков в `shelf_view.cc` равен размеру кнопки плюс промежуток.
- Отступ группы значков от краёв: 12 (ноутбук) и 16 (планшет), отступ конца значков 4.
- Кнопки управления (лаунчер, обзор): круг 36 dp (в планшете 40, в плотном 36), отступ от края вдоль полки 6 dp (ноутбук), радиус = размер / 2.
- Внутри приложения в планшете полка уменьшается до 36 (плотная) или 40 dp.
- Планшет: полка 56 (обычная), 48 (плотная, экран ≤ 600 dp по любой стороне), «приподнятая» 136.
- Ручка жеста: 80×4 dp при активном сеансе, 120×4 на экране входа, радиус 2.
- Hotseat в планшете: отступ снизу 8 dp, фон анимируется 300 мс. Размер hotseat в планшете равен размеру кнопки.

**Фон и размытие.**
- Цвет: `cros.sys.system-base-elevated` = `surface3` с альфой 0,9; без системного размытия `system-base-elevated-opaque` [И].
- `surface3` светлая: `primary40` (#0b57d0) 11 % поверх `neutral99` (#fdfcfb), по моему расчёту ≈ `#e2eaf6`. Тёмная: `primary80` (#a8c7fa) 11 % поверх `neutral10` (#1f1f1f), ≈ `#2e3237`. Это палитра по умолчанию, при смене обоев (динамический цвет) оттенок меняется [И + расчёт].
- Размытие под полкой: `kShelfBlurRadius = 30` [И]. В коде лаунчера sigma фона тоже 30, качество 0,33 (`style_util.h`).
- Развёрнутое окно и «в приложении» (`kMaximized`, `kInApp`): сплошной `system-base` (светлый `#e1e3e1`, тёмный `#000000`), углы 0, анимация 250 мс. Обычное состояние: анимация 500 мс [И].
- Скругление: радиус `shelf_size / 2` (24 dp) только у двух углов, обращённых к рабочей области. На внутренней кромке без скругления рисуется тонкая линия-кромка [И].
- Тень: из `shelf_widget.cc` отдельная тень полки не видна; не проверял.

**Значки и индикаторы** (`shelf_app_button.cc`) [И].
- Индикатор — скруглённый штрих толщиной 2 dp, длина 12 (активное) и 6 (запущенное), ось вдоль полки. Смена длины 250 мс.
- Цвет: активный `on-surface`, неактивный `secondary` с альфой 0x80. «Внимание» мигает по альфе 800 мс, останавливается через 10 с.
- Судя по именам констант (`...JellyEnabled`), это актуальная реализация; что Jelly включён по умолчанию, считаю подтверждённым косвенно [?].
- Значок уведомления: белая точка в правом верхнем углу, диаметр 14/64 ширины значка, отступ 5/64.
- Перетаскивание: порог длинного касания 300 мс, значок увеличивается в 1,2 раза за 200 мс, ripple через 650 мс.
- Ярлыки веб-страниц: значок 30 dp с каплевидной рамкой, радиус 8, мини-значок хоста 14.

**Кнопка лаунчера** (`home_button.cc`) [И].
- Иконка — вектор `kCampbellHeroIcon`; как он выглядит, не проверял.
- Нарисованное кольцо: если доступно долгое нажатие (Select to search на Chromebook Plus), внешний радиус 8, толщина 1, внутри заливка радиуса 5. Иначе радиус 7 и толщина 1,5.
- Фон кнопки: в клешелле `system-on-base` (светлый `neutralvariant99` с альфой 0,6, тёмный `neutralvariant40` с альфой 0,5); при открытом лаунчере `system-primary-container` (`primary80` = #a8c7fa) с иконкой `on-primary-container` (#041e49).
- Подсказка-«nudge»: подпись рядом с кнопкой на 6 с, либо подпрыгивание на 12 вверх и 3 вниз за 250 мс.

**Статус-область** (`status_area_widget.cc`) [И]. Порядок слева направо: переполнение, видеоконференция, режим фокуса, **Holding space (Tote)**, выход, диктовка, mouse keys, select to speak, IME, экранная клавиатура, стоп записи, аннотации, палитра, медиа, Eche, **Phone Hub**, обзор подов, центр уведомлений, **дата**, **системный трей**, кнопка обзора (планшет).
- Размер элемента трея 32 dp (радиус 16), значок 16, меню быстрых настроек 360 dp (широкое 400).
- Внутренний отступ области от края: 4 dp, плотный вариант 2 (`shelf_status_area_hit_region_padding`).
- **Tote**: справа внизу, до трёх кружков предпросмотра последних загрузок, скриншотов и закреплённых файлов; предпросмотры скрываются через «Hide previews» [С]. Переименование в «Quick files» видно только за флагом `holding-space-refresh` в Canary, дата статьи неизвестна, в стабильной не подтверждено [С][?].
- **Gemini в трее**: в ChromeOS M148 на Chromebook Plus появилась постоянная кнопка Gemini рядом с Phone Hub и Tote; открывает отдельное плавающее окно Gemini in Chrome (Chrome Unboxed, 10.06.2026) [С]. Официально Google её не анонсировал.

**Положение и автоскрытие.** ПКМ по полке: «Shelf position» (слева, снизу, справа) и «Autohide shelf» [С]. Задержка автоскрытия 200 мс (`kAutoHideDelayMS`), анимация 300 мс, зона показа до 10 dp, при автоскрытии виден участок 3 dp [И]. Положения «сверху» в ChromeOS нет; в HypeDE это дополнение.

**Эскизы окон.** Константы `shelf_preview_*`: высота 200, максимальная ширина 300, пропорция от 2/3 до 3/2 [И]. Включена ли функция по умолчанию в стабильной версии, не подтверждено [?].

**Контекстное меню значка.** Закрепить/открепить, ярлыки приложения, закрыть окна; ПКМ по полке даёт положение и автоскрытие [С]. Закрепление: ПКМ в лаунчере → «Pin to shelf» [С].

### 2.2. Лаунчер (пузырь для ноутбука)

Данные из `app_list_bubble_presenter.cc`, `app_list_bubble_view.cc`, `app_list_bubble_apps_page.cc`, `search_box_view.cc`, `app_list_config.cc`, `bubble_constants.h` [И].

**Размер и положение.**
- Ширина 640 dp, если рабочая область шире 1200 dp, иначе 544 (причина в коде: карточки Assistant требуют 640).
- Высота по умолчанию 688. Если рабочая область ниже 688 + полка + 16, высота = рабочая область − полка − 16. Если выше 2×688 + полка + 16, пузырь подгоняется под все приложения в пределах от 688 до половины рабочей области.
- Отступ от края рабочей области 8 dp, лишний зазор сверху 16. Нижняя полка: x = левый край + 8, y = низ − 8 − высота. Левая полка: верхний левый угол + 8. Правая: x = правый край − 8 − ширина, y = верх + 8.
- Радиус 16 (`kBubbleCornerRadius`), меню-отступ 8, тень elevation 12. Фон `system-base-elevated` с размытием sigma 30 и тонкой подсветкой кромки.

**Структура сверху вниз.** Поле поиска, разделитель 1 dp, страница.
- Страница приложений: «Continue where you left off» (подпись и шеврон для сворачивания), блок Continue в 2 колонки, ряд Recent apps, разделитель, тост «отмена сортировки», сетка приложений.
- Порог показа Continue: от 3 файлов в ноутбуке и от 2 в планшете. Недавних приложений от 4 до 5.
- Сетка: максимум 5 колонок, конфиг `kDense`: плитка 80×88, значок 48, под него подпись; папка 50, видимая 44, подложка 56 с радиусом 16; `kMaximumHorizontalTileSpacing` = 128, вертикальный до 96. Прокрутка с градиентом 16 dp сверху и снизу.
- Поле поиска: высота 48, в пузыре без фона (плоская шапка), пилюля с радиусом 24 в полноэкранном режиме, фокус-кольцо 2 dp на 4 dp от поля, значки 20 dp, кнопки 36 dp.

**Поиск.**
- Фильтр категорий в меню: Apps, App Shortcuts, Files, Games, Help, Images, Play Store, Web. Результаты также имеют категорию Settings и «Search and Assistant».
- Справка Google подтверждает: поиск изображений по ключевым словам, фильтр «Search categories», ярлыки приложений под строкой при вводе ключевых слов [С]. Результаты из Google Drive, Chromebook и веба приходят в Quick Insert [С].
- Подсказка в поле выбирается случайно из четырёх типов: ярлыки, вкладки, настройки, изображения.
- Правая часть поля: кнопка очистки, кнопка Sunfish (значок Lens, 24 dp, запускает захват экрана с поиском) и кнопка Gemini, заменившая Assistant в M134 (март 2025) [И][С]. Долгое нажатие на кнопку лаунчера запускает Select to search на Chromebook Plus [С].
- Вывод «ответов» (калькулятор, конвертер, погода) идёт через тип `kAnswerCard` [И]. Точный перечень в 15x не проверял.

**Сортировка и папки.** ПКМ в лаунчере → «Sort by» → «Name» или «Color» [С]. В коде `AppListSortOrder`: custom, по имени A–Я, по имени Я–A, по цвету (радуга от красного к фиолетовому), «ephemeral first» [И]. Папки создаются перетаскиванием одного значка на другой [С]; страница папки — вставка с отступом 16 dp внутри пузыря. Страниц в пузыре нет (прокрутка).

**Анимации** [И].
- Показ: 150 мс у нижней полки, 100 мс у боковой; высота от 75 % до 100 % плюс сдвиг на 8 dp; прозрачность линейно; кривая (0, 0, 0,2, 1). Скрытие 100 мс, кривая (0,4, 0, 1, 1).
- Страница приложений: задержка 50 мс, сдвиг 32 dp за 200 мс, прозрачность за 100 мс; блок Continue появляется через 100 мс за 200 мс; перестановка 300 мс.

**Клавиша Launcher/Everything и Quick Insert.**
- Клавиша поиска называлась Everything с 2020 года; в октябре 2024 на Samsung Galaxy Chromebook Plus её место заняла клавиша Quick Insert, а Launcher ушёл на кнопку «G» [С]. На остальных устройствах Quick Insert открывается как Launcher+F (появилось в ChromeOS 129) и переназначается в «Customize keyboard keys» [С].
- Окно Quick Insert (`ash/quick_insert`): ширина 320 dp, радиус 12, фон `system-base-elevated-opaque`, тень elevation 12, отступ от края экрана 16, 8 между контейнерами, привязано к каретке [И].
- Категории: Editor (Help me write и переписать, только Chromebook Plus), Lobster (создание изображений), ссылки, эмодзи и GIF, буфер обмена, файлы Google Drive, локальные файлы, даты и время, единицы и математика [И]. Поиск идёт по Drive, Chromebook и вебу [С].

### 2.3. Планшет

- Полка 56 (плотная 48), значок 44 (плотный 36), кнопка 56, радиус элементов управления 18–20 [И].
- Кнопки управления по умолчанию скрыты, навигация жестами (`IsHideShelfControlsInTabletModeEnabled`); принудительно показываются при включённых специальных возможностях [И].
- Полноэкранный лаунчер: сетка `kRegular` (плитка 96×120, значок 64, папка 68), 20 приложений на страницу (5×4), постраничная прокрутка [И].
- Hotseat: полка внизу превращается в плавающую пилюлю с отступом 8 dp [И].

### 2.4. Что менялось в M130–M15x

Подтверждено:
- **M129 (сентябрь 2024):** Quick Insert (Launcher+F), переработанный «Обзор» с полосой столов и подсказками внизу [С]. Тогда же (осень 2024) на новых устройствах клавиша Everything уступила место клавише Quick Insert [С].
- **M134 (март 2025):** Gemini заменил Google Assistant в правом верхнем углу лаунчера [С].
- **Июнь 2025:** Select to search with Lens (долгое нажатие на кнопку лаунчера) и «Capture every word» на Chromebook Plus [С].
- **M148 (июнь 2026):** постоянная кнопка Gemini в статус-области на Chromebook Plus [С].
- **M149–M158 (июль–ноябрь 2026):** в разборах Chrome Unboxed по выпускам 150, 151, 152, 156, 158 нет изменений полки и лаунчера (Gemini для школ, PWA, Talk to Type, безопасность). Google не публиковала потребительских «What's new» для 158 в день выхода [С]. Значит, внешний вид полки и лаунчера в 15x практически тот же, что в 13x–14x.
- **Исходник `main` (конец 2026):** в строке поиска уже есть кнопки Sunfish (Lens/сканер) и Gemini, меню фильтра, а `ButtonFocusSkipper` пропускает их при навигации стрелками [И].

Не подтверждено: любой редизайн лаунчера или полки в 15x, Material 3 Expressive в ChromeOS. Поиск по «ChromeOS» и «Material 3 Expressive» выдал только Chrome для Android и приложения Google. В коде ChromeOS по-прежнему токены `cros.sys.*` (система «Jelly», основанная на Material 3 и введённая около M114–M120) [И][?].

### 2.5. Googlebook OS (проект «Aluminium»)

- Хронология по Wikipedia, которую подтверждают 9to5Google и страница поддержки Google: июль 2025 — Google подтвердила слияние Android и ChromeOS; 12 мая 2026 — анонс на Google I/O под рабочим названием; 21 сентября 2026 — имя Googlebook OS; 4 октября 2026 — выпуск [С]. Wikipedia здесь вторичный источник.
- Поддержка ChromeOS продолжается до середины 2034; для школ и бизнеса Chromebook остаётся основной линейкой, управление Googlebook для организаций ожидается со второй половины 2027 [С].
- Интерфейс Googlebook OS (9to5Google, hands-on и review): панель задач внизу с закреплёнными приложениями; «G»/Action-клавиша открывает плавающий лаунчер, «по сути Pixel Launcher с поиском по устройству и вебу»; быстрые настройки и уведомления в правом верхнем углу, как в Android; рабочий стол с виджетами, значками и папками; Quick Insert-клавиша вместо Caps Lock [С].
- Chrome Unboxed жалуется, что верхняя панель Googlebook отнимает место и что нет переключателя столов на полке [С]. Для HypeDE следствие: **не копировать Googlebook**, а держаться ChromeOS 15x. Рабочий стол со значками (`desktop.js`) в ChromeOS нет, у Googlebook есть, так что это уже расхождение в «лучшую» сторону.

## 3. Таблица сравнения с HypeDE

Отметки: **есть** = «есть и совпадает», **отл.** = «есть, но отличается», **нет**. Объём: м = мало (до часа), с = средне (до дня), б = много. Приоритет: О = обязательно, Ж = желательно, П = после альфы.

| Элемент | ChromeOS | HypeDE (файл) | Что сделать | Объём | Приоритет |
|---|---|---|---|---|---|
| Высота полки | 48 dp (ноутбук) | отл.: 52 по умолчанию (`shelf-size` в схеме) | Дефолт 48 | м | О |
| Ячейка и значок | кнопка 48, значок 36 | отл.: значок 36, ячейка `min(icon+8, size-4)` = 44 (`style.js`) | Ячейка 48 | м | О |
| Шаг между значками | 8 dp между кнопками, шаг 56 | отл.: spacing 2, шаг 46 (`.hypede-shelf-apps`) | Промежуток 8 | м | О |
| Фон и размытие | `surface3` α 0,9, blur 30 | отл.: светлый 242,244,248 α 0,8; тёмный 18,19,21 (`style.js`) | Цвета из токенов `surface3`, α 0,9 по умолчанию | м | Ж |
| Скругление и «развёрнутое окно» | верхние углы 24, при развёрнутом окне сплошной цвет и углы 0, 250 мс | отл.: `full` без скруглений или `floating` с отступом 8 и тенью (`shelf.js`, CSS); состояния нет | Класс `maximized` по окнам на мониторе: сплошной фон, углы 0; иначе скругление [?] | с | Ж |
| Индикатор запущенного | штрих 2 dp, 6 и 12, 250 мс | отл.: точка 4×4 → 12×4; штрих 10×3 → 20×3 как опция (`.hypede-shelf-dot`) | Дефолт штрих 6×2 → 12×2 | м | О |
| Кнопка лаунчера | круг 36 с фоном, кольцо r7/1,5 или r8/1 с точкой, открытое светло-синее | отл.: кольцо 14 px, фон только при наведении, открытое — акцент с белым кольцом (`LauncherButton`) | Постоянный круг, цвета `on-base` и `primary-container` | м | Ж |
| Положение полки | слева, снизу, справа | есть + «сверху» (`shelf-position`) | — | — | — |
| Автоскрытие | задержка 200 мс, анимация 300 мс | отл.: опрос 150 мс, задержка 600, анимация 250 (`shelf.js` `_checkAutohide`) | Убрать опрос, перейти на события указателя; задержка 200 | с | Ж |
| Меню значка | ярлыки, закрепить, закрыть | отл.: GNOME `AppMenu` + «Плавающее окно» (`popupMenu`) | Оставить; проверить пункты «Закрыть», «Новое окно» | м | Ж |
| ПКМ по полке | положение, автоскрытие | нет (в `shelf.js` не нашёл) | Меню с этими двумя пунктами | м | Ж |
| Эскизы окон | высота 200, ширина до 300 | отл.: 220×140 (`windowpreviews.js`) | Менять только если включена в ChromeOS [?] | м | П |
| Перетаскивание значков | ×1,2, 200 мс, порог 300 мс | есть, числа не сверял (`shelf.js`) | — | — | П |
| Значки уведомлений | белая точка, 14/64 | нет | Через GNOME-уведомления | с | П |
| Tote (Holding space) | иконка с тремя кружками, скриншоты и загрузки | нет | Простая версия: последние загрузки и снимки, меню у трея | б | П |
| Gemini и Phone Hub | кнопки в трее | нет; `assistant.js` даёт панель ИИ и кнопку «Спросить» | Кнопку ИИ-помощника в трей [?] | м | П |
| Статус-область | дата и трей, 32 dp, α фона `system-on-base` | есть, близко (`hypede-tray-date-button`, `hypede-tray-status`) | Сверить отступ до края (4 dp) | м | Ж |
| Планшет: полка и hotseat | 56/44, пилюля hotseat, ручка 80×4, навигация жестами | отл.: 60/44, полная полка, кнопка обзора (`tablet.js` `OVERRIDES`) | Размеры 56/44; hotseat и ручка после альфы | м | Ж |
| Размер пузыря | 640 (544 при <1200), высота 688, отступ 8 | отл.: 640 всегда, высота `min(688, work−48)` (`launcher.js` `_updateSize`) | Добавить 544 и формулу высоты | м | Ж |
| Радиус и фон пузыря | 16, `surface3` α 0,9, blur 30 | отл.: 24 (+4 из `style.js`), α 0,96 | Радиус 16 | м | Ж |
| Поле поиска | 48 dp, плоская шапка, линия, кнопки фильтр/очистить/Lens/Gemini | есть, близко: 48, линия под полем; кнопка «Спросить» вместо Gemini | Добавить кнопку очистки и фильтра | с | Ж |
| Подсказка в поле | 4 типа, случайно | отл.: одна («Search your device…») | Ротация подсказок | м | П |
| Continue where you left off | от 3 файлов, 2 колонки, шеврон, тост приватности | отл.: от 1 файла, 2 колонки, до 4 файлов, без сворачивания (`recent.js`, `launcher.js`) | Порог 3, переключатель | м | Ж |
| Recent apps | ряд 4–5 приложений | нет | Ряд из `Shell.AppUsage` (уже используется для сортировки) | м | О |
| Сетка приложений | плитка 80×88, значок 48, до 5 колонок | отл.: плитка 112 px, значок 48, 5 колонок (`launcher-columns`) | Плитка 80×88, шаг по ширине | м | Ж |
| Сортировка | ПКМ → имя / цвет, отмена | отл.: имя или частота в настройках (`launcher-sort`) | ПКМ-меню «Имя», «Цвет» и отмена | с | Ж (имя), П (цвет) |
| Папки | перетаскиванием, мини-значки 2×2 | отл.: авто-папки по категориям, переключатель «Все / Папки» (`launcher-arrange`) | Пользовательские папки с хранением раскладки | б | П |
| Страницы | пузырь прокручивается, планшет постранично 5×4 | отл.: везде прокрутка | Постраничность в планшете | с | П |
| Анимации лаунчера | 150 мс, 75 → 100 %, сдвиг 8, без отскока | отл.: пружина с отскоком, ≈260 мс (`launcher.js` ~561) | Спокойный вход 150 мс | м | Ж |
| Категории поиска | приложения, ярлыки, файлы+Drive, игры, справка, изображения, Play Store, веб, настройки, ответы | отл.: калькулятор, приложения, установка, настройки, файлы, веб, ИИ, действия системы (`actions.js`) | Добавить ярлыки приложений (действия `.desktop`), конвертер единиц; Drive неприменим | с | П |
| Фильтр категорий | меню с галочками | нет | Выпадающее меню в поле поиска | с | П |
| Клавиша Everything | Launcher (и Quick Insert на новых клавиатурах) | есть: Super открывает лаунчер (`overview.js`) | — | — | — |
| Quick Insert | Launcher+F, 320 dp, радиус 12, у каретки, эмодзи, GIF, буфер, ссылки, файлы, даты, математика | нет | Позже: буфер, эмодзи, даты и калькулятор | б | П |
| Select to search (Lens) | долгое нажатие на лаунчер, Chromebook Plus | нет | Привязать к ИИ-помощнику после альфы | б | П |
| Жесты | 3 пальца вверх — обзор | отл.: 3 пальца как в GNOME, 4 пальца вверх — лаунчер (`gestures.js`) | Оставить | — | — |

Эталонные «обязательные» правки для недели до альфы: высота и шаг полки, индикатор запущенных, ряд Recent apps. Все четыре маленькие, видны сразу и не требуют новых модулей. Остальные «Ж» стоит брать по очереди: цвет полки, размеры и радиус пузыря, анимация открытия, правила Continue, меню полки.

## 4. Источники

### Исходники Chromium (`main`, скачано 24.11.2026)
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_config.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/public/cpp/shelf_config.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_widget.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_background_animator.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_app_button.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/home_button.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_layout_manager.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/shelf/shelf_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/status_area_widget.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/system/tray/tray_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/app_list_bubble_presenter.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/app_list_bubble_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/app_list_bubble_apps_page.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/search_box_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/search_box/search_box_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/public/cpp/app_list/app_list_config.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/public/cpp/app_list/app_list_types.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/continue_section_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/recent_apps_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/app_list/views/apps_grid_view.cc
- https://chromium.googlesource.com/chromium/src/+/main/ash/bubble/bubble_constants.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/style/style_util.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/quick_insert/views/quick_insert_style.h
- https://chromium.googlesource.com/chromium/src/+/main/ash/quick_insert/quick_insert_category.h
- https://chromium.googlesource.com/chromium/src/+/main/ui/chromeos/styles/cros_sys_colors.json5
- https://chromium.googlesource.com/chromium/src/+/main/ui/chromeos/styles/cros_ref_colors.json5

### Официальная справка Google
- Customise your Chromebook's shelf: https://support.google.com/chromebook/answer/3113576
- Find and organize apps: https://support.google.com/chromebook/answer/6206362
- Use Quick Insert to add and create content: https://support.google.com/chromebook/answer/15481991
- Search images by keyword in Launcher: https://support.google.com/chromebook/answer/15098870
- Restore sessions and manage suggestions: https://support.google.com/chromebook/answer/15559830
- Что Googlebook значит для устройств ChromeOS: https://support.google.com/chrome/a/answer/16634428
- Chromebook What's new (последнее обновление июнь 2025): https://www.google.com/chromebook/whatsnew/

### Обзоры и новости
- Chrome Unboxed, Gemini-кнопка в трее (M148, 10.06.2026): https://chromeunboxed.com/google-adds-a-persistent-gemini-in-chrome-button-on-chromebook-plus/
- Chrome Unboxed, Quick Insert вместо клавиши Launcher (02.10.2024): https://chromeunboxed.com/google-is-eliminating-a-popular-button-on-your-chromebook-keyboard/
- Chrome Unboxed, Gemini вместо Assistant в M134: https://chromeunboxed.com/gemini-is-replacing-google-assistant-as-chromeos-134-begins-rolling-out/
- Chrome Unboxed, ChromeOS 129, обзор: https://chromeunboxed.com/chromeos-129-introduces-a-massive-overview-mode-overhaul/
- Chrome Unboxed, выпуски: 150 https://chromeunboxed.com/chromeos-150-rolls-out-with-gemini-in-class-tools-local-pin-support-and-more/ ; 151 https://chromeunboxed.com/chromeos-151-rolls-out-with-new-features-and-security-updates/ ; 152 https://chromeunboxed.com/chromeos-152-is-rolling-out-now-bringing-automatic-pwa-link-capture-and-key-security-tweaks/ ; 156 https://chromeunboxed.com/chromeos-156-is-rolling-out-with-rambler-like-voice-typing-and-video-summaries/ ; 158 https://chromeunboxed.com/chromeos-158-has-arrived-and-is-rolling-out-now-to-most-chromebooks/
- Chrome Unboxed, Tote → Quick files (флаг, дата неизвестна): https://chromeunboxed.com/chromebooks-tote-to-be-renamed-quick-files
- 9to5Google, Select to search с Lens на Chromebook Plus (23.06.2025): https://9to5google.com/2025/06/23/chromebook-plus-lens-search/
- 9to5Google, Googlebook OS hands-on (21.09.2026): https://9to5google.com/2026/09/21/googlebook-os-hands-on/
- 9to5Google, Googlebook OS review (12.10.2026): https://9to5google.com/2026/10/12/googlebook-os-review/
- Chrome Unboxed, Googlebook: рабочий стол с виджетами (15.05.2026): https://chromeunboxed.com/googlebook-finally-delivers-a-true-desktop-with-app-icons-and-widgets-to-googles-laptops/
- Chrome Unboxed, верхняя панель Googlebook (02.11.2026): https://chromeunboxed.com/googlebook-os-top-bar-needs-to-move-to-the-bottom-of-the-screen-for-desktop-mode/
- Wikipedia, Googlebook OS (вторичный источник, даты сверены с 9to5Google): https://en.wikipedia.org/wiki/Googlebook_OS

### Не нашёл
- Официального описания редизайна полки или лаунчера в M130–M15x и использования Material 3 Expressive в ChromeOS.
- Значения `kBubbleLauncherSearchBox*` кроме 20 dp (значок) и 36 dp (кнопка); радиуса и размеров Tote; точной тени полки; того, как выглядит `kCampbellHeroIcon`; включены ли по умолчанию эскизы окон при наведении.
- Страниц справки Google для лаунчера «Continue» (помимо раздела про сессии) и актуального «What's new» за 2026.
