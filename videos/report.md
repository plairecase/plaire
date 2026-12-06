# Шаг 4. Тестовые ролики (2026-12-06)

seed: `67252` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.8 с, 4 планов, цвет cognac, сетка 123 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Condoms, carried right.» → «Ultra-slim eco-leather.» → «Two condoms. One slim case.» → «Condoms, carried right.»
- 3D: переход t_toss, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.92 с, цена на экране: нет
- сценарий `smooth_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312943901», 123 BPM, с 4.1 с; слова (Whisper): «Я скажу с ума, не мало, мало, мало, мало, мало, мало, мало, тебя, знаю я с ума, »; -14.0 LUFS, пик -1.8 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «air.wav» 1.5 с, whoosh «swoosh 2.wav» 1.8 с, flicker «flicker v1 a.wav» 1.9 с, magnet «gear click.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «soft whoosh 1.wav» 3.1 с, whoosh «swhoosh.wav» 3.7 с, hit «end hit.wav» 3.9 с, whoosh «air.wav» 5.1 с
- HyperFrames: склейки по плану найдены 2/3; надпись 2 «Ultra-slim eco-leather.» видна в 3 строки (или фон пёстрый); надпись 3 «Two condoms. One slim case.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.993
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.92 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## 02_script_organic
- organic, 7.4 с, 4 планов, цвет black, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Your wallet crushes condoms.» → «Hidden magnetic closure.» → «Holds 2.» → «Your wallet crushes condoms.»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.86 с, цена на экране: нет
- сценарий `smooth_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 29.8 с; слов нет (Whisper); -14.8 LUFS, пик -1.5 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «soft whoosh 1.wav» 1.4 с, whoosh «swhoosh.wav» 1.7 с, flicker «flicker v1 a.wav» 1.8 с, magnet «click.wav» 2.3 с, hit «end hit.wav» 2.3 с, whoosh «soft whoosh 2.wav» 2.9 с, whoosh «swoosh 1.wav» 3.5 с, hit «end hit.wav» 3.7 с, pop «pop.wav» 4.1 с
- HyperFrames: склейки по плану найдены 2/3
- попыток: 1 (взята 1-я); луп SSIM: 0.995
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (0.90 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.95 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.81 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.85 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## Время

- нарезка: 4.5 мин
- рендер: 9.4 мин
- загрузка на Диск: 0.4 мин
- всего: 25.3 мин