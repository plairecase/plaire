# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `37560` (повторить тот же монтаж: run с этим seed)

Предпросмотр: в used.json и журнал праздника не записан — ежедневный запуск выберет кадры, сцену и приём середины так же, как здесь.

**Праздники 2026-12-19** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 12.5 с, 6 планов, цвет black, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 70 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → a_fact_single (studio_paper, black) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «To: him / From: you» → «An eco-leather condom case» → «Arrives in a Plaire box» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: sc_table_open_black (1.9 с)
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-19_x19a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 35% ролика; гибрид: бит 3 — сцена Plaire «sc_table_open_black» (край каменного стола на уровне глаз: створка открывается в к)
- исходники: IMG_1384.MOV, IMG_1948.MOV, lib3d/sc_table_open_black.mp4
- чехол в кадре: план 1 IMG_1384.MOV: момент лучше (красивее/резче/с движением, +0.43) — сдвиг -0.60 с; план 2 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 5 IMG_1948.MOV: момент лучше (красивее/резче, +0.82) — сдвиг -0.80 с
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; слов нет (Whisper); -14.0 LUFS, пик -2.9 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.0 с, whoosh «sweep.wav» 1.7 с, hit «hit 808.wav» 1.9 с, tick «click.wav» 2.5 с, whoosh «harsh whoosh 2.wav» 3.6 с, whoosh «soft whoosh 2.wav» 4.3 с, whoosh «air.wav» 5.4 с, tick «phone tap 2.wav» 6.2 с, shutter «shutter clicks 1.wav» 8.2 с, whoosh «box slide 2.wav» 8.7 с, whoosh «swoosh 2.wav» 9.8 с, rise «riser into hit.wav» 10.5 с
- качество (этап A): x264 crf 17, vmaf 98.02, 6198 кбит/с, 9.71 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 0 из 6; шумоподавление 0; шум планов 6.1, 2.95, 0.71, 5.35, 2.88, 5.86
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 2 «An eco-leather condom case» выходит из безопасной зоны (x 0–885); надпись 5 «€19 for the first 20» выходит из безопасной зоны (x 0–846)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_not_cut, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad; В первом кадре кейс закрыт, презервативов не видно, а текст «To: him From: you» не называет продукт — непонятно, что это кейс для презервативов; Хук «To: him / From: you» — настроение/подарок, а не выгода или проблема; Нет открытого кейса и нет двух презервативов ни в одном кадре, «holds 2» не показан
- проверка: ❌ визуально: text_readable, text_not_cut, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 1.4 мин
- нарезка: 2.8 мин
- рендер: 2.0 мин
- обложки: 0.1 мин
- загрузка на Диск: 2.1 мин
- всего: 23.0 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.029
- Claude за сегодня $0.029, за месяц $1.00 из $10.00