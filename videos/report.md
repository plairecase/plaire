# Шаг 4. Тестовые ролики (2026-12-04)

seed: `96385` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.4 с, 4 планов, цвет cognac, сетка 129 BPM
- монтаж по сценарию: мир street_hands 62 % ❌ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_context (street_hands, cognac, руки bare) → a_fact_single (street_hands, cognac) → loop (studio_paper, cognac)
- тексты: «Stop carrying condoms loose.» → «Hidden magnetic closure.» → «Holds 2. Ultra-slim.» → «Stop carrying condoms loose.»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.78 с, цена на экране: нет
- сценарий `2026-12-04_street3_cognac` (premium_product): a_introducing_open → a_context → a_fact_single → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-переход не попал в кадр B — заменён склейкой; движение на склейке 2: угол 79.3° ≥ 45° (кадры едут в разные стороны)
- исходники: 4811470066641041424 2.MP4, IMG_1444.MOV, IMG_8801.MOV
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 21.9 с; слов нет (Whisper); -14.0 LUFS, пик -6.2 dBTP; SFX: whoosh «box slide 2.wav» 1.8 с, whoosh «soft whoosh 1.wav» 4.6 с
- HyperFrames: склейки по плану найдены 3/3; надпись 2 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–1080); надпись 3 «Holds 2. Ultra-slim.» выходит из безопасной зоны (x 0–1080)
- попыток: 3 (взята 3-я); луп SSIM: 0.995
- визуально (Claude): —
- проверка: ❌ план: world_consistency; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.80 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.83 ≥ 0.8)

## 02_script_organic
- organic, 7.6 с, 5 планов, цвет black, сетка 126 BPM
- монтаж по сценарию: мир street_hands 44 % ❌ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_context (street_hands, black, руки bare) → close_click (street_hands, black, руки bare) → a_fact_single (studio_paper, black) → loop (studio_paper, black)
- тексты: «A home for your condoms.» → «Midnight Black eco-leather.» → «Hidden magnetic closure.» → «Holds 2. Ultra-slim.» → «A home for your condoms.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.9 с, цена на экране: нет
- сценарий `2026-12-04_street3_black` (premium_product): a_introducing_open → a_context → close_click → a_fact_single → loop; раскладка L1, анимация words, звук music; замечания монтажа: motion: удар акцента надписи 3 не на долю (не хватило места)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.4 LUFS, пик -1.5 dBTP; SFX: whoosh «box slide 1.wav» 1.8 с, magnet «click.wav» 4.4 с, hit «end hit.wav» 4.4 с, whoosh «air.wav» 4.8 с, whoosh «swhoosh.wav» 5.1 с, magnet «click.wav» 5.7 с, hit «end hit.wav» 5.7 с
- HyperFrames: склейки по плану найдены 4/4; надпись 2 «Midnight Black eco-leather.» выходит из безопасной зоны (x 0–1072); надпись 3 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–793)
- попыток: 1 (взята 1-я); луп SSIM: 0.828
- визуально (Claude): —
- проверка: ❌ луп разорван (SSIM 0.83 < 0.85); план: world_consistency; план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.82 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.80 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.80 ≥ 0.8)

## Время

- нарезка: 6.6 мин
- рендер: 8.6 мин
- загрузка на Диск: 2.9 мин
- всего: 27.1 мин