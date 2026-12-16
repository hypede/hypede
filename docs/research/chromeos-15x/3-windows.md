# Окна и многозадачность в ChromeOS 15x и HypeDE

Дата исследования: 24 ноября 2026. Код HypeDE читался без изменений.

Обозначения источников: `[C:путь]` — файл в Chromium, ветка main
(`https://chromium.googlesource.com/chromium/src/+/refs/heads/main/<путь>`),
остальные — в списке в конце. Всё, что не подтверждено источником, помечено
«не проверено» или «предположение».

## Предупреждение о том, что считать «актуальной ChromeOS»

- Сейчас стабильная ветка — ChromeOS 156. С 154-й версии номера растут на 2
  (релиз раз в 4 недели) [S14].
- 12 мая 2026 Google объявила Android-систему для ноутбуков (кодовое имя
  Aluminium). 21 сентября 2026 она получила имя Googlebook OS, ноутбуки
  поступили в продажу около 4 октября [S1][S2]. Сведения о датах взяты из
  Wikipedia и 9to5Google, оригинал Google я не открывал.
- ChromeOS не умирает сразу: обновления обещаны до середины 2034 года,
  для корпоративных и учебных устройств это подтверждено документом
  Google; для потребительских Google подтверждения не дала [S3].
- Googlebook OS — не ChromeOS с новой оболочкой, а Android с оконным режимом.
  Брать её за образец для HypeDE не нужно (подробнее в разделе 2.9).

## 1. Краткий итог: главные расхождения

1. **Меню раскладки окна появляется через 2 секунды, а не через ~0,5.**
   В ChromeOS наведение на «Развернуть» запускает кольцевой таймер 500 мс
   (долгое нажатие — 150 мс) [C:chromeos/ui/frame/caption_buttons/frame_size_button.cc].
   В HypeDE `snap-menu-delay` по умолчанию 2000 [схема]. Правится одной цифрой.
2. **Меню в HypeDE другое по составу.** В ChromeOS четыре кнопки: Half,
   Partial (2/3 + 1/3), Fullscreen, Float [C:chromeos/ui/frame/multitask_menu/multitask_menu_view.cc].
   В HypeDE шесть схем, включая три колонки и четверти (это Windows 11,
   а не ChromeOS).
3. **Анимации окон слишком «живые».** ChromeOS: масштаб 0,95 → 1 и прозрачность,
   200 мс, без перелёта. HypeDE: старт с 0,86, пружина с перелётом на
   520 мс, «джинн» 460 мс, «желе». В ChromeOS ничего похожего нет.
4. **Столы.** В ChromeOS: панель столов с превью, «+», до 8 штук,
   «Save desk for later», кнопка стола на полке, Search+[ / ],
   Shift+Search+=, Shift+Search+1…8, переключение четырьмя пальцами
   вбок. В HypeDE: обычные динамические рабочие области GNOME,
   горизонтальных четырёхпальцевых жестов нет (четыре пальца вверх и вниз
   отданы лаунчеру и «показать рабочий стол»), ни одно из сочетаний
   ChromeOS для столов не назначено.
5. **Alt+Tab.** ChromeOS переключает окна по давности (MRU) на плашке с
   крупными эскизами (высота эскиза 256 dp) и переключателем «Current
   desk / All desks». В HypeDE Alt+Tab — переключатель приложений GNOME.
6. **Рамка и кнопки заголовка.** ChromeOS: кнопки справа, порядок «свернуть,
   развернуть, закрыть», без меню приложения. В HypeDE
   `button-layout='appmenu:minimize,maximize,close'`, то есть слева ещё
   и меню приложения; общего оформления заголовков GTK нет (у программ
   Adwaita-заголовок).
7. **Float.** ChromeOS: окно 1/3 ширины и 70 % высоты рабочей области,
   отступ 8 dp, прилипание к углам [C:ash/wm/float/float_controller.cc].
   HypeDE: 36 % × 42 %, всегда в правом нижнем углу с отступом 16.
