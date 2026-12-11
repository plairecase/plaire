# Шаг 4. Тестовые ролики (2026-12-11)

seed: `76533` (повторить тот же монтаж: run с этим seed)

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
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Your wallet crushes condoms.» → «Ultra-slim eco-leather.» → «Holds 2. Hidden magnet.» → «Your wallet crushes condoms.»
- 3D: переход t_tumble, 3D-планы нет, финал нет, модель cognac, доля 3D 13 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.78 с, цена на экране: нет
- сценарий `2026-12-11_studio3d_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 29.8 с; слов нет (Whisper); -14.4 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.3 с, whoosh «air.wav» 1.4 с, whoosh «swoosh 2.wav» 1.7 с, flicker «flash flicker.wav» 1.8 с, magnet «gear click.wav» 2.3 с, hit «end hit.wav» 2.3 с, whoosh «swoosh 1.wav» 3.5 с, hit «hit 808.wav» 3.7 с, tick «phone tap 1.wav» 4.6 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.993
- визуально (Claude): —
- проверка: ✅
- обложка: cover: failed — C4-B2-L2-G1-T4-M1 [IMG_1438.MOV@1.45]: pHash близко к обложке 01_script_organic (6 < 12); SSIM с обложкой 01_script_organic 0.84 ≥ 0.75; C3-B3-L3-G1-T3-M3 [IMG_1438.MOV@1.45]: pHash близко к обложке 0

## 02_script_organic
- organic, 8.2 с, 4 планов, цвет black, сетка 117 BPM
- монтаж по сценарию: мир gloves 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → close_click (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Stop carrying condoms loose.» → «Holds 2.» → «Hidden magnetic closure.» → «Stop carrying condoms loose.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.04 с, цена на экране: нет
- сценарий `2026-12-11_gloves_story_black` (premium_product): a_introducing_open → a_fact_single → close_click → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1796312702902», 118 BPM, с 0.0 с; слова (Whisper): «But only love can bring you home»; -14.0 LUFS, пик -2.9 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «swhoosh.wav» 1.8 с, hit «hit 808.wav» 2.0 с, whoosh «air.wav» 2.7 с, whoosh «swoosh 2.wav» 3.9 с, hit «hit 808.wav» 4.1 с, whoosh «soft whoosh 1.wav» 4.8 с, magnet «click.wav» 5.2 с, hit «end hit.wav» 5.2 с
- HyperFrames: склейки по плану найдены 3/3, лишние склейки/вспышки на 3.63 с; надпись 4 «Stop carrying condoms loose.» выходит из безопасной зоны (x 0–1028)
- попыток: 1 (взята 1-я); луп SSIM: 0.905
- визуально (Claude): —
- проверка: ✅
- обложка: cover: failed — C4-B4-L2-G1-T4-M4 [IMG_1293.mov@16.98]: SSIM с обложкой 01_script_organic 0.77 ≥ 0.75; C3-B3-L3-G1-T3-M3 [IMG_1293.mov@16.98]: pHash близко к обложке 01_script_organic (6 < 12); SSIM с обложкой 01_scr

## Время

- нарезка: 7.5 мин
- рендер: 6.6 мин
- обложки: 11.0 мин
- загрузка на Диск: 2.9 мин
- всего: 46.9 мин