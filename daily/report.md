# Шаг 4. Тестовые ролики (2026-12-14)

seed: `3638` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.6 с, 4 планов, цвет cognac, сетка 126 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Condoms, carried right.» → «Looks like a mini wallet.» → «Holds 2. Hidden magnet.» → «Condoms, carried right.»
- 3D: переход t_spiral, 3D-планы нет, финал нет, модель cognac, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.86 с, цена на экране: нет
- сценарий `2026-12-14_studio3d_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.6 LUFS, пик -1.5 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «soft whoosh 1.wav» 1.5 с, whoosh «swhoosh.wav» 1.8 с, flicker «digital.wav» 1.9 с, magnet «tap.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «swhoosh.wav» 3.6 с, hit «hit 808.wav» 3.8 с, whoosh «soft whoosh 2.wav» 5.0 с
- HyperFrames: склейки по плану найдены 2/2; надпись 1 «Condoms, carried right.» выходит из безопасной зоны (x 99–604)
- попыток: 1 (взята 1-я); луп SSIM: 0.974
- визуально (Claude): —
- проверка: ✅
- обложка: cover: failed — C4-B2-L2-G1-T4-M2 [IMG_1444.MOV@2.24]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.81 ≥ 0.75; C3-B3-L1-G1-T3-M3 [IMG_1444.MOV@2.24]: pHash близко к обложке 0

## 02_script_organic
- organic, 7.8 с, 4 планов, цвет black, сетка 123 BPM
- монтаж по сценарию: мир gloves 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → close_click (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Your wallet crushes condoms.» → «Holds 2.» → «Hidden magnetic closure.» → «Your wallet crushes condoms.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.95 с, цена на экране: нет
- сценарий `2026-12-14_gloves_story_black` (premium_product): a_introducing_open → a_fact_single → close_click → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1796312943901», 123 BPM, с 4.1 с; слова (Whisper): «Я скажу с ума, не мало, мало, мало, мало, мало, мало, мало, тебя, знаю я с ума, »; -14.0 LUFS, пик -2.7 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «swoosh 1.wav» 1.8 с, hit «end hit.wav» 1.9 с, pop «pop.wav» 2.4 с, whoosh «swoosh 2.wav» 3.7 с, hit «end hit.wav» 3.9 с, whoosh «soft whoosh 1.wav» 4.6 с, magnet «gear click.wav» 5.0 с, hit «end hit.wav» 5.0 с
- HyperFrames: склейки по плану найдены 3/3; надпись 4 «Your wallet crushes condoms.» выходит из безопасной зоны (x 0–1080)
- попыток: 1 (взята 1-я); луп SSIM: 0.884
- визуально (Claude): —
- проверка: ✅
- обложка: cover: failed — нет годного кадра (отсеяно — нет места под текст: 11, чехол у края кадра: 10, чехол по цвету цельный на 55%: 1, кадр уже был на обложке: 1, чехол 6.6% кадра — мелко: 1)

## Время

- нарезка: 7.4 мин
- рендер: 6.7 мин
- обложки: 8.8 мин
- загрузка на Диск: 4.9 мин
- всего: 45.9 мин