8. **Нет разделителя между прикреплёнными окнами и «Snap Groups».**
   В ChromeOS между двумя прикреплёнными окнами есть разделитель
   (6 dp), позволяющий менять доли; группа живёт в обзоре как одно целое.
   Mutter этого не умеет, нужна замена (раздел 2.3).
9. **Планшетные жесты, PiP, Game Dashboard, GIF-запись — нет.** Кроме
   PiP, всё это можно отложить на после альфы.
10. **Совпадает и можно не трогать:** радиус скругления окна 12 (там, где
    включены «rounded windows»), Alt+[ / Alt+], Alt+= / Alt+−, Search+V для
    буфера, Ctrl+Alt+/ для шпаргалки, три варианта восстановления сессии
    (always / ask / never).

## 2. Как устроено в ChromeOS 15x

### 2.1. Окна: рамка, кнопки, углы, тени

- **Кнопки заголовка (подтверждено).** Ширина кнопки 32 dp, а при включённых
  «rounded windows» 36 dp. Высота для не-браузерных окон: 32 dp, а с
  «rounded windows» 40 dp. Для окон браузера: 34 dp (41 dp в сенсорном
  режиме), у восстановленного окна на 8 больше [C:ui/views/window/caption_button_layout_constants.cc].
  Значок кнопки при «rounded icons» — 16 dp
  [C:chromeos/ui/frame/caption_buttons/frame_caption_button_container_view.cc].
  Справа налево: закрыть, развернуть, свернуть. Кнопка «закрыть» получает
  8 dp дополнительной зоны нажатия (тот же файл).
- **Радиус окна (подтверждено).** 12 dp со всех четырёх углов при
  включённых «rounded windows» и 2 dp только сверху иначе
  [C:chromeos/ui/base/chromeos_ui_constants.h; C:chromeos/ui/frame/frame_utils.cc].
  Область захвата угла для изменения размера — 16 dp (`kResizeAreaCornerSize`).
  Флаг `kFeatureManagementRoundedWindows` по умолчанию выключен в коде и
  включается модулем управления функциями [C:chromeos/constants/chromeos_features.cc],
  то есть зависит от устройства. Для пользователей скругления вернулись в
  стабильной ChromeOS 136 (в 135 были убраны) [S4]. Предположение: к 15x
  на новых Chromebook Plus окна скруглены, но проверить на устройстве я не мог.
- **Тень (подтверждено по исходникам).** Высота тени активного окна 24,
  неактивного 12 (на ChromeOS) [C:ui/wm/core/shadow_types.h]. Из
  комментария в коде [C:ui/gfx/shadow_value.cc]: для высоты 24 эквивалент CSS
  `0 24px 24px rgba(0,0,0,.24), 0 0 24px rgba(0,0,0,.10)`. Фактический
  вид теней я на экране не сверял.
- **Открытие и закрытие (подтверждено).** Для обычных окон по умолчанию
  тип анимации DROP: масштаб 0,95 от центра плюс прозрачность 0 → 1,
  закрытие обратное [C:ui/wm/core/window_animations.cc]. Длительность по
  умолчанию — 200 мс (`kScopedLayerAnimationDefaultTransitionDurationMs`,
  [C:ui/compositor/scoped_layer_animation_settings.cc]); кривая по умолчанию в аниматоре
  слоя LINEAR [C:ui/compositor/layer_animation_element.cc] (не проверено, что
  ash не подменяет её для окон; на глаз движение мягкое, без перелёта).
- **Сворачивание (подтверждено).** 200 мс, окно сжимается и уезжает в
  значок на полке; при сворачивании кривая EASE_IN_OUT, при разворачивании
  EASE_IN; прозрачность до 3/4 пути не меняется, затем гаснет за
  четверть длительности (50 мс) [C:ash/wm/window_animations.cc].
