# Шаг 4. Тестовые ролики (2026-12-09)

seed: `25677` (повторить тот же монтаж: run с этим seed)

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
- монтаж по сценарию: мир street_hands 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (street_hands, cognac, руки bare) → a_fact_single (street_hands, cognac, руки bare) → slow_open (street_hands, cognac, руки bare) → loop (street_hands, cognac, руки bare)
- тексты: «Your condoms need a case.» → «Ultra-slim eco-leather.» → «Hidden magnetic closure.» → «Your condoms need a case.»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 13 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.78 с, цена на экране: нет
- сценарий `2026-12-09_street3d_cognac` (premium_product): a_introducing_open → a_fact_single → slow_open → loop; раскладка L1, анимация words, звук music; замечания монтажа: motion: удар акцента надписи 2 не на долю (не хватило места); движение на склейке 1: угол 172.8° ≥ 45° (кадры едут в разные стороны)
- исходники: -6741131299191009673.MP4, IMG_8801.MOV
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 21.9 с; слов нет (Whisper); -14.0 LUFS, пик -6.2 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «air.wav» 1.8 с, pop «pop.wav» 2.2 с, whoosh «sweep.wav» 3.5 с, hit «hit 808.wav» 3.7 с, tick «tap.wav» 4.6 с
- HyperFrames: склейки по плану найдены 3/3; надпись 1 «Your condoms need a case.» выходит из безопасной зоны (x 0–1080); надпись 2 «Ultra-slim eco-leather.» выходит из безопасной зоны (x 7–1080); надпись 3 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–1080); надпись 4 «Your condoms need a case.» выходит из безопасной зоны (x 0–1080)
- попыток: 1 (взята 1-я); луп SSIM: 0.886
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (68 кадр); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: cover: failed — нет годного кадра (отсеяно — чехол виден < 80 % (индекс): 2, чехол по цвету цельный на 48%: 2, чехол 0.6% кадра — мелко: 1, чехол 0.8% кадра — мелко: 1, чехол по цвету цельный на 55%: 1, чехол 3.8% ка

## 02_script_organic
- organic, 7.6 с, 4 планов, цвет black, сетка 126 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Your condoms deserve better.» → «Ultra-slim eco-leather.» → «Holds 2.» → «Your condoms deserve better.»
- 3D: переход t_toss, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.9 с, цена на экране: нет
- сценарий `2026-12-09_studio3d_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.4 LUFS, пик -1.5 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «air.wav» 1.5 с, whoosh «swoosh 1.wav» 1.8 с, flicker «flicker v1 b.wav» 1.9 с, magnet «click.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «swoosh 2.wav» 3.6 с, hit «end hit.wav» 3.8 с, whoosh «air.wav» 4.5 с
- HyperFrames: склейки по плану найдены 2/2; надпись 1 «Your condoms deserve better.» выходит из безопасной зоны (x 99–700)
- попыток: 1 (взята 1-я); луп SSIM: 0.993
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: cover: failed — нет годного кадра (отсеяно — нет места под текст: 24)

## Время

- нарезка: 2.8 мин
- рендер: 5.2 мин
- обложки: 2.2 мин
- загрузка на Диск: 1.8 мин
- всего: 21.1 мин