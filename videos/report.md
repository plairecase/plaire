# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `72163` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-17** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

## Индекс
- годных планов: 27
- по сценам: street 11, hands 8, pocket_bag 0, wallet_before 0, studio 6, indoor_lifestyle 2, other 0
- по мирам: street_hands 12, gloves 7, studio_paper 6, lifestyle_other 2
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
- organic, 13.0 с, 6 планов, цвет black, сетка 92 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → open_inside (studio_paper, black) → a_fact_single (studio_paper, black) → cta (studio_paper, black)
- тексты: «Still in his wallet?» → «Stop keeping condoms / in your wallet» → «Give him a case instead» → «Holds 2» → «Order by Dec 20 for Christmas» → «Free EU shipping · Link in bio»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.6 с, цена на экране: нет
- сценарий `2026-12-17_x17b_studio_black` (problem_solution): a_introducing_open → a_fact_single → open_inside → open_inside → a_fact_single → cta; раскладка L3, анимация words, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313221517», 92 BPM, с 5.4 с; слова (Whisper): «I feel all my faith, I gotta go home, I feel all my faith, I gotta go home, I fe»; -14.1 LUFS, пик -1.0 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «swoosh 1.wav» 1.8 с, hit «hit 808.wav» 1.9 с, whoosh «soft whoosh 1.wav» 2.8 с, whoosh «swoosh 2.wav» 3.7 с, hit «end hit.wav» 3.9 с, whoosh «soft whoosh 1.wav» 4.8 с, whoosh «swhoosh.wav» 5.7 с, hit «hit 808.wav» 5.8 с, whoosh «soft whoosh 1.wav» 6.7 с, whoosh «sweep.wav» 7.6 с, hit «hit 808.wav» 7.8 с, whoosh «air.wav» 8.8 с, whoosh «swhoosh.wav» 10.2 с, hit «hit 808.wav» 10.4 с, whoosh «air.wav» 11.2 с
- качество (этап A): x264 crf 17, vmaf 98.77, 8766 кбит/с, 14.24 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 0 из 6; шумоподавление 0; шум планов 3.95, 4.85, 4.64, 1.86, 4.15, 4.29
- качество (этап C): текст за чехлом: нет (чехол почти не заходит на надпись — эффекта не видно)
- HyperFrames: склейки по плану найдены 5/5
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: cover: failed — C4-B2-L2-G0-T4-M1 [IMG_1386.MOV@4.37]: pHash близко к обложке 01_script_organic (6 < 12); SSIM с обложкой 01_script_organic 0.84 ≥ 0.75; C2-B3-L3-G0-T1-M3 [IMG_1386.MOV@4.37]: SSIM с обложкой 01_scrip

## Время

- качество (этап A): 2.6 мин
- качество (этап C): 1.9 мин
- нарезка: 4.1 мин
- рендер: 1.5 мин
- обложки: 2.4 мин
- загрузка на Диск: 3.1 мин
- всего: 21.1 мин