- **Перекрёстное растворение при смене размера** (разворот, прикрепление):
  200 мс, максимум 400 мс (тот же файл). При переключении рабочих областей окна «выше» и «ниже»
  масштабируются до 1,1 и 0,9 (`SetTransformForScaleAnimation`).

### 2.2. Меню раскладки (Multitask menu)

- **Как открывается (подтверждено).** Наведение на кнопку «Развернуть»:
  кольцевая анимация 500 мс, затем меню; долгое нажатие — 150 мс; есть
  открытие клавиатурой (Alt при открытом меню) [C:frame_size_button.cc;
  C:multitask_menu_view.cc]. Закрывается через 250 мс после ухода
  указателя, появление — 100 мс.
- **Состав (подтверждено).** Четыре кнопки по порядку: Half (две половины),
  Partial (2/3 и 1/3, любая сторона), Fullscreen, Float
  [C:multitask_menu_view.cc]. Это подтверждает и справка Google: Float,
  Split, Partial [S5]. Кнопки Snap Groups в меню нет.
- **Размеры (подтверждено).** Кнопка 108×72 (в портрете 72×108),
  радиус кнопки 7 (внутренний 4), подпись шрифтом 13, облако с радиусом
  8, стрелка вверх по центру, фон `SysSurface3`, отступы 12/8
  [C:multitask_menu_constants.h; C:multitask_menu.cc]. Доли в кнопке Partial: 38/70
  ширины для 1/3 и 2/3 [C:split_button_view.cc]. Прозрачность элементов:
  21 % покой, 40 % наведение, 12 % фон наведения.
- **Прикрепление перетаскиванием.** Зона у края — 10 % экрана по главной
  оси, отступ 12 dp, подсветка с непрозрачностью 25 %, переход окна 250 мс
  [C:ash/wm/splitview/split_view_constants.h].
- **Клавиатура (подтверждено Google).** Alt+[ и Alt+] — прикрепить влево и
  вправо (в вертикальной раскладке верх и низ). Alt+= и Alt+− — развернуть и
  свернуть; F4 — весь экран [S5][S6]. В коде есть действия
  `kWindowCycleSnapLeft/Right` (повторное нажатие меняет долю) [C:ash/public/cpp/accelerator_actions.h];
  точный порядок долей — предположение. Сочетание для Float в справке
  не указано; сообщения про Search+Alt+F относятся к Canary [S7], в стабильной
  не подтверждены.

### 2.3. Разделитель, Snap Groups, Faster split screen

- **Разделитель (подтверждено).** Толщина 6 dp, при наведении 8; «ручка»
  2×16, при наведении 4×48; минимальная доля окна 15 %; привязки 1/3, 1/2,
  2/3 [C:split_view_constants.h; C:chromeos/ui/wm/constants.h].
- **Faster split screen (подтверждено).** После прикрепления окна к
  стороне оставшаяся половина показывает остальные окна на этом же
  столе и дисплее; выбор окна ставит его рядом. Появилось в 120 за флагом,
  включено по умолчанию в 124, выключается в «Система → Окна и столы →
  Показывать подсказки окон при разделении экрана» [S5][S8]. Alt+[ и Alt+]
  подсказки не вызывают.
- **Snap Groups (подтверждено).** Выпущены в ChromeOS 128 (сентябрь 2024):
  пара прикреплённых окон ведёт себя как одно целое в обзоре и при
  переносе на другой стол; в группе только два окна [S9][S10]. В Alt+Tab у группы свой вид эскиза
  (одна карточка с двумя окнами) [C:window_cycle_item_view.cc]. В коде есть действия
  `kToggleSnapGroup` и сворачивания группы; их клавиши не проверены.

### 2.4. Обзор (Overview)

