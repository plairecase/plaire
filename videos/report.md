# Шаг 4. Тестовые ролики (2026-12-04)

seed: `12822` (повторить тот же монтаж: run с этим seed)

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
- organic, 10.0 с, 4 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Your wallet crushes condoms.» → «Cognac Brown eco-leather.» → «Two condoms. One slim case.» → «Your wallet crushes condoms.»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель cognac, доля 3D 6 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 3.76 с, цена на экране: нет
- сценарий `2026-12-04_studio3d_cognac_tt` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 2 не на долю (не хватило места); motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796313147311», 96 BPM, с 10.0 с; слов нет (Whisper); -14.2 LUFS, пик -1.0 dBTP; SFX: whoosh «air.wav» 2.2 с, whoosh «swoosh 1.wav» 2.4 с, magnet «gear click.wav» 2.8 с, hit «end hit.wav» 2.8 с, whoosh «soft whoosh 1.wav» 4.9 с, pop «pop.wav» 5.6 с
- HyperFrames: склейки по плану найдены 3/3, лишние склейки/вспышки на 2.27 с
- попыток: 1 (взята 1-я); луп SSIM: 0.996
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (101 кадр); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.86 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (0.83 ≥ 0.8)

## 02_script_organic
- organic, 7.1 с, 4 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Stop carrying condoms loose.» → «Looks like a mini wallet.» → «Holds 2. Hidden magnet.» → «Stop carrying condoms loose.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель black, доля 3D 12 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-04_studio3d_black_tt` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music; замечания монтажа: motion: удар акцента надписи 2 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 23.3 с; слов нет (Whisper); -14.0 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 2.wav» 1.4 с, whoosh «swoosh 2.wav» 1.6 с, magnet «click.wav» 2.2 с, hit «end hit.wav» 2.2 с, whoosh «air.wav» 3.5 с, pop «pop.wav» 4.4 с
- HyperFrames: склейки по плану найдены 2/3; надпись 1 «Stop carrying condoms loose.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.997
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (76 кадр); план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 03_script_organic
- organic, 7.1 с, 4 планов, цвет cognac, сетка 136 BPM
- монтаж по сценарию: мир street_hands 62 % ❌ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_context (street_hands, cognac, руки bare) → a_fact_single (street_hands, cognac) → loop (studio_paper, cognac)
- тексты: «Stop carrying condoms loose.» → «Hidden magnetic closure.» → «Holds 2. Ultra-slim.» → «Stop carrying condoms loose.»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-04_street3_cognac` (premium_product): a_introducing_open → a_context → a_fact_single → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: движение на склейке 2: угол 67.4° ≥ 45° (кадры едут в разные стороны)
- исходники: 4811470066641041424 2.MP4, IMG_1438.MOV, IMG_8801.MOV
- звук: музыка «ssstik.io_1796313378281», 144 BPM, с 6.8 с; слов нет (Whisper); -14.2 LUFS, пик -1.0 dBTP; SFX: whoosh «air.wav» 1.4 с, whoosh «swoosh 1.wav» 1.6 с, magnet «tap.wav» 2.2 с, hit «end hit.wav» 2.2 с, whoosh «air.wav» 4.3 с
- HyperFrames: склейки по плану найдены 3/3; надпись 2 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–1080); надпись 3 «Holds 2. Ultra-slim.» выходит из безопасной зоны (x 0–1080)
- попыток: 1 (взята 1-я); луп SSIM: 0.992
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (89 кадр); визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; план: world_consistency; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## 04_script_organic
- organic, 7.6 с, 5 планов, цвет black, сетка 126 BPM
- монтаж по сценарию: мир street_hands 44 % ❌ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_context (street_hands, black, руки bare) → close_click (street_hands, black, руки bare) → a_fact_single (studio_paper, black) → loop (studio_paper, black)
- тексты: «A home for your condoms.» → «Midnight Black eco-leather.» → «Hidden magnetic closure.» → «Holds 2. Ultra-slim.» → «A home for your condoms.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.9 с, цена на экране: нет
- сценарий `2026-12-04_street3_black` (premium_product): a_introducing_open → a_context → close_click → a_fact_single → loop; раскладка L1, анимация words, звук music
- исходники: 6796620381629818176.MP4, IMG_1384.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.6 LUFS, пик -1.2 dBTP; SFX: whoosh «soft whoosh 2.wav» 1.8 с, magnet «gear click.wav» 4.4 с, hit «end hit.wav» 4.4 с, whoosh «soft whoosh 2.wav» 4.8 с, whoosh «sweep.wav» 5.1 с, magnet «tap.wav» 5.7 с, hit «end hit.wav» 5.7 с
- HyperFrames: склейки по плану найдены 4/4; надпись 2 «Midnight Black eco-leather.» выходит из безопасной зоны (x 0–1072)
- попыток: 1 (взята 1-я); луп SSIM: 0.93
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 4 не на долю (183 кадр); с роликом 02_script_organic общих отрезков 2 > 1; визуальный пакет отличается от 02_script_organic меньше чем в 3 полях; план: world_consistency; план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.80 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.80 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## Время

- нарезка: 9.0 мин
- рендер: 18.0 мин
- загрузка на Диск: 4.2 мин
- всего: 44.0 мин