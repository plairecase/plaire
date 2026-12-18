# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `30775` (повторить тот же монтаж: run с этим seed)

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
- монтаж по сценарию: мир studio_paper 71 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (studio_paper, black) → a_fact_single (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «To: him / From: you» → «An eco-leather condom case» → «Arrives in a Plaire box» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: sc_table_open_black (1.9 с)
- проверки: первая склейка 2.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.32 с, цена на экране: нет
- сценарий `2026-12-19_x19a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 32% ролика; гибрид: бит 3 — сцена Plaire «sc_table_open_black» (край каменного стола на уровне глаз: створка открывается в к); движение на склейке 4: угол 71.1° ≥ 45° (кадры едут в разные стороны)
- исходники: IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV, lib3d/sc_table_open_black.mp4
- чехол в кадре: план 3 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 5 IMG_1948.MOV: чехол виден 0% → сдвиг +2.00 с, теперь 100%
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 21.9 с; слов нет (Whisper); -14.0 LUFS, пик -6.4 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.3 с, whoosh «sweep.wav» 2.1 с, hit «end hit.wav» 2.3 с, tick «click.wav» 3.2 с, whoosh «swhoosh.wav» 4.4 с, pop «pop.wav» 5.0 с, whoosh «soft whoosh 1.wav» 6.3 с, whoosh «air.wav» 7.3 с, shutter «shutter 2.wav» 8.8 с, tick «phone tap 3.wav» 9.2 с, whoosh «harsh whoosh 1.wav» 10.4 с, rise «riser into hit.wav» 11.1 с, whoosh «swoosh 2.wav» 11.5 с
- качество (этап A): x264 crf 17, vmaf 98.12, 6438 кбит/с, 10.46 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 6 (кроп 0.0%); шумоподавление 0; шум планов 5.62, 5.55, 0.71, 1.11, 0.81, 6.21
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 5 «€19 for the first 20» выходит из безопасной зоны (x 17–841)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad; Первый кадр: закрытый чёрный кейс, презиметодов презерватива не видно, только текст «To: him From: you» — продукт не объяснён; Хук «To: him From: you» — настроение/подарок, а не выгода или проблема; Кадры 1–3 почти статичны: кейс лежит неподвижно, в первые 2 секунды движения почти нет
- проверка: ❌ визуально: text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.4 мин
- нарезка: 2.3 мин
- рендер: 2.7 мин
- обложки: 0.0 мин
- загрузка на Диск: 0.8 мин
- всего: 23.7 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.029
- Claude за сегодня $0.241, за месяц $0.91 из $10.00