- Сетка окон: промежутки 10 dp по горизонтали, 15 по вертикали; в
  `overview_grid.cc` есть коэффициенты полей 0,05 и 0,1 и прокручиваемая
  раскладка в два ряда от шести окон (где именно применяются — не
  проверял) [C:ash/wm/overview/overview_constants.h; C:overview_grid.cc]. Заголовок окна 40 dp с значком и названием, радиус
  окна 12, тень 12, при перетаскивании окно увеличивается на 10 dp и
  тень 24. Крестик появляется с задержкой, заголовок проявляется за 167
  мс с задержкой 83 [C:overview_item_view.cc].
- Вход и выход: константа `kTransition` = 300 мс (где применяется — не
  проверял).
- Новое в 129+: в обзоре после перезапуска показывается панель
  Welcome Recap с погодой, ближайшими встречами и предложением вернуть
  окна [S11]; в коде это функция Forest/«informed restore», включённая
  по умолчанию [C:ash/constants/ash_features.cc]. Подробной вёрстки
  я не нашёл.

### 2.5. Столы (Desks)

- **Панель столов (подтверждено).** Высота панели с превью 64 dp
  (48 + 16), «нулевое» состояние 40 dp, расстояние между превью 12 dp,
  превью до 140 dp высотой, радиус превью 8, максимум 8 столов (16 только
  по управлению функциями) [C:ash/wm/desks/desks_constants.h; C:desk_preview_view.cc;
  C:ash_features.cc].
- **Кнопка стола на полке (подтверждено).** Есть, с меню «Saved for Later»,
  возможностью переименовать, переставить, закрыть и объединить столы
  [S12]. Размеры: 28 dp высота, ширина от 28 до 144 dp, радиус 28
  [C:desks_constants.h]. Умолчание видимости не проверено.
- **Действия (подтверждено).** Добавить стол, переименовать, перетащить окна
  между столами в обзоре, «Move window to desk» в контекстном меню окна,
  «All desks», «Save desk for later», «Saved for later», «Close desk and
  windows», «Combine with…» [S13].
- **Шаблоны.** `kDesksTemplates` в коде по умолчанию выключен, а страница
  справки их не упоминает; в 2022 они были в стабильной 107 [S15]. Для
  15x состояние не подтверждено.
- **Сочетания (подтверждено).** Shift+Search+= — новый стол; Search+[ и
  Search+] — стол слева и справа; Shift+Search+1…8 — перейти на стол;
  Shift+Search+[ или ] — перенести окно; Shift+Search+A — окно на все
  столы [S6][S13].
- **Переключение (подтверждено).** Четыре пальца вбок, жест
  непрерывный: пальцы тянут анимацию, порог начала 5 dp, длина жеста
  420 dp, быстрая анимация 150 мс, обычная 300 мс
  [C:ash/wm/gestures/wm_gesture_handler.cc; C:root_window_desk_switch_animator.cc].
  В Googlebook OS переключение столов одним жестом пока невозможно [S26].

### 2.6. Alt+Tab и жесты

- **Alt+Tab (подтверждено).** Окна по давности, плашка с радиусом 16,
  горизонтальные поля 64, вертикальные 60, промежуток между эскизами 12,
  высота эскиза 256 dp, подпись 40 dp, появление 100 мс, сдвиг контейнера
  120 мс [C:ash/wm/window_cycle/window_cycle_view.cc, ..._item_view.h].
  Вверху переключатель «Current desk / All desks» (настройка
  `AltTabPerDesk`; фокус на нём в коде есть, клавиши не проверял)
  [C:window_cycle_controller.cc; S13]. Alt+Shift+Tab — наоборот; Shift+Alt+Tab открывает самое давнее [S6].
- **Жесты тачпада (подтверждено).** Три пальца вверх — обзор (порог 300
  dp), вниз — выйти; три пальца вбок в обзоре двигают выбор (порог 330 dp);
  четыре пальца вбок — столы. Другое количество пальцев не обрабатывается
  [C:wm_gesture_handler.cc/.h].
