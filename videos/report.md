# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `16517` (повторить тот же монтаж: run с этим seed)

Предпросмотр: в used.json и журнал праздника не записан — ежедневный запуск выберет кадры, сцену и приём середины так же, как здесь.

**Праздники 2026-12-20** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

## Индекс
- годных планов: 25
- по сценам: street 6, hands 12, pocket_bag 0, wallet_before 0, studio 7, indoor_lifestyle 0, other 0
- по мирам: street_hands 7, gloves 7, studio_paper 7, lifestyle_other 4
- открытый чехол, видно 2 шт.: 0
- оба цвета в кадре: 1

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
- organic, 12.5 с, 6 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 55 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_detail_light_line (studio_paper, black) → a_fact_single (gloves, cognac, руки gloves) → a_fact_single (street_hands, black, руки bare) → a_fact_single (gloves, black, руки gloves) → cta (studio_paper, black)
- тексты: «A one-person brand» → «Condom case, holds 2» → «Shipping across the EU» → «Arrives in a Plaire box» → «Order today for Christmas» → «Thanks for being here · plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-20_x20a_mix_cognac` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → a_fact_single → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #E7E2DA (чехол cognac), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 35% ролика; гибрид: бит 3 — сцена с выносками (Eco-leather, Ultra-slim); гибрид: 3D-пролёт чехла (black, целиком) на склейке 1→2, фон — рывок за ним
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1393.mov, IMG_1438.MOV, IMG_1948.MOV
- чехол в кадре: план 1 IMG_1438.MOV: момент лучше (красивее/резче/с движением, +0.44) — сдвиг +1.00 с; план 2 IMG_1384.MOV: момент лучше (красивее/резче, +0.66) — сдвиг -0.85 с; план 3 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 4 6796620381629818176.MP4: чехол виден 62% → сдвиг +1.00 с, теперь 100%; план 5 IMG_1393.mov: момент лучше (красивее/резче, +1.08) — сдвиг +1.00 с
- звук: музыка «ssstik.io_1796313147311», 96 BPM, с 7.5 с; слов нет (Whisper); -14.0 LUFS, пик -1.9 dBTP; SFX: whoosh «harsh whoosh 1.wav» 2.3 с, whoosh «swoosh 1.wav» 2.4 с, hit «hit 808.wav» 2.5 с, tick «tap.wav» 3.1 с, whoosh «sweep.wav» 4.2 с, whoosh «air.wav» 4.9 с, whoosh «swhoosh.wav» 6.1 с, pop «pop.wav» 6.8 с, shutter «shutter 3.wav» 8.2 с, tick «phone tap 3.wav» 8.8 с, whoosh «swoosh 2.wav» 9.8 с, rise «riser into hit.wav» 10.5 с
- качество (этап A): x264 crf 17, vmaf 98.22, 7564 кбит/с, 11.85 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 2 из 6 (кроп 2.0%, 0.0%); шумоподавление 0; шум планов 1.06, 6.09, 2.95, 0.41, 13.69, 5.35
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 4 «Arrives in a Plaire box» выходит из безопасной зоны (x 2–1080)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: выключена (config covers.enabled)

## 02_script_organic
- organic, 12.5 с, 5 планов, цвет black, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 60 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_hero_show_3d (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «Late gift for him? / Still counts.» → «Condom case, eco-leather» → «Looks like a mini wallet» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: dark_reveal_black (2.5 с)
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-21_x21a_mix_black_spare` (gift_behind): a_introducing_open → a_hero_show_3d → a_fact_single → cta → cta; раскладка L1, анимация words, звук music; замечания монтажа: 3D-бит a_hero_show_3d: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 40% ролика; гибрид: бит 3 — тёмная 3D-вставка «dark_reveal_black» со вспышками на склейках; гибрид: 3D-пролёт чехла (cognac, целиком) на склейке 1→2, фон — рывок за ним
- исходники: IMG_1278.mov, IMG_1384.MOV, IMG_1948.MOV, lib3d/dark_reveal_black.mp4
- чехол в кадре: план 2 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%
- звук: музыка «ssstik.io_1796312915328», 99 BPM, с 19.6 с; слов нет (Whisper); -14.0 LUFS, пик -5.7 dBTP; SFX: whoosh «air.wav» 0.3 с, whoosh «swhoosh.wav» 2.3 с, whoosh «swoosh 1.wav» 2.4 с, hit «hit 808.wav» 2.5 с, tick «tap.wav» 3.8 с, flicker «flash flicker.wav» 5.0 с, whoosh «soft whoosh 1.wav» 5.5 с, whoosh «soft whoosh 2.wav» 7.3 с, pop «pop.wav» 8.1 с, whoosh «harsh whoosh 2.wav» 9.8 с, rise «riser into hit.wav» 10.5 с
- качество (этап A): x264 crf 17, vmaf 98.16, 7728 кбит/с, 12.11 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 0 из 5; без стабилизации: кроп 11.9% > 8%; шумоподавление 0; шум планов 5.59, 2.9, 0.58, 0.63, 5.35
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 4/4; надпись 2 «Condom case, eco-leather» выходит из безопасной зоны (x 0–887)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ с роликом 01_script_organic общих отрезков 3 > 1; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: выключена (config covers.enabled)

## 03_script_organic
- organic, 8.8 с, 4 планов, цвет cognac, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 50 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, cognac, руки gloves) → a_detail_light_line (studio_paper, cognac) → open_inside (studio_paper, cognac) → cta (gloves, black, руки gloves)
- тексты: «That click though» → «Hidden magnetic closure» → «Condom case, holds 2» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.2 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.21 с, цена на экране: нет
- сценарий `2026-12-22_x22a_mix_cognac` (premium_product): a_introducing_open → a_detail_light_line → open_inside → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #E7E2DA (чехол cognac), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 25% ролика; гибрид: 3D-пролёт чехла (cognac, целиком) на склейке 1→2, фон — рывок за ним
- исходники: IMG_1393.mov, IMG_1438.MOV, IMG_1440.MOV, IMG_1948.MOV
- чехол в кадре: план 1 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 4 IMG_1393.mov: момент лучше (красивее/резче, +0.36) — сдвиг +0.50 с
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 17.9 с; слов нет (Whisper); -14.1 LUFS, пик -1.0 dBTP; SFX: whoosh «harsh whoosh 2.wav» 2.0 с, whoosh «swoosh 2.wav» 2.1 с, hit «hit 808.wav» 2.2 с, tick «phone tap 3.wav» 3.1 с, whoosh «soft whoosh 2.wav» 4.2 с, whoosh «soft whoosh 1.wav» 5.2 с, whoosh «swhoosh.wav» 6.4 с, rise «riser into hit.wav» 7.1 с, tick «tap.wav» 7.5 с
- качество (этап A): x264 crf 17, нет None, 6919 кбит/с, 7.64 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 4 (кроп 0.0%); шумоподавление 0; шум планов 2.95, 1.14, 8.27, 12.98
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 3/3; надпись 1 «That click though» выходит из безопасной зоны (x 0–834)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ с роликом 01_script_organic общих отрезков 3 > 1; визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: выключена (config covers.enabled)

- Пропущены шаблоны (мало исходников): 2026-12-23_x23a_mix_black_spare: нет кадров: black: нет кадра для бита 1 (a_introducing_open: hero_closed), бита 3 (slow_open: open_action)
## Время

- качество (этап A): 6.8 мин
- нарезка: 6.5 мин
- рендер: 4.6 мин
- обложки: 0.1 мин
- загрузка на Диск: 1.3 мин
- всего: 37.4 мин