# Шаг 4. Тестовые ролики (2026-12-07)

seed: `47376` (повторить тот же монтаж: run с этим seed)

## Индекс
- годных планов: 21
- по сценам: street 6, hands 7, pocket_bag 0, wallet_before 0, studio 6, indoor_lifestyle 0, other 0
- по мирам: street_hands 7, studio_paper 7, gloves 6, packaging 1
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
- organic, 7.4 с, 4 планов, цвет cognac, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Stop carrying condoms loose.» → «Cognac Brown eco-leather.» → «Holds 2. Hidden magnet.» → «Stop carrying condoms loose.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель cognac, доля 3D 13 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.78 с, цена на экране: нет
- сценарий `2026-12-07_cover_v3_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 29.8 с; слов нет (Whisper); -14.3 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 1.wav» 1.4 с, whoosh «sweep.wav» 1.7 с, flicker «flicker v1 a.wav» 1.8 с, magnet «tap.wav» 2.3 с, hit «end hit.wav» 2.3 с, whoosh «swoosh 1.wav» 3.5 с, hit «hit 808.wav» 3.7 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.995
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: C3-B3-L2-G2-T3-M3, кадр IMG_1438.MOV@4.29, ΔE 0.28, попыток 1; выбор кадра без Claude (Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', ')

## Время

- нарезка: 2.4 мин
- рендер: 3.9 мин
- обложки: 4.8 мин
- загрузка на Диск: 0.4 мин
- всего: 17.0 мин