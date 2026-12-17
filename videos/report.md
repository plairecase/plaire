# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `33504` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-15** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 10.6 с, 5 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 62 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (street_hands, black, руки bare) → a_detail_light_line (studio_paper, black) → open_inside (studio_paper, cognac) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «He has everything. / Except this.» → «Eco-leather condom case» → «Room for two» → «Free shipping across the EU» → «Link in bio»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: dark_reveal_black (2.2 с)
- проверки: первая склейка 2.2 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.21 с, цена на экране: нет
- сценарий `2026-12-15_x15b_mix_black` (premium_product): a_introducing_open → a_detail_light_line → open_inside → cta → cta; раскладка L1, анимация words, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #7D3617 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 42% ролика; гибрид: бит 3 — тёмная 3D-вставка «dark_reveal_black» со вспышками на склейках
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1948.MOV, lib3d/dark_reveal_black.mp4
- чехол в кадре: план 1 6796620381629818176.MP4: чехол виден 67% → сдвиг +1.00 с, теперь 100%; план 2 IMG_1384.MOV: момент лучше (красивее/резче, +0.39) — сдвиг -0.52 с; план 3 IMG_1440.MOV: момент лучше (красивее/резче, +0.80) — сдвиг +1.00 с; план 4 IMG_1948.MOV: чехол виден 0% → сдвиг +2.07 с, теперь 100%
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 23.3 с; слов нет (Whisper); -14.0 LUFS, пик -2.6 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.0 с, whoosh «swhoosh.wav» 2.0 с, hit «hit 808.wav» 2.2 с, pop «pop.wav» 3.0 с, flicker «flash flicker.wav» 4.4 с, tick «tap.wav» 5.3 с, whoosh «harsh whoosh 2.wav» 6.4 с, whoosh «air.wav» 7.0 с, whoosh «soft whoosh 2.wav» 8.1 с, rise «riser into hit.wav» 8.8 с, tick «phone tap 2.wav» 9.2 с
- качество (этап A): x264 crf 17, vmaf 97.92, 6727 кбит/с, 8.91 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 5 (кроп 0.0%); шумоподавление 0; шум планов 0.37, 6.29, 0.6, 2.91, 5.42
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 4/4; надпись 1 «He has everything. / Except this.» выходит из безопасной зоны (x 0–1080); надпись 4 «Free shipping across the EU» выходит из безопасной зоны (x 0–882)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ motion: надпись 3 без акцента дольше 1.5 с; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## 02_script_organic
- organic, 10.0 с, 5 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир gloves 44 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (street_hands, cognac) → a_detail_light_line (studio_paper, cognac) → a_fact_single (gloves, cognac, руки gloves) → cta (studio_paper, black) → cta (gloves, cognac, руки gloves)
- тексты: «Secret Santa idea. / Bold one.» → «A condom case» → «Ultra-slim, eco-leather» → «€19 · No code needed» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-16_x16a_mix_cognac` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #E7E2DA (чехол cognac), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 44% ролика; гибрид: бит 3 — сцена с выносками (детали не видны — без выносок); движение на склейке 2: угол 94.3° ≥ 45° (кадры едут в разные стороны)
- исходники: 4811470066641041424 2.MP4, IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV
- чехол в кадре: план 3 IMG_1948.MOV: чехол виден 0% → сдвиг +2.00 с, теперь 100%; план 4 IMG_1384.MOV: момент лучше (красивее/резче, +0.66) — сдвиг -0.85 с; план 5 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%
- звук: музыка «ssstik.io_1796312915328», 99 BPM, с 19.6 с; слов нет (Whisper); -14.0 LUFS, пик -5.8 dBTP; SFX: whoosh «swhoosh.wav» 1.7 с, hit «end hit.wav» 1.9 с, tick «tap.wav» 2.5 с, whoosh «soft whoosh 2.wav» 3.6 с, whoosh «air.wav» 4.3 с, whoosh «swoosh 1.wav» 5.4 с, tick «phone tap 4.wav» 6.2 с, whoosh «soft whoosh 1.wav» 7.3 с, rise «riser into hit.wav» 8.0 с, whoosh «box slide 1.wav» 8.7 с
- качество (этап A): x264 crf 17, vmaf 98.08, 6471 кбит/с, 8.12 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 5 (кроп 0.0%); шумоподавление 0; шум планов 3.22, 1.14, 0.83, 6.09, 2.9
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 4/4, лишние склейки/вспышки на 0.03 с; надпись 1 «Secret Santa idea. / Bold one.» выходит из безопасной зоны (x 0–1080)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ с роликом 01_script_organic общих отрезков 2 > 1; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## 03_script_organic
- organic, 14.8 с, 7 планов, цвет black, сетка 162 BPM
- монтаж по сценарию: мир studio_paper 60 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → slow_open (street_hands, black, руки bare) → a_detail_light_line (studio_paper, black) → open_inside (studio_paper, cognac) → a_fact_single (gloves, cognac, руки gloves) → cta (studio_paper, cognac) → cta (gloves, cognac, руки gloves)
- тексты: «Gift for him / that isn't socks» → «A condom case» → «Looks like a mini wallet» → «Holds 2» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: dark_macro_logo_black (1.5 с)
- проверки: первая склейка 2.23 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.23 с, цена на экране: нет
- сценарий `2026-12-15_x15a_mix_black` (gift_behind): a_introducing_open → slow_open → a_detail_light_line → open_inside → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 40% ролика; гибрид: бит 4 — сцена с выносками (Hidden magnetic closure); гибрид: бит 2 — тёмная 3D-вставка «dark_macro_logo_black» со вспышками на склейках
- исходники: IMG_1278.mov, IMG_1384.MOV, IMG_1438.MOV, IMG_1440.MOV, IMG_1948.MOV, lib3d/dark_macro_logo_black.mp4
- чехол в кадре: план 2 6796620381629818176.MP4: чехол виден 50% → сдвиг +1.00 с, теперь 100%; план 4 IMG_1440.MOV: момент лучше (красивее/резче, +0.80) — сдвиг +1.00 с; план 5 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 7 IMG_1278.mov: чехол виден 6% → сдвиг -1.33 с, теперь 100%
- звук: музыка «ssstik.io_1796313010636», 162 BPM, с 17.9 с; слова (Whisper): «Hey, yeah, I'll scream it that's not what I pulled off the light my test Yeah, m»; -14.1 LUFS, пик -1.0 dBTP; SFX: flicker «flash flicker.wav» 2.2 с, hit «hit 808.wav» 2.2 с, pop «pop.wav» 2.9 с, whoosh «harsh whoosh 1.wav» 3.5 с, tick «tap.wav» 4.5 с, whoosh «swhoosh.wav» 5.7 с, whoosh «soft whoosh 1.wav» 6.5 с, tick «phone tap 3.wav» 7.0 с, whoosh «swoosh 1.wav» 8.0 с, tick «phone tap 1.wav» 8.9 с, shutter «shutter 1.wav» 10.4 с, whoosh «air.wav» 11.0 с, whoosh «harsh whoosh 2.wav» 12.3 с, rise «riser into hit.wav» 13.1 с
- качество (этап A): x264 crf 17, vmaf 97.8, 5729 кбит/с, 10.62 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 7 (кроп 3.6%); шумоподавление 0; шум планов 5.82, 0.37, 5.59, 8.32, 2.95, 1.14, 1.08
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 6/6; надпись 5 «Order by Dec 20 for Christmas» выходит из безопасной зоны (x 0–884)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ с роликом 01_script_organic общих отрезков 3 > 1; с роликом 02_script_organic общих отрезков 3 > 1; визуальный пакет отличается от 02_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 3.5 мин
- нарезка: 4.0 мин
- рендер: 4.2 мин
- обложки: 0.1 мин
- загрузка на Диск: 3.4 мин
- всего: 30.2 мин