# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `50969` (повторить тот же монтаж: run с этим seed)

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
- монтаж по сценарию: мир studio_paper 50 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → a_fact_single (street_hands, black, руки bare) → cta (gloves, black, руки gloves) → cta (studio_paper, black)
- тексты: «To: him / From: you» → «An eco-leather condom case» → «Arrives in a Plaire box» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: sc_pebble_stack_black (1.9 с)
- проверки: первая склейка 2.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.32 с, цена на экране: нет
- сценарий `2026-12-19_x19a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 32% ролика; гибрид: бит 3 — сцена Plaire «sc_pebble_stack_black» (пасмурный свет из окна: чехол мягко опускается на стопку гла); гибрид: 3D-пролёт чехла (cognac) на склейке 1→2; движение на склейке 5: угол 160.1° ≥ 45° (кадры едут в разные стороны)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1393.mov, IMG_1948.MOV, lib3d/sc_pebble_stack_black.mp4
- чехол в кадре: план 2 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 4 6796620381629818176.MP4: чехол виден 70% → сдвиг +1.00 с, теперь 100%; план 5 IMG_1393.mov: момент лучше (красивее/резче, +1.08) — сдвиг +1.00 с
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 9.3 с; слов нет (Whisper); -14.0 LUFS, пик -5.8 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «sweep.wav» 2.1 с, whoosh «harsh whoosh 1.wav» 2.2 с, hit «end hit.wav» 2.3 с, tick «click.wav» 3.2 с, whoosh «swoosh 1.wav» 4.4 с, pop «pop.wav» 5.0 с, whoosh «air.wav» 6.3 с, whoosh «soft whoosh 2.wav» 7.3 с, shutter «shutter 2.wav» 8.8 с, tick «phone tap 4.wav» 9.2 с, whoosh «swhoosh.wav» 10.4 с, rise «riser into hit.wav» 11.1 с
- качество (этап A): x264 crf 17, vmaf 98.09, 7861 кбит/с, 12.77 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 2 из 6 (кроп 0.0%, 0.0%); шумоподавление 0; шум планов 5.62, 2.88, 3.84, 0.4, 14.09, 5.55
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 2 «An eco-leather condom case» выходит из безопасной зоны (x 0–883); надпись 4 «Order by Dec 20 for Christmas» выходит из безопасной зоны (x 24–920)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio; Первый кадр: закрытый чёрный кейс с текстом «To: him From: you» — не понятно, что это футляр для презервативов, нет открытого кейса и презервативов; Хук «To: him From: you» — настроение/подарок, не называет пользу или проблему; Кейс ни разу не показан открытым, нет презервативов внутри, не видно «holds 2»
- проверка: ❌ визуально: text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 1.9 мин
- нарезка: 1.6 мин
- рендер: 1.6 мин
- обложки: 0.0 мин
- загрузка на Диск: 0.1 мин
- всего: 12.5 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.030
- Claude за сегодня $0.246, за месяц $1.22 из $10.00