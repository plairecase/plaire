# Шаг 4. Тестовые ролики (2026-12-03)

seed: `12980` (повторить тот же монтаж: run с этим seed)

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
- organic, 9.7 с, 4 планов, цвет cognac, сетка 123 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_hero_show_footage (studio_paper, cognac) → a_hero_show_3d (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Ultra-slim condom case.» → «Look inside.» → «Hidden magnetic closure. / Eco-leather.» → «Ultra-slim condom case.»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 30 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.92 с, цена на экране: нет
- сценарий `TEST_apple_studio_apple` (premium_product): a_introducing_open → a_hero_show_footage → a_hero_show_3d → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312943901», 123 BPM, с 4.1 с; -14.0 LUFS, пик -4.4 dBTP; SFX: whoosh «box slide 2.wav» 1.9 с, whoosh «box slide 1.wav» 4.3 с
- попыток: 1 (взята 1-я); луп SSIM: 0.993
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 9.7 с, 4 планов, цвет cognac, сетка 123 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_hero_show_footage (studio_paper, cognac) → a_hero_show_3d (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Ultra-slim condom case.» → «Look inside.» → «Hidden magnetic closure. / Eco-leather.» → «Ultra-slim condom case.»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.92 с, цена на экране: нет
- сценарий `TEST_apple_studio_native` (premium_product): a_introducing_open → a_hero_show_footage → a_hero_show_3d → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; -14.0 LUFS, пик -5.2 dBTP; SFX: whoosh «air.wav» 1.9 с, whoosh «air.wav» 4.3 с
- попыток: 1 (взята 1-я); луп SSIM: 0.982
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 03_script_organic
- organic, 8.2 с, 4 планов, цвет cognac, сетка 117 BPM
- монтаж по сценарию: мир street_hands 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: problem_hook (street_hands, cognac, руки bare) → slow_open (street_hands, cognac, руки bare) → a_context (street_hands, cognac) → loop (street_hands, cognac, руки bare)
- тексты: «Still in your wallet?» → «Hidden magnetic closure.» → «Ultra-slim. / Eco-leather.» → «Still in your wallet?»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.04 с, цена на экране: нет
- сценарий `TEST_apple_street_apple` (problem_solution): problem_hook → slow_open → a_context → loop; раскладка L3, анимация words, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: -6741131299191009673.MP4, 4811470066641041424 2.MP4, IMG_8801.MOV
- звук: музыка «ssstik.io_1796312702902», 118 BPM, с 0.0 с; -14.1 LUFS, пик -2.8 dBTP; SFX: whoosh «box slide 1.wav» 2.0 с, whoosh «box slide 1.wav» 4.0 с
- попыток: 1 (взята 1-я); луп SSIM: 0.975
- визуально (Claude): —
- проверка: ❌ пресеты текста отличаются от 02_script_organic меньше чем 3 (Apple motion §3.1); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 04_script_organic
- organic, 10.8 с, 4 планов, цвет cognac, сетка 89 BPM
- монтаж по сценарию: мир street_hands 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: problem_hook (street_hands, cognac) → slow_open (street_hands, cognac, руки bare) → a_context (street_hands, cognac, руки bare) → loop (street_hands, cognac)
- тексты: «Still in your wallet?» → «Hidden magnetic closure.» → «Ultra-slim. / Eco-leather.» → «Still in your wallet?»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.7 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.7 с, цена на экране: нет
- сценарий `TEST_apple_street_native` (problem_solution): problem_hook → slow_open → a_context → loop; раскладка L3, анимация words, звук music
- исходники: -6741131299191009673.MP4, 4811470066641041424 2.MP4, IMG_8801.MOV
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 10.6 с; -14.0 LUFS, пик -5.4 dBTP; SFX: whoosh «air.wav» 2.6 с, whoosh «soft whoosh 2.wav» 5.3 с
- попыток: 1 (взята 1-я); луп SSIM: 0.984
- визуально (Claude): —
- проверка: ❌ пресеты текста отличаются от 02_script_organic меньше чем 3 (Apple motion §3.1); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 05_script_organic
- organic, 10.0 с, 4 планов, цвет black, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 75 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_match_cut_pair (street_hands, black, руки bare) → loop (studio_paper, black)
- тексты: «Black. Slim. / Yours.» → «Hidden magnetic closure.» → «Ultra-slim. / Eco-leather.» → «Black. Slim. / Yours.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `TEST_apple_mix_apple` (premium_product): a_introducing_open → open_inside → a_match_cut_pair → loop; раскладка L1, анимация reveal, звук music
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; -14.0 LUFS, пик -3.7 dBTP; SFX: magnet «shutter clicks 1.wav» 3.9 с, whoosh «box slide 1.wav» 4.9 с
- попыток: 1 (взята 1-я); луп SSIM: 0.995
- визуально (Claude): —
- проверка: ❌ визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальный пакет отличается от 02_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 06_script_organic
- organic, 7.1 с, 4 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 75 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_match_cut_pair (street_hands, black, руки bare) → loop (studio_paper, black)
- тексты: «Black. Slim. / Yours.» → «Hidden magnetic closure.» → «Ultra-slim. / Eco-leather.» → «Black. Slim. / Yours.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.76 с, цена на экране: нет
- сценарий `TEST_apple_mix_native` (premium_product): a_introducing_open → open_inside → a_match_cut_pair → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796312766440», 136 BPM, с 0.0 с; -14.0 LUFS, пик -6.1 dBTP; SFX: magnet «gear click.wav» 2.7 с
- попыток: 1 (взята 1-я); луп SSIM: 0.996
- визуально (Claude): —
- проверка: ❌ визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальный пакет отличается от 02_script_organic меньше чем в 3 полях; пресеты текста отличаются от 02_script_organic меньше чем 3 (Apple motion §3.1); пресеты текста отличаются от 03_script_organic меньше чем 3 (Apple motion §3.1); пресеты текста отличаются от 04_script_organic меньше чем 3 (Apple motion §3.1); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 6.8 мин
- рендер: 8.2 мин
- всего: 27.3 мин