- **Планшет.** Жесты от края и hotseat реализованы в `ash/shelf` и
  `ash/wm/gestures/back_gesture`; в кодовых константах — 49 dp для изменения
  разделителя пальцем [C:back_gesture_event_handler.cc]. Остальные числа не
  собирал. Float в планшете: 1/3 ширины, 0,8 высоты.

### 2.7. Прочее

- **PiP.** Радиус 12 dp, окно прилипает к углам, есть сочетание для фокуса
  на PiP; позиционер собирался в `ash/pip` — файл в main перенесён, чисел
  не нашёл [C:chromeos_ui_constants.h; C:accelerator_actions.h].
- **Game Dashboard.** Кнопка в панели игры или Search+G; отображение
  и запись — только Chromebook Plus [S16].
- **Буфер обмена.** Search+V; хранится максимум 5 записей
  [C:ash/clipboard/clipboard_history_util.h; S6].
- **Скриншот и запись.** Панель внизу высотой 64 dp, кнопки 32×32;
  Shift+Ctrl+«Показать окна» (на внешней клавиатуре Ctrl+Shift+F5); режимы
  — весь экран, область, окно; запись WebM или GIF; остановка Search+Shift+X;
  камера, звук, «показывать нажатия» [C:ash/capture_mode/capture_mode_constants.h; S17].
- **Восстановление.** Три варианта: «Always restore», «Ask every time»,
  «Never restore» [S11][S18]. Диалог «Restore apps?» показывается в
  обзоре, см. 2.4.
- **Шпаргалка.** Ctrl+Alt+/ [S6]; приложение «Shortcut customization»
  (с 111 beta) позволяет менять сочетания окон, столов и системы [S19].

### 2.8. Что изменилось с M130 до 15x

Подтверждено слабо: заметки к выпускам ChromeOS 15x в основном
корпоративные (политики, Kiosk) и не говорят об окнах [S14][S20].
Единственное, что нашёл про окна:

- 129 (2024): Welcome Recap и обзор после запуска [S11].
- 128: Snap Groups [S9]. 124: Faster split screen по умолчанию [S8].
- 136: скругление окон вернулось в стабильную [S4].
- 151 (август 2026): исправлены подвисания окон и задержка ввода [S21];
  скругления и снапа нет в списке изменений.
- 152 и 154: для изолированных веб-приложений «unframed» режим и
  `window.setShape()` (окна без рамок и нестандартной формы) [S14][S22].
  К оболочке отношения не имеет.

Я не нашёл подтверждения, что в M130–M156 менялось меню раскладки,
Alt+Tab или обзор. Это не доказательство отсутствия.

### 2.9. Переход на Android (Googlebook OS) и окна

Подтверждено: Googlebook OS — Android с рабочим столом (виджеты и файлы на
рабочем столе, быстрые настройки и уведомления справа вверху,
вертикальная вкладочная панель в Chrome) [S2][S23]. Кнопки окон справа;
F3 — Recents; три пальца вверх — «Recents»; снап хвалят [S23][S24].
В утечке января 2026 стартовая кнопка стояла по центру панели [S25]
(выпускная версия может отличаться). Linux-приложений нет, виртуальные
рабочие столы называют сырыми [S23][S24].
Для HypeDE вывод: ориентироваться на ChromeOS 15x, а не на Googlebook;
окна у них станут разными, а поддержка ChromeOS заявлена до 2034 [S3].

## 3. Сравнение с HypeDE

Обозначения: «=» есть и совпадает, «≠» есть, но отличается, «—» нет.
Объём: м, с, б. Приоритет: О — обязательно, Ж — желательно, П — после альфы.

