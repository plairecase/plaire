# Шаг 4. Тестовые ролики (2026-12-13)

seed: `13760` (повторить тот же монтаж: run с этим seed)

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
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Your condoms deserve better.» → «Hidden magnetic closure.» → «Two condoms. One slim case.» → «Your condoms deserve better.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-13_studio3d_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796313378281», 144 BPM, с 5.0 с; слова (Whisper): «ҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚҚ»; -14.3 LUFS, пик -1.0 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «soft whoosh 1.wav» 1.4 с, whoosh «swoosh 1.wav» 1.6 с, flicker «flicker v1 b.wav» 1.7 с, magnet «click.wav» 2.2 с, hit «end hit.wav» 2.2 с, whoosh «swoosh 1.wav» 3.3 с, hit «end hit.wav» 3.5 с, whoosh «air.wav» 4.2 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.996
- визуально (Claude): —
- проверка: ✅
- обложка: cover: failed — C4-B2-L2-G1-T4-M2 [IMG_1444.MOV@2.41]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.82 ≥ 0.75; C3-B3-L1-G1-T3-M3 [IMG_1444.MOV@2.41]: pHash близко к обложке 0

## 02_script_organic
- organic, 7.4 с, 4 планов, цвет black, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Where do you keep your condoms?» → «Ultra-slim eco-leather.» → «Holds 2. Hidden magnet.» → «Where do you keep your condoms?»
- 3D: переход t_tumble, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.86 с, цена на экране: нет
- сценарий `2026-12-13_studio3d_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 23.7 с; слов нет (Whisper); -14.0 LUFS, пик -6.2 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.3 с, whoosh «air.wav» 1.4 с, whoosh «sweep.wav» 1.7 с, flicker «flash flicker.wav» 1.8 с, magnet «click.wav» 2.3 с, hit «end hit.wav» 2.3 с, whoosh «swoosh 2.wav» 3.5 с, hit «hit 808.wav» 3.7 с, pop «pop.wav» 4.1 с, tick «phone tap 2.wav» 5.1 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.991
- визуально (Claude): —
- проверка: ❌ план: reading_time_ok
- обложка: cover: failed — нет годного кадра (отсеяно — нет места под текст: 19, кадр уже был на обложке: 3)

## Время

- нарезка: 2.8 мин
- рендер: 5.6 мин
- обложки: 4.8 мин
- загрузка на Диск: 2.2 мин
- всего: 33.1 мин