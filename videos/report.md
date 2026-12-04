# Шаг 4. Тестовые ролики (2026-12-04)

seed: `84741` (повторить тот же монтаж: run с этим seed)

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
- монтаж по сценарию: мир street_hands 62 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_context (street_hands, cognac, руки bare) → a_fact_single (street_hands, cognac) → loop (studio_paper, cognac)
- тексты: «Condoms, carried right.» → «Hidden magnetic closure.» → «Holds 2. Ultra-slim.» → «Condoms, carried right.»
- 3D: переход t_push_through, 3D-планы нет, финал нет, модель cognac, доля 3D 6 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-04_street_cognac` (premium_product): a_introducing_open → a_context → a_fact_single → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 2 не на долю (не хватило места)
- исходники: 4811470066641041424 2.MP4, IMG_1438.MOV, IMG_8801.MOV
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 21.5 с; слова (Whisper): «1. Dope the Dope the Dope the Dope the Dope the Dope the Dope the Dope the Dope »; -13.9 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 2.wav» 1.5 с, whoosh «sweep.wav» 1.6 с, whoosh «box slide 2.wav» 3.5 с, pop «pop.wav» 4.4 с
- HyperFrames: склейки по плану найдены 3/3; надпись 2 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–1080); надпись 3 «Holds 2. Ultra-slim.» выходит из безопасной зоны (x 0–1076)
- попыток: 1 (взята 1-я); луп SSIM: 0.985
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (68 кадр); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 7.8 с, 4 планов, цвет black, сетка 123 BPM
- монтаж по сценарию: мир street_hands 62 % ✅ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_context (street_hands, black, руки bare) → close_click (street_hands, black, руки bare) → loop (studio_paper, black)
- тексты: «Where do you keep your condoms?» → «In a slim eco-leather case.» → «Hidden magnetic closure.» → «Where do you keep your condoms?»
- 3D: переход t_push_through, 3D-планы нет, финал нет, модель black, доля 3D 6 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.92 с, цена на экране: нет
- сценарий `2026-12-04_street_black` (premium_product): a_introducing_open → a_context → close_click → loop; раскладка L3, анимация words, звук music; замечания монтажа: движение на склейке 2: угол 50.0° ≥ 45° (кадры едут в разные стороны)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; слова (Whisper): «I'm gonna have to go to my eyes, get to see you there I'm gonna hide, I'm gonna »; -14.0 LUFS, пик -4.5 dBTP; SFX: whoosh «soft whoosh 1.wav» 1.7 с, whoosh «sweep.wav» 1.8 с, pop «pop.wav» 4.9 с, magnet «tap.wav» 5.5 с, hit «end hit.wav» 5.5 с
- HyperFrames: склейки по плану найдены 3/3; надпись 2 «In a slim eco-leather case.» выходит из безопасной зоны (x 57–1000); надпись 3 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–907)
- попыток: 1 (взята 1-я); луп SSIM: 0.893
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (76 кадр); план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.84 ≥ 0.8)

## Время

- нарезка: 1.7 мин
- рендер: 3.1 мин
- загрузка на Диск: 4.0 мин
- всего: 17.1 мин