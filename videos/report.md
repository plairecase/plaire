# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `95279` (повторить тот же монтаж: run с этим seed)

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
- organic, 14.1 с, 6 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → open_inside (studio_paper, black) → a_fact_single (studio_paper, black) → cta (studio_paper, black)
- тексты: «Still in his wallet?» → «Stop keeping condoms / in your wallet» → «Give him a case instead» → «Holds 2» → «Order by Dec 20 for Christmas» → «Free EU shipping · Link in bio»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель black, доля 3D 6 %
- проверки: первая склейка 2.63 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-17_x17b_studio_black` (problem_solution): a_introducing_open → a_fact_single → open_inside → open_inside → a_fact_single → cta; раскладка L3, анимация words, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- чехол в кадре: во всех планах ✅
- звук: музыка «ssstik.io_1796312766440», 136 BPM, с 0.0 с; слова (Whisper): «I'm gonna lie if I take over and I stay another day If that's all right, you sou»; -14.0 LUFS, пик -6.5 dBTP; SFX: hit «hit 808.wav» 2.6 с, whoosh «soft whoosh 1.wav» 11.1 с, whoosh «swhoosh.wav» 11.3 с, magnet «gear click.wav» 11.9 с, hit «end hit.wav» 11.9 с
- качество (этап A): x264 crf 17, vmaf 98.18, 7315 кбит/с, 12.89 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 0 из 6; шумоподавление 0; шум планов 4.7, 5.8, 1.78, 3.8, 5.61, 5.66
- HyperFrames: склейки по плану найдены 4/4
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: cover: failed — C4-B2-L2-G0-T4-M1 [IMG_1386.MOV@4.21]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.84 ≥ 0.75; C3-B3-L3-G0-T3-M3 [IMG_1386.MOV@4.21]: pHash близко к обложке 0

## Время

- качество (этап A): 2.4 мин
- нарезка: 3.8 мин
- рендер: 2.3 мин
- обложки: 2.3 мин
- загрузка на Диск: 4.1 мин
- всего: 18.0 мин