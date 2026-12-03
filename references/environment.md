# Окружение и проверяемые команды

## Windows 11 — проверено 30.11.2026 (базовые команды 24.11.2026)

Python `C:/Users/IAI/AppData/Local/Programs/Python/Python312/python.exe`: 3.12.10, lxml 6.1.3, pymupdf, Playwright с Chromium `ms-playwright/chromium-1234`; `verovio` 6.4.1 (решение владельца 30.11.2026, колесо 5,86 МБ, зависимостей нет). MuseScore не используется. На другом хосте проверить пути заново. Пакеты не устанавливать в runtime Hermes.

```bash
PY='C:/Users/IAI/AppData/Local/Programs/Python/Python312/python.exe'
SK='C:/Users/IAI/.agents/skills/brass-orchestration'
"$PY" -c 'import sys,lxml,pymupdf,verovio; print(sys.version); print(lxml.__version__); print(pymupdf.__file__)'
"$PY" "$SK/scripts/library_catalog.py" --root C:/Users/IAI/Documents/orchestration-library --check
```

В Bash цитировать пробелы; native-программы получают пути `C:/...`, не `/c/...`. Рабочие файлы — в проекте, временные — в scratch Hermes. Не называть скрипты `json.py`, `inspect.py`, `xml.py`.

`pip` в этой среде не ходит через SOCKS-прокси (`Missing dependencies for SOCKS support`): колесо скачивать `curl` по адресу из `https://pypi.org/pypi/<пакет>/<версия>/json` и ставить из файла с `--no-deps`.

## Самотест

В новом рабочем каталоге, не в библиотеке:

```bash
"$PY" "$SK/scripts/validate_brass.py" --write-demo demo.musicxml
"$PY" "$SK/scripts/validate_brass.py" demo.musicxml --level amateur --json
```

Ожидание: rc=1, ровно 2 errors и 9 warnings. Это намеренно плохая фикстура, не музыка для исполнения. Текстовый режим печатает REJECT; JSON не содержит отдельного поля verdict. Не ставить `&&` после ожидаемого rc=1 для следующей проверки. Сохранять stdout и код возврата отдельно; не подавлять любые ошибки через `|| true`.

```bash
"$PY" -m unittest discover -s "$SK/scripts/tests" -v
"$PY" -c "import pathlib,py_compile; [py_compile.compile(str(p),doraise=True) for p in pathlib.Path(r'$SK/scripts').rglob('*.py')]"
```

`py_compile` создаёт `__pycache__`: не включать в коммит/зеркало. Негативные тесты — только на временных фикстурах. Каталогизатор поддерживает Python 3.12+: не использовать `ntpath.isreserved`, появившийся лишь в 3.13. Прогонять тесты именно документированным интерпретатором, а не только более новым runtime Hermes. На Windows тест реального symlink может быть skipped из-за WinError 1314; это ограничение тестирования указывать отдельно, а не считать подтверждением защиты на настоящей ссылке. Реальный junction проверять отдельной временной фикстурой: он доступен без привилегии symlink. Проверять также junction в предках корня до resolve и исключения генерируемых файлов с другим регистром имени; иначе каталог способен включить собственный хеш.

Тесты (проверено 03.12.2026): 57, один skipped (реальный symlink, WinError 1314); `"$PY" "$SK/scripts/check_rhythm.py" demo.musicxml` на демо выше даёт `0 issue(s)` и `RESULT PASS`. Без тестов остаются `check_delivery.py`, `compare_scores.py`, `voice_quintet.py`.

## Генерация, партии и превью

```bash
"$PY" "$SK/scripts/voice_quintet.py" --prog 'Bb,Eb,F,Bb' --bars 2 --rests 3,6 --out score.musicxml
"$PY" "$SK/scripts/validate_brass.py" score.musicxml --level amateur --json
"$PY" "$SK/scripts/make_parts.py" score.musicxml --out parts
"$PY" "$SK/scripts/render_preview.py" score.musicxml                 # <имя>.preview/page-NN.svg + .png
"$PY" "$SK/scripts/render_preview.py" score.musicxml --part P1 --zoom 3   # P1–P5; квинтет умещается в одну страницу
"$PY" "$SK/scripts/render_preview.py" score.musicxml --svg-only
"$PY" "$SK/scripts/sibelius_ready.py" score.musicxml                 # rc=1, если партия без описания инструмента
"$PY" "$SK/scripts/sibelius_ready.py" score.musicxml --write sibelius/copy.musicxml   # rc=1, если в копии осталось NOT OK/UNRESOLVED/PRESERVED INCOMPLETE
```

Проверено 30.11.2026: демо и квинтет рендерятся в одну страницу за десятки миллисекунд, PNG одной страницы — около секунды; ключи транспонирующих партий на превью верные. Страница превью — это вёрстка Verovio, не печатная страница: PDF, перевороты и звук агент не делает, их принимает владелец в своём редакторе. SVG — самодостаточные пути без шрифтов; PNG требует Playwright и Chromium (без них rc=2, SVG остаются). PyMuPDF эти SVG не растеризует — даёт пустой лист. Перед рендером скрипт удаляет из каталога свои старые `page-NN.svg/.png`; без Verovio — сообщение `VEROVIO MISSING`, rc=1.

Логику legacy-инструментов `compare_scores.py` и `check_delivery.py` при обновлении методики не менять; их ограничения перечислены в `references/validation-and-delivery.md`.

PDF не является редактируемым нотным источником этого конвейера; OMR — отдельный процесс со сверкой.

## Подключение к Hermes без копии

Канон — `.agents/skills/brass-orchestration`. Штатный `skills.external_dirs` может указывать прямо на каталог одного скилла. Перед изменением прочитать текущее значение и добавить путь, не затереть другие. Менять через `hermes config set`; затем `skill_view(name='brass-orchestration')` должен вернуть канонический skill_dir. Не подключать весь каталог или чужой профиль ради одного скилла.
