# brass-orchestration

Agent skill для переложений и аранжировок для медных, проверки партитур и выпуска партий в MusicXML/MXL. Точка входа — [SKILL.md](SKILL.md). Методика отделяет музыкальное проектирование, сверку источника, исполнительскую применимость и приёмку.

**PASS анализатора не доказывает музыкальное качество или готовность партий.** Авторскую музыку не переписывают ради нулевого счётчика предупреждений.

## Маршрут

MusicXML правится скриптами; визуальная проверка агента — превью Verovio (`scripts/render_preview.py`, SVG/PNG); печать, гравировка и звук — владелец в Sibelius + NotePerformer (перед сдачей — `scripts/sibelius_ready.py`). MuseScore не используется (решение владельца 30.11.2026).

## Справочники

- [library.md](references/library.md) — локальная библиотека, OCR-поиск, какая книга и карточка для чего, права.
- [brief.md](references/brief.md), [ensemble-profile.md](references/ensemble-profile.md) — регистры, транспозиция, дыхание, фактура, состав.
- [arrangement-workflow.md](references/arrangement-workflow.md) — от задания к мастеру; [rhythm-and-coupures.md](references/rhythm-and-coupures.md) — такт, подпись значения, купюры.
- [validation-and-delivery.md](references/validation-and-delivery.md), [sibelius-handoff.md](references/sibelius-handoff.md) — проверки, приёмка, передача в Sibelius.
- [master-surgery.md](references/master-surgery.md), [source-comparison.md](references/source-comparison.md), [notation-quirks.md](references/notation-quirks.md) — точечная правка, сверка с источником, правила записи.
- [REPERTOIRE.md](references/REPERTOIRE.md), [sources.md](references/sources.md) — репертуар и внешние источники; [environment.md](references/environment.md) — команды и тесты.

## Проверка

Python 3.12+; lxml нужен `check_delivery.py`, `compare_scores.py`, `split_part.py`; Verovio — превью; Playwright с Chromium — PNG. Зависимости в runtime Hermes не устанавливать.

```bash
python -m unittest discover -s scripts/tests -v
python scripts/library_catalog.py --root /path/to/orchestration-library --check
python scripts/validate_brass.py --write-demo demo.musicxml
python scripts/validate_brass.py demo.musicxml --level amateur --json   # rc=1: 2 ошибки, 9 предупреждений
python scripts/make_parts.py score.musicxml --out parts
```

## Установка и библиотека

На машине владельца канон — `C:/Users/IAI/.agents/skills/brass-orchestration`; Hermes подключает его через `skills.external_dirs`. Этот репозиторий — зеркало методики и кода. На другом хосте настроить путь к своей копии; Windows-пути буквально не переносить.

Библиотека отдельно: `ORCH_LIBRARY` или `~/Documents/orchestration-library`. Книги, OCR, сетевые тексты и партитуры в репозиторий не входят. Наличие на IMSLP/WIMA не означает public domain конкретного переложения или редакции; права проверяются отдельно.
