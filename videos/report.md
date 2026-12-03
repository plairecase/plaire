# Шаг 4. Тестовые ролики (2026-12-03)

seed: `6807` (повторить тот же монтаж: run с этим seed)

## Индекс
- годных планов: 21
- по сценам: street 6, hands 7, pocket_bag 0, wallet_before 0, studio 6, indoor_lifestyle 0, other 0
- по мирам: street_hands 7, studio_paper 7, gloves 6, packaging 1
- открытый чехол, видно 2 шт.: 0
- оба цвета в кадре: 0

## Что доснять (fix-01)
1. Рука достаёт чехол из кармана джинсов / куртки — 3–5 с, 2–3 дубля.
2. Чехол кладут в сумку / клатч — 3–5 с.
3. Улица вечером: чехол в руке, город на фоне (боке) — 3–5 с.
4. Презерватив в обычном кошельке, мятая упаковка крупно — 3–5 с.
5. Открытие магнита рукой крупно, со звуком щелчка (60 fps) — 2–3 с.
6. Чехол сбоку на уровне стола (показать толщину) — 3 с.
7. Открытый чехол, внутри видны оба презерватива, чехол целиком в кадре (fix-03).
Все кадры — без фильтров, вертикально или 4K горизонтально, чехол в фокусе.

## 01_script_organic
- organic, 10.4 с, 5 планов, цвет black, сетка 92 BPM
- fix-03: мир gloves 100 %, смен мира None ✅ · руки ✅ · цвет ✅ · текст = план ❌ · внутри в первые 3 с ❌
- планы: gift_question (gloves, black, руки gloves) → reveal (gloves, black, руки gloves) → close_click (gloves, black, руки gloves) → asmr_click (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Gift for him? / Sound on.» → «Slides right in.» → «Hidden magnet. / Hear that?» → «Eco-leather.» → «Gift for him? / Sound on.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.97 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.61 с, цена на экране: нет
- сценарий `2026-12-03_m1` (gift_asmr_behind): gift_question → reveal → close_click → asmr_click → loop; раскладка L3, анимация slide_up, звук source
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: ⚠️ без музыки (папка Music пустая); -18.0 LUFS, пик 0.1 dBTP; SFX: click «gear click.wav» 1.0 с, click «phone tap 3.wav» 2.9 с, click «phone tap 3.wav» 5.2 с, click «shutter clicks 2.wav» 7.5 с
- попыток: 1 (взята 1-я); луп SSIM: 0.94
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 7.8 с, 4 планов, цвет cognac, сетка 123 BPM
- fix-03: мир studio_paper 100 %, смен мира None ✅ · руки ✅ · цвет ✅ · текст = план ❌ · внутри в первые 3 с ❌
- планы: objection_text (studio_paper, cognac) → answer (studio_paper, cognac) → answer (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Why not a wallet?» → «This keeps it flat.» → «Hidden magnet. / Ultra-slim.» → «Why not a wallet?»
- 3D: переход t_drop_in, 3D-планы нет, финал нет, модель cognac, доля 3D 6 %
- проверки: первая склейка 1.47 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.95 с, цена на экране: нет
- сценарий `2026-12-03_m2` (problem_solution): objection_text → answer → answer → loop; раскладка L4, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; -14.0 LUFS, пик -5.6 dBTP; SFX: click «phone tap 4.wav» 1.0 с, whoosh «soft whoosh 2.wav» 3.3 с, whoosh «box slide 1.wav» 5.3 с
- попыток: 1 (взята 1-я); луп SSIM: 0.995
- визуально (Claude): —
- проверка: ❌ тот же шаблон, что в 01_script_organic; 3D-переход не попал в план B (IoU 0.617 < 0.8 или угол > 5°); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 4.1 мин
- рендер: 1.9 мин
- загрузка на Диск: 2.1 мин
- всего: 14.0 мин