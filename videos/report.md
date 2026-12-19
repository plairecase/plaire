# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `46783` (повторить тот же монтаж: run с этим seed)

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
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → a_fact_single (studio_paper, black) → cta (gloves, cognac, руки gloves) → cta (studio_paper, cognac)
- тексты: «To: him / From: you» → «An eco-leather condom case» → «Arrives in a Plaire box» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: sc_pebble_stack_black (2.3 с)
- проверки: первая склейка 2.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.32 с, цена на экране: нет
- сценарий `2026-12-19_x19a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 36% ролика; гибрид: бит 4 — сцена Plaire «sc_pebble_stack_black» (пасмурный свет из окна: чехол мягко опускается на стопку гла); гибрид: 3D-пролёт чехла (cognac) на склейке 1→2
- исходники: IMG_1278.mov, IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV, lib3d/sc_pebble_stack_black.mp4
- чехол в кадре: план 2 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 5 IMG_1278.mov: чехол виден 0% → сдвиг -1.45 с, теперь 100%
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 9.3 с; слов нет (Whisper); -14.0 LUFS, пик -5.8 dBTP; SFX: whoosh «air.wav» 0.0 с, whoosh «sweep.wav» 2.1 с, whoosh «harsh whoosh 2.wav» 2.2 с, hit «hit 808.wav» 2.3 с, pop «pop.wav» 3.2 с, whoosh «swhoosh.wav» 4.4 с, tick «click.wav» 5.1 с, whoosh «harsh whoosh 1.wav» 6.3 с, whoosh «soft whoosh 2.wav» 6.8 с, shutter «shutter 3.wav» 8.8 с, tick «phone tap 4.wav» 9.2 с, whoosh «swoosh 1.wav» 10.4 с, rise «riser into hit.wav» 11.1 с, whoosh «soft whoosh 1.wav» 11.5 с
- качество (этап A): x264 crf 17, vmaf 98.02, 7564 кбит/с, 12.29 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 6 (кроп 2.7%); шумоподавление 0; шум планов 5.62, 2.88, 1.1, 3.48, 1.13, 5.02
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5; надпись 2 «An eco-leather condom case» выходит из безопасной зоны (x 0–883)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_matches_shot, first_frame_explains_product, first_2s_has_motion, looks_like_ad; В первом кадре закрытый чёрный кошелёк с текстом «To: him From: you» — не понятно, что это футляр для презервативов; Нет кадра с открытым футляром и презервативами внутри, «Holds 2» нигде не показано; Текст в кадре 3 «An eco-leather condom case» белый на светлом фоне и зелёных листьях — плохой контраст, перекрыт листом
- проверка: ❌ визуально: text_matches_shot, first_frame_explains_product, first_2s_has_motion, looks_like_ad
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 1.8 мин
- нарезка: 2.4 мин
- рендер: 1.4 мин
- обложки: 0.1 мин
- загрузка на Диск: 1.0 мин
- всего: 19.0 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.028
- Claude за сегодня $0.185, за месяц $1.16 из $10.00