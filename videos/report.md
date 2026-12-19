# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `39536` (повторить тот же монтаж: run с этим seed)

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
- organic, 13.0 с, 6 планов, цвет black, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 68 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → a_fact_single (studio_paper, black) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «To: him / From: you» → «An eco-leather condom case» → «Arrives in a Plaire box» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: sc_table_open_black (2.3 с)
- проверки: первая склейка 2.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.32 с, цена на экране: нет
- сценарий `2026-12-19_x19a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 36% ролика; гибрид: бит 4 — сцена Plaire «sc_table_open_black» (край каменного стола на уровне глаз: створка открывается в к)
- исходники: IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV, lib3d/sc_table_open_black.mp4
- чехол в кадре: план 2 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 5 IMG_1948.MOV: момент лучше (красивее/резче, +0.82) — сдвиг -0.83 с
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 23.7 с; слов нет (Whisper); -14.0 LUFS, пик -6.5 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «sweep.wav» 2.1 с, hit «hit 808.wav» 2.3 с, tick «click.wav» 3.2 с, whoosh «air.wav» 4.4 с, pop «pop.wav» 5.0 с, whoosh «swhoosh.wav» 6.3 с, whoosh «soft whoosh 2.wav» 7.3 с, shutter «shutter 2.wav» 8.8 с, tick «phone tap 3.wav» 9.2 с, whoosh «swoosh 2.wav» 10.4 с, rise «riser into hit.wav» 11.1 с, whoosh «swoosh 1.wav» 11.5 с
- качество (этап A): x264 crf 17, vmaf 98.0, 6292 кбит/с, 10.23 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 0 из 6; шумоподавление 0; шум планов 5.62, 2.88, 1.1, 0.7, 2.92, 6.21
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 2 «An eco-leather condom case» выходит из безопасной зоны (x 0–886); надпись 5 «€19 for the first 20» выходит из безопасной зоны (x 0–841)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad; В первом кадре закрытый чёрный кейс похож на обычный кошелёк: презервативов не видно, а текст «To: him From: you» не называет продукт; Хук «To: him / From: you» передаёт настроение подарка, а не выгоду или проблему; Кадр 6: чёрный кейс частично открыт и виден лишь кусочек жёлтого содержимого, надпись про Christmas не показывает, что внутри
- проверка: ❌ визуально: text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 1.5 мин
- нарезка: 1.2 мин
- рендер: 2.2 мин
- обложки: 0.9 мин
- загрузка на Диск: 1.1 мин
- всего: 21.0 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.030
- Claude за сегодня $0.059, за месяц $1.03 из $10.00