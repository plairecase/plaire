# Шаг 4. Тестовые ролики (2026-12-18)

seed: `79237` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-18** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 13.5 с, 6 планов, цвет cognac, сетка 89 BPM
- монтаж по сценарию: мир studio_paper 65 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → open_inside (studio_paper, cognac) → close_click (gloves, black, руки gloves) → a_hero_show_3d (gloves, cognac, руки gloves) → a_fact_single (studio_paper, black) → cta (studio_paper, black)
- тексты: «Why not just a wallet?» → «01 — Holds 2, flat» → «02 — Hidden magnetic closure» → «03 — Looks like a mini wallet» → «Order by Dec 20 for Christmas» → «Free shipping across the EU · plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.7 с, цена на экране: нет
- сценарий `2026-12-18_x18b_mix_cognac` (problem_solution): a_introducing_open → open_inside → close_click → a_hero_show_3d → a_fact_single → cta; раскладка L3, анимация words, звук music; замечания монтажа: 3D-бит a_hero_show_3d: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #BAAC9B (чехол cognac), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 35% ролика; гибрид: бит 3 — сцена с выносками (Holds 2)
- исходники: IMG_1384.MOV, IMG_1393.mov, IMG_1438.MOV, IMG_1440.MOV, IMG_1948.MOV
- чехол в кадре: план 3 IMG_1393.mov: момент лучше (красивее/резче, +0.70) — сдвиг +0.75 с; план 4 IMG_1948.MOV: чехол виден 36% → сдвиг +2.25 с, теперь 100%; план 5 IMG_1384.MOV: момент лучше (красивее/резче, +0.56) — сдвиг -0.70 с
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 5.2 с; слов нет (Whisper); -14.0 LUFS, пик -3.5 dBTP; SFX: whoosh «harsh whoosh 2.wav» 1.8 с, hit «end hit.wav» 2.0 с, tick «phone tap 4.wav» 2.7 с, whoosh «harsh whoosh 1.wav» 3.8 с, pop «pop.wav» 4.7 с, magnet «gear click.wav» 5.2 с, hit «end hit.wav» 5.2 с, whoosh «air.wav» 5.9 с, whoosh «soft whoosh 2.wav» 6.6 с, shutter «shutter 4.wav» 8.8 с, tick «phone tap 1.wav» 9.4 с, whoosh «swoosh 1.wav» 10.5 с, rise «riser into hit.wav» 11.3 с, whoosh «soft whoosh 1.wav» 12.0 с
- качество (этап A): x264 crf 17, vmaf 97.85, 6048 кбит/с, 10.18 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 6 (кроп 0.0%); шумоподавление 0; шум планов 1.11, 8.35, 14.11, 3.01, 6.22, 5.54
- качество (этап C): текст за чехлом: нет (был 2026-12-16 — не чаще 1 ролика из 3)
- HyperFrames: склейки по плану найдены 5/5; надпись 4 «03 — Looks like a mini wallet» выходит из безопасной зоны (x 0–882)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_not_cut, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad; Первый кадр: закрытый кошелёк с текстом «Why not just a wallet?» — не понятно, что это чехол для презервативов, презерватив не виден; Хук «Why not just a wallet?» — вопрос, а не конкретная выгода или проблема; Кадр 2: текст в анимации появления искажён/зачёркнут, плохо читается
- проверка: ❌ визуально: text_readable, text_not_cut, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.6 мин
- нарезка: 2.3 мин
- рендер: 2.6 мин
- обложки: 0.4 мин
- загрузка на Диск: 2.2 мин
- всего: 40.0 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.031
- Claude за сегодня $0.031, за месяц $0.70 из $10.00