| Элемент | ChromeOS | HypeDE (файл) | Что сделать | Объём | Прио |
|---|---|---|---|---|---|
| Задержка меню раскладки | 500 мс по наведению, 150 мс по долгому нажатию | ≠ `snap-menu-delay`=2000 (схема, snaplayouts.js) | Поставить 500 и убедиться, что долгое нажатие работает быстрее | м | О |
| Состав меню | Half, Partial, Fullscreen, Float; кнопка 108×72, радиус облака 8 | ≠ шесть схем, радиус 24 (stylesheet `.hypede-snap-menu`) | Показать по умолчанию четыре; остальные схемы за настройкой | с | О |
| Положение кнопки «Развернуть» | Рисует сама рамка | ≠ угадывается: заголовок 50, кнопка 37, опрос указателя каждые 100 мс (snaplayouts.js) | Оставить; цифры подогнать (32/36) после выбора оформления заголовков | с | Ж |
| Анимация открытия | 200 мс, 0,95 → 1, прозрачность | ≠ 0,86, пружина 520 мс (windows.js `OPEN_TIME`) | Сделать профиль «chromeos»: 200 мс, 0,95, EASE_OUT, без пружины, по умолчанию | м | О |
| Анимация закрытия | 200 мс, 0,95, прозрачность | ≠ 200 мс, 0,94 | Подогнать до 0,95 | м | Ж |
| Сворачивание | 200 мс, в значок, EASE_IN_OUT | ≠ 320 мс, «джинн» 460 мс | 200 мс; «джинн» оставить только по настройке | м | О |
| Желе при перетаскивании | Нет | ≠ `window-wobbly`=true | Выключить по умолчанию | м | О |
| Рост окна из значка при запуске | В источниках не нашёл | ≠ 420 мс (windows.js `LAUNCH_TIME`) | Не проверено; оставить, но убрать перелёт | м | Ж |
| Скругление окна | 12 (rounded windows) | = 12 (`window-corner-radius`, corners.js); только для окон без своих скруглений | Ничего. Проверить скругление у GTK/Adwaita-окон (рисуют сами) | — | — |
| Тень | Высота 24 / 12; эквивалент 0 24 24 .24 + 0 0 24 .10 | ≠ активное: размытие 22, сдвиг 6, сила 0,30; неактивное 12/2/0,16 (corners.js) | Сравнить на скриншотах и усилить тень активного окна | м | Ж |
| Кнопки заголовка | Справа, 36×40 (или 32×32), значок 16, без меню | ≠ `appmenu:minimize,maximize,close`; у GTK-окон Adwaita | Убрать `appmenu` из умолчания; общую тему заголовков (gtk.css/libadwaita) отложить | м / б | Ж / П |
| Кнопки заголовка у GTK3 | Те же | = decoration.js зеркалит `button-layout` | Ничего | — | — |
| Float | 1/3 × 0,7, поле 8, прилипание к углам; пункт меню | ≠ 36 % × 42 %, правый нижний угол, поле 16; пункт есть, Super+Z (extras.js) | Размер 1/3 × 0,7, поле 8; прилипание к углу после отпускания | м | Ж |
| Разделитель и Snap Groups | Разделитель 6 dp, связь двух окон, группа в обзоре | — только `edge-tiling` Mutter (схема override) | Замена: проверить связное изменение размера двух плиток Mutter; свой разделитель после альфы | б | П |
| Faster split screen | Подсказка выбора второго окна после прикрепления | — | Показывать выбор окон в свободной половине после Alt+[ / меню | с | Ж |
| Alt+[ / Alt+] | Прикрепить; доли по кругу | = SNAP_WIDTHS 1/2→2/3→1/3 (keyboard.js) | Порядок долей сверить на устройстве | м | Ж |
| Alt+= / Alt+− | Развернуть, свернуть | = (keyboard.js) | Ничего | — | — |
| Alt+Tab | Окна по давности, эскиз 256, «Current/All desks» | ≠ переключатель приложений GNOME (`switch-applications`, `.switcher-list`) | Минимум: Alt+Tab = `switch-windows`; полноценно — свой переключатель | м / б | О / Ж |
| Обзор | Сетка 10/15, заголовки 40 dp, крестик, 300 мс | ≠ обзор GNOME без дока и поиска (overview.js); затемнение 0,28 | Подогнать отступы, заголовки и радиусы CSS; перетаскивание на столы у GNOME есть | с | Ж |
| Панель столов | Превью, «+», до 8, переименование | ≠ миниатюры рабочих областей GNOME, радиус 12; `dynamic-workspaces=true` | Сначала «+» и фиксированное число столов; в дорожной карте пункт уже есть | с | Ж |
| Save desk for later, шаблоны | Есть (шаблоны не подтверждены для 15x) | — | После альфы | б | П |
| Кнопка стола на полке | Есть, меню столов | ≠ кнопка обзора (`shelf-overview-button`) | Добавить кнопку в zero-state позже | с | П |
| Сочетания столов | Search+[ ], Shift+Search+=, Shift+Search+1…8, Shift+Search+[ ] | ≠ только в шпаргалке (keyboard.js) выводятся ключи GNOME | Назначить через override: Super+[ , Super+], Shift+Super+цифры; «новый стол» кодом | м | О |
| Жесты тачпада | 3 вверх — обзор, 3 вбок — выбор в обзоре, 4 вбок — столы | ≠ 4 пальца вверх/вниз — лаунчер/рабочий стол, 3 пальца у GNOME (gestures.js) | Добавить 4 пальца вбок = столы; 4 вверх/вниз оставить как дополнение | с | Ж |
| Режим планшета | Жесты от края, hotseat, split view | ≠ только крупная полка и развёрнутые окна (tablet.js) | Жесты снизу вверх и «назад» от края; остальное позже | б | П |
| PiP | Окно «картинка в картинке», прилипание к углам | — | Эвристика: окно с названием «Picture in picture» → поверх всех, на всех столах, прилипание к углу | м | Ж |
| Game Dashboard | Search+G, запись (Plus) | — | Не нужен | — | П |
| Window cycle (окна одного приложения) | Действия `kCycleSameApp…` (клавиши не проверены) | ≠ `switch-group` GNOME | Проверить клавиши на ChromeOS | м | П |
| Восстановление окон | Always / Ask / Never, обзор с погодой и календарём | ≠ те же три режима, но запрос уведомлением (session.js) | Окно «Restore apps?» оформить как карточку; погода — после альфы | с | П |
| Буфер обмена | Search+V, 5 записей | ≠ Super+V, 25 записей (extras.js) | Оставить; оформление сверить | м | П |
| Скриншот и запись | Панель 64 dp, GIF, Search+Shift+X | ≠ интерфейс скриншота GNOME | Оформить стилем; запись GIF — после альфы | с / б | П |
| Шпаргалка и настройка клавиш | Ctrl+Alt+/, «Shortcut customization» | = Ctrl+Alt+/ и Super+/, редактор в Настройках (keyboard.js) | Ничего | — | — |
| Эскизы окон над значком | В стабильной нет (`kWindowPreviewOnShelf` выключен в коде) | ≠ есть (windowpreviews.js, 400 мс) | Оставить; это добавка HypeDE | — | — |
| Auto-tiling, встряска курсора | Нет в ChromeOS | ≠ tiling.js, shake.js | Оставить выключенными по умолчанию | — | — |

## 4. Источники

Исходники Chromium (ветка main, проверено 24.11.2026): все пути выше под
`https://chromium.googlesource.com/chromium/src/+/refs/heads/main/`.
Для `ui/views/window/caption_button_layout_constants.cc`,
`chromeos/ui/base/chromeos_ui_constants.h` использовался также
`https://raw.githubusercontent.com/chromium/chromium/main/...`.

- S1 https://en.wikipedia.org/wiki/Aluminium_OS
- S2 https://9to5google.com/2026/09/21/googlebook-os-hands-on/
- S3 https://www.thurrott.com/google/342161/google-to-stop-supporting-chromeos-in-2034-but-promises-googlebook-os-upgrade-for-many-devices ; https://betanews.com/article/google-is-ending-support-for-chromeos-earlier-than-previously-announced/
- S4 https://chromeunboxed.com/hooray-chromeos-136-brought-back-rounded-window-corners/
- S5 https://support.google.com/chromebook/answer/177891?hl=en
- S6 https://support.google.com/chromebook/answer/183101?hl=en
- S7 https://chromeunboxed.com/chromeos-pinned-floating-window (Canary, не стабильная)
- S8 https://chromeunboxed.com/another-highly-anticipated-feature-is-here-for-chromeos-124/ ; https://chromeunboxed.com/new-chromeos-120-split-screen-window-snapping-overview-feature
- S9 https://www.thurrott.com/uncategorized/308621/google-releases-chromeos-128-with-snap-groups ; https://chromeos.dev/en/releases/chromeos-128
- S10 https://9to5google.com/2024/09/04/chromeos-128-rolling-out
- S11 https://chromeunboxed.com/welcome-recap-in-chromeos-129-is-a-productivity-game-changer/ ; https://chromeunboxed.com/googlebook-os-is-finally-getting-one-of-my-favorite-chromeos-features/
- S12 https://support.google.com/chromebook/answer/14438762
- S13 https://support.google.com/chromebook/answer/9594869?hl=en
- S14 https://support.google.com/chrome/a/answer/7679408?hl=en
- S15 https://chromeunboxed.com/quietly-google-makes-virtual-desk-templates-available-in-chromeos-107-stable/
- S16 https://blog.google/products-and-platforms/devices/chromebooks/chromebooks-gaming-update/ ; https://chromeos.dev/en/posts/play-more-games-on-chromeos-with-game-dashboard
- S17 https://support.google.com/chromebook/answer/10474268?hl=en
- S18 https://community.acer.com/ru/kb/articles/19550-avtomaticheskoe-vosstanovlenie-prilozheniy-posle-perezapuska-kompyutera-chromebook
- S19 https://support.google.com/chromebook/answer/14803912?hl=en ; https://chromeunboxed.com/chromebook-shortcut-customization-app
- S20 https://support.google.com/chrome/a/answer/10314655?hl=en
- S21 https://chromeunboxed.com/chromeos-151-quick-fix-update-resolves-chromebook-window-stutter-and-input-lag/ ; https://chromeunboxed.com/chromeos-151-rolls-out-with-new-features-and-security-updates/
- S22 https://developer.chrome.com/release-notes/152 ; https://developer.chrome.com/release-notes/154
- S23 https://9to5google.com/2026/10/12/googlebook-os-review/
- S24 https://chromeunboxed.com/i-went-back-to-a-chromebook-and-was-shocked-by-how-much-i-missed-googlebook/
- S25 https://www.androidcentral.com/apps-software/first-look-at-google-android-desktop-interface
- S26 https://www.notebookcheck.net/We-tried-the-new-Googlebook-OS-What-can-it-do-and-what-not.1424310.0.html (цитата из пересказа поисковой выдачи, страницу целиком не открывал)

## 5. Что я не смог подтвердить

- Выпускные заметки ChromeOS 140–153 про окна и столы (страница
  Chrome Enterprise показывала лишь часть записей) — возможны изменения,
  которых я не увидел.
- Сочетание для Float в стабильной ChromeOS и клавиши «Window cycle»
  (`kCycleSameAppWindows…`): таблица умолчаний в main мне не открылась.
- Константы PiP и жесты планшета (`ash/pip`, `ash/shelf`).
- Включены ли «rounded windows» и кнопка стола на полке по умолчанию
  на конкретном устройстве 15x.
- Реальный вид теней и точная кривая открытия окна (проверено по коду,
  не по записи экрана).
- Некоторые утверждения про Googlebook (дата 4 октября, имя) взяты из
  Wikipedia; другие новостные сайты (aluminium-os.in и подобные) я не
  использовал.
