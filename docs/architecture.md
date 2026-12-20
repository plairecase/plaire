# Архитектура автомонтажа Plaire — где что живёт

Короткая карта кода (03.12.2026). Правила стиля — `docs/STYLE_LOCK.md`, работа системы — скилл `plaire-autoedit` (`SKILL.md`).

## Поток одного запуска
```
Google Диск (rclone) → analyze/ (индекс планов) → planner/ (план ролика) → audio/ (музыка + SFX)
   → Remotion (remotion/src, рендер без звука) → mux → qc/ (проверки) → covers/ (обложка) → Диск Done/<дата>/<n>/
```
Запуск — GitHub Actions: `daily.yml` (каждое утро, 2 ролика), `videos.yml` (ручной, в т. ч. `scripts` — ролики по сценарию),
`remove_videos.yml` (убрать папки из Done в корзину), `covers.yml` (тест обложек на архиве), `index.yml`, `archive.yml`, `storyboard.yml`, `check3d.yml`,
`agents_evening.yml` (ИИ-агенты; mode `style` — профиль стиля референсов, `calibrate` — калибровка склеек), `sfx_library.yml` (звуки earshot → `SFX/_earshot_preview`, вручную).
`publish.yml` / `scripts/publish.py` / `scripts/publish_watcher.gs` — публикация, **только читать**.

## Модули
| папка | что |
|---|---|
| `analyze/` | `drive.py` — rclone (скачать, загрузить, убрать папку Done в корзину); `index.py`, `shots.py`, `probe.py` — индекс планов `clips_index.json` (метрики: резкость, яркость, движение, тряска); `vision.py`, `autolabel.py` — разметка зрением (мир, цвет, руки, состояние чехла, действие); `pose3d.py` — поза чехла для 3D-переходов; `style_metrics.py` — стиль ролика в цифрах (склейки, движение, наезды, текст, звук, яркость; без Claude) |
| `planner/` | `templates.py` — шаблоны ежедневных роликов, `Plan`, `seg`, `frames`; `worlds.py` — миры, свежесть отрезков, 3D-переходы `_transition` (проверка посадки IoU ≥ 0.8); `script_video.py` — монтаж по сценарию (сетка долей, тексты, луп, 3D из `visual_pack`); `media.py` — нарезка ffmpeg; `style_bias.py` — длина планов и бонус первому плану по профилю референсов (только при `style.enabled_bonus`) |
| `agents/` | `beats.py` — каталог битов, `need` → проверка плана, типы / серии / темпы / звук; `caster.py` — подбор кадров под биты; `archivist.py`, `similarity.py`, `calibrate.py` — архив роликов и похожесть; `scripts/*.json` — сценарии вручную (этап 2); `style_profile.py` — профиль стиля референсов, сравнение и дрейф; `ref_links.py` — ссылки `Reference/links.txt` → yt-dlp (только для анализа) |
| `audio/` | `music.py` — выбор трека, доли (librosa), сведение музыки и SFX; `mix.py` — SFX-библиотека, сведение, нормализация −14 LUFS / ≤ −1 dBTP; `lyrics.py` — Whisper: что спето в куске трека (мат/откровенное → трек не берём) |
| `remotion/src/` | `Root.tsx` — композиции; `compositions/Video.tsx` — общий ролик (клипы + текст + 3D), `Studio.tsx`; `components/` — `ClipLayer` (план, наезд, переходы, кадрирование), `ScriptText` (текст роликов по сценарию, раскладки L1–L5), `Hook`, `NativeText`, `PriceTag`, `Wordmark`, `EndFrame`, `Case3D` (3D-чехол через `@remotion/three`), `StudioSet` (3D-площадка: циклорама, травертиновый подиум, камни, керамика, латунь, ваза с веткой, лён), `anim.ts`; `brand.ts`, `fonts.ts`, `types.ts` |
| `covers/` | обложки v3 (`docs/covers-v3.md`): `select_frame.py` — кадры ролика и выбор лучшего; `recipe.py` — рецепт C-B-L-G-T-M и уникальность; `segment.py` — маска чехла (rembg birefnet в отдельном процессе + isnet для проверки); `grade.py` — фон/свет/тень вокруг чехла, ΔE; `layout.py` — текст и графика, контраст; `qc.py` — проверки §7; `build.py` — до 3 попыток на ролик; `run.py` — обложки запуска, `covers_index.json`, бюджет; композиция `remotion/src/compositions/CoverStill.tsx` |
| `qc/` | `hf_check.py` — HyperFrames `measure`: склейки и текст на готовом файле (полоса под надпись); `captions.py` — подписи; `storyboard.py` — раскадровка и контактный лист (превью в ветке `autoedit-reports`); `text_check.py` — текст в безопасной зоне, время чтения; `vision_check.py` — проверка зрением |
| `scripts/` | `make_videos.py` — весь конвейер ролика (план → рендер → звук → QC → Диск, manifest, отчёт); `make_studio.py`, `remove_videos.py`, `drive_check.py`; `make_sfx_earshot.py` — звуки earshot для `SFX/_earshot_preview` |
| `tests/` | pytest: сетка битов, луп, подбор кадров, белые списки сценария, звук и т. д. |

## Данные
- В репозитории: `brand.json` (факты, цвета, запреты), `config.json` (папки Диска, расписание, пороги), `texts.json`, `caption_bank.json`.
- На Диске, `_autoedit_state/`: `clips_index.json`, `used.json`, `covers_index.json`, `agents_budget.json`, архив роликов, manifests дня, кэш 3D, `agents/style_metrics.json` + `agents/style_profile.json` (стиль референсов), `agents/reference_links.json` (ссылки), `style_drift.json` (дрейф 14 дней). Писать можно только в `Done` и `_autoedit_state` (исключение — новые файлы в `SFX/_earshot_preview` по кнопке).
- Превью для владельца — ветка `autoedit-reports` (картинки и отчёты, без роликов).
