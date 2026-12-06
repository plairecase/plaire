# Шаг 4. Тестовые ролики (2026-12-06)

seed: `57971` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.1 с, 4 планов, цвет cognac, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Your condoms deserve better.» → «Looks like a mini wallet.» → «Holds 2.» → «Your condoms deserve better.»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-06_studio3d_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 23.3 с; слов нет (Whisper); -14.0 LUFS, пик -2.7 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «air.wav» 1.4 с, whoosh «swoosh 1.wav» 1.6 с, flicker «flicker v2.wav» 1.7 с, magnet «gear click.wav» 2.2 с, hit «end hit.wav» 2.2 с, whoosh «soft whoosh 2.wav» 2.7 с, whoosh «swhoosh.wav» 3.4 с, whoosh «soft whoosh 1.wav» 4.6 с
- HyperFrames: склейки по плану найдены 2/3
- попыток: 1 (взята 1-я); луп SSIM: 0.994
- визуально (Claude): —
- проверка: ❌ план: reading_time_ok; подпись instagram похожа на один из последних 10 роликов (0.82 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.82 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.82 ≥ 0.8)

- Пропущены шаблоны (мало исходников): 2026-12-06_studio3d_black: нет кадров: black: нет кадра для бита 3 (open_inside: open_inside)
## Время

- нарезка: 2.7 мин
- рендер: 4.4 мин
- загрузка на Диск: 2.1 мин
- всего: 29.1 мин