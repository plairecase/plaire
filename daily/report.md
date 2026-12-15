# Шаг 4. Тестовые ролики (2026-12-15)

seed: `99459` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-15** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 14.8 с, 6 планов, цвет black, сетка 162 BPM
- монтаж по сценарию: мир gloves 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → cta (gloves, black, руки gloves) → cta (gloves, black, руки gloves)
- тексты: «Gift for him / that isn't socks» → «A condom case» → «Looks like a mini wallet» → «Holds 2» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.97 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.97 с, цена на экране: нет
- сценарий `2026-12-15_x15a_gloves_black` (gift_behind): a_introducing_open → a_fact_single → a_fact_single → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1796313010636», 162 BPM, с 16.4 с; слов нет (Whisper); -14.0 LUFS, пик -1.1 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.3 с, whoosh «swoosh 1.wav» 2.8 с, hit «hit 808.wav» 3.0 с, tick «click.wav» 3.7 с, whoosh «swhoosh.wav» 5.7 с, hit «hit 808.wav» 5.9 с, whoosh «air.wav» 6.9 с, whoosh «swoosh 1.wav» 8.0 с, hit «end hit.wav» 8.2 с, whoosh «soft whoosh 2.wav» 9.1 с, whoosh «swoosh 2.wav» 10.2 с, hit «end hit.wav» 10.4 с, pop «pop.wav» 11.1 с, tick «phone tap 4.wav» 11.9 с, whoosh «swoosh 2.wav» 12.4 с, hit «hit 808.wav» 12.6 с, whoosh «soft whoosh 2.wav» 13.5 с
- HyperFrames: склейки по плану найдены 5/5, лишние склейки/вспышки на 9.93 с; надпись 6 «plaire.eu» выходит из безопасной зоны (x 84–1080)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: cover: failed — C4-B2-L2-G1-T4-M2 [IMG_1293.mov@18.02]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.77 ≥ 0.75; C3-B3-L3-G1-T3-M3 [IMG_1293.mov@18.02]: pHash близко к обложке

## 02_script_organic
- organic, 10.8 с, 5 планов, цвет cognac, сетка 89 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → cta (studio_paper, cognac) → cta (studio_paper, cognac)
- тексты: «He has everything. / Except this.» → «Eco-leather condom case» → «Room for two» → «Free shipping across the EU» → «Link in bio»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.7 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.7 с, цена на экране: нет
- сценарий `2026-12-15_x15b_studio_cognac_spare` (premium_product): a_introducing_open → a_fact_single → open_inside → cta → cta; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 10.6 с; слов нет (Whisper); -14.0 LUFS, пик -2.6 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «swoosh 1.wav» 2.5 с, hit «end hit.wav» 2.7 с, whoosh «air.wav» 3.6 с, whoosh «sweep.wav» 4.5 с, hit «end hit.wav» 4.7 с, whoosh «soft whoosh 2.wav» 5.6 с, whoosh «swhoosh.wav» 6.5 с, hit «end hit.wav» 6.7 с, whoosh «soft whoosh 1.wav» 7.6 с, whoosh «swhoosh.wav» 8.6 с, hit «hit 808.wav» 8.8 с, whoosh «air.wav» 9.7 с
- HyperFrames: склейки по плану найдены 4/4
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; подпись pinned_comment похожа на 2026-12-15/1 (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: cover: failed — C4-B2-L2-G1-T4-M1 [IMG_1444.MOV@2.22]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.81 ≥ 0.75; C3-B3-L3-G1-T3-M3 [IMG_1438.MOV@1.52]: pHash близко к обложке 0

## Время

- нарезка: 13.4 мин
- рендер: 5.7 мин
- обложки: 15.6 мин
- загрузка на Диск: 6.0 мин
- всего: 52.8 мин