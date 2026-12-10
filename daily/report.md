# Шаг 4. Тестовые ролики (2026-12-10)

seed: `90801` (повторить тот же монтаж: run с этим seed)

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
- тексты: «Where do you keep your condoms?» → «Looks like a mini wallet.» → «Two condoms. One slim case.» → «Where do you keep your condoms?»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.92 с, цена на экране: нет
- сценарий `2026-12-10_studio3d_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; слова (Whisper): «I'm gonna have to go to my eyes, get to see you there I'm gonna hide, I'm gonna »; -14.0 LUFS, пик -4.9 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.3 с, whoosh «soft whoosh 1.wav» 1.5 с, whoosh «swhoosh.wav» 1.8 с, flicker «flicker v1 a.wav» 1.9 с, magnet «tap.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «swoosh 2.wav» 3.7 с, hit «hit 808.wav» 3.9 с, whoosh «soft whoosh 1.wav» 4.6 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.993
- визуально (Claude): —
- проверка: ✅
- обложка: C3-B3-L3-G6-T1-M3, кадр IMG_1438.MOV@0.28, ΔE 0.32, попыток 1; выбор кадра без Claude (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.)

## 02_script_organic
- organic, 7.1 с, 4 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Condoms, carried right.» → «Midnight Black eco-leather.» → «Holds 2. Hidden magnet.» → «Condoms, carried right.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.77 с, цена на экране: нет
- сценарий `2026-12-10_studio3d_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 19.7 с; слов нет (Whisper); -14.0 LUFS, пик -1.1 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.3 с, whoosh «soft whoosh 2.wav» 1.4 с, whoosh «swoosh 1.wav» 1.6 с, flicker «flicker v1 c.wav» 1.7 с, magnet «click.wav» 2.2 с, hit «end hit.wav» 2.2 с, whoosh «sweep.wav» 3.3 с, hit «hit 808.wav» 3.5 с, whoosh «air.wav» 4.2 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.992
- визуально (Claude): —
- проверка: ✅
- обложка: cover: failed — C4-B2-L2-G1-T4-M2 [IMG_1386.MOV@5.65]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.76 ≥ 0.75

## Время

- нарезка: 2.8 мин
- рендер: 5.2 мин
- обложки: 4.4 мин
- загрузка на Диск: 2.0 мин
- всего: 27.1 мин