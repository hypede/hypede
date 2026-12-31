# Ноябрьский аудит: что осталось

Сверка `docs/research/chromeos-gap-2026-11.md` с веткой `pycodder/brave-ptolemy-jrwvtx` на 12 декабря 2026.

Почти всё из списка P0/P1 сделано: `battery-lite='saver'`, приветствие только при первом входе, снег выключен, звуки блокировки за ключом `lock-sounds`, override тачпада и масштаба, процент заряда, шрифт Google Sans Flex в CSS, тема значков без Breeze, `iconplate.js`, `osd.js`, `traycount.js`, `gestures.js`, звуки зарядки, автоэкономия и радиус окон 16.

Не сделано или сделано не до конца:

| Пункт аудита | Сейчас | Файл |
|---|---|---|
| Анимации без пружин и «отскока» | Часы экрана блокировки появляются с `EASE_OUT_BACK` | `shell/extension/hypede-shell@hypede.dev/lockscreen.js:622` |
| Убрать пружины | `spring()` и `springAt()` больше никто не вызывает, используется только `stopSpring` | `spring.js`, `windows.js:15` |
| Удалить `hypede-type` и `hypede-swoosh` | В оболочке не играют, но всё ещё генерируются и ставятся | `tools/gen-sounds.py:317`, `:324` |
| Карточка поддержки выключена по умолчанию (P0) | `show-support-card` по умолчанию `true` | схема `dev.hypede.settings` |
| Остров не на полке по умолчанию | `island-position` по умолчанию `'shelf'` | `data/schemas/dev.hypede.shell.gschema.xml` |
