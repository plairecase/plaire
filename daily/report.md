# Шаг 4. Тестовые ролики (2026-12-20)

seed: `90680` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-20** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

## Индекс
- годных планов: 28
- по сценам: street 6, hands 15, pocket_bag 0, wallet_before 0, studio 7, indoor_lifestyle 0, other 0
- по мирам: street_hands 8, studio_paper 7, lifestyle_other 7, gloves 6
- открытый чехол, видно 2 шт.: 0
- оба цвета в кадре: 3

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
- organic, 14.4 с, 6 планов, цвет cognac, сетка 83 BPM
- монтаж по сценарию: мир studio_paper 50 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (lifestyle_other, cognac, руки bare) → open_inside (studio_paper, cognac) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (lifestyle_other, black, руки bare) → a_fact_single (studio_paper, cognac) → cta (studio_paper, black)
- тексты: «A one-person brand» → «Condom case, holds 2» → «Shipping across the EU» → «Arrives in a Plaire box» → «Order today for Christmas» → «Thanks for being here · plaire.eu»
- 3D: гибрид — сцены end, пролёт на склейке 4→5, доля 3D 30 %; Blender: sc_wall_lean_cognac (2.2 с)
- проверки: первая склейка 2.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.88 с, цена на экране: нет
- сценарий `2026-12-20_x20a_mix_cognac` (gift_behind): a_introducing_open → open_inside → a_detail_light_line → a_fact_single → a_fact_single → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #E7E2DA (чехол cognac), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 30% ролика; гибрид: бит 3 — сцена Plaire «sc_wall_lean_cognac» (чехол прислонён к стене, солнце сбоку кладёт его тень на сте); гибрид: 3D-пролёт чехла (cognac, целиком) на склейке 4→5, фон — рывок за ним
- исходники: IMG_1384.MOV, IMG_1438.MOV, IMG_1440.MOV, IMG_2007.MOV, IMG_2012.MOV, lib3d/sc_wall_lean_cognac.mp4
- чехол в кадре: план 3 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 4 IMG_2007.MOV: чехол виден 78% → сдвиг +1.61 с, теперь 100%; план 6 IMG_1384.MOV: момент лучше (красивее/резче, +0.49) — сдвиг -0.57 с
- звук: музыка «ssstik.io_1796312661135», 83 BPM, с 6.6 с; слов нет (Whisper); -14.0 LUFS, пик -5.6 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.3 с, whoosh «air.wav» 2.7 с, hit «hit 808.wav» 2.9 с, tick «phone tap 2.wav» 3.6 с, whoosh «swoosh 2.wav» 5.6 с, pop «pop.wav» 6.4 с, whoosh «swoosh 1.wav» 7.7 с, whoosh «soft whoosh 1.wav» 8.5 с, whoosh «harsh whoosh 2.wav» 10.0 с, tick «tap.wav» 10.8 с, whoosh «swhoosh.wav» 12.0 с, rise «riser into hit.wav» 12.7 с
- качество (этап A): x264 crf 17, vmaf 98.85, 9003 кбит/с, 16.21 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 2 из 6 (кроп 0.0%, 0.0%); шумоподавление 0; шум планов 1.43, 8.4, 1.15, 0.87, 1.12, 6.29
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 1 «A one-person brand» выходит из безопасной зоны (x 120–984)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_not_cut, text_matches_shot, first_frame_explains_product; Хук «A one-person brand» не называет пользу или проблему — он про бренд, а не про презервативы или кейс; Текст «Condom case, holds 2» в кадрах 3 и 4 перекрыт или касается кейса, а «holds 2» обрезан верхним краем продукта; Текст «A one-person brand» в кадрах 1–2 лежит на руке и светлом фоне, контраст слабый
- проверка: ❌ визуально: text_not_cut, text_matches_shot, first_frame_explains_product; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.1 мин
- нарезка: 2.4 мин
- рендер: 2.2 мин
- обложки: 1.7 мин
- загрузка на Диск: 0.9 мин
- всего: 24.9 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.029
- Claude за сегодня $0.062, за месяц $1.36 из $10.00