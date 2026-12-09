# Шаг 4. Тестовые ролики (2026-12-09)

seed: `28930` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.8 с, 4 планов, цвет black, сетка 123 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Stop carrying condoms loose.» → «Hidden magnetic closure.» → «Holds 2.» → «Stop carrying condoms loose.»
- 3D: переход t_spiral, 3D-планы нет, финал нет, модель black, доля 3D 12 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.95 с, цена на экране: нет
- сценарий `2026-12-09_studio3d_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796312943901», 123 BPM, с 4.1 с; слова (Whisper): «Я скажу с ума, не мало, мало, мало, мало, мало, мало, мало, тебя, знаю я с ума, »; -14.0 LUFS, пик -1.8 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «air.wav» 1.5 с, whoosh «swoosh 2.wav» 1.8 с, flicker «flash flicker.wav» 1.9 с, magnet «click.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «swoosh 2.wav» 3.7 с, hit «end hit.wav» 3.9 с, pop «pop.wav» 4.3 с, whoosh «soft whoosh 2.wav» 4.7 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.991
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: cover: failed — нет годного кадра (отсеяно — нет места под текст: 20, кадр уже был на обложке: 4)

## Время

- нарезка: 1.8 мин
- рендер: 5.2 мин
- обложки: 1.5 мин
- загрузка на Диск: 1.4 мин
- всего: 17.1 мин