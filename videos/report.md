# Шаг 4. Тестовые ролики (TEST_2026-12-01_2147)

seed: `54421` (повторить тот же монтаж: run с этим seed)

## Индекс
- годных планов: 14
- по сценам: street 5, hands 4, pocket_bag 0, wallet_before 0, studio 3, indoor_lifestyle 0, other 0
- по мирам: street_hands 5, gloves 4, studio_paper 4, packaging 1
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

## 01_p_studio_to_life_organic
- organic, 8.1 с, 4 планов, цвет cognac, сетка 89 BPM
- fix-03: мир studio_paper 71 %, смен мира 1 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (studio_paper, cognac) → studio_closed (studio_paper, cognac) → street (street_hands, cognac, руки bare) → loop (studio_paper, cognac)
- тексты: «Keep condoms flat, not crushed.» → «Eco-leather. Ultra-slim.» → «Pocket-ready.» → «Keep condoms flat, not crushed.»
- 3D: переход fly, 3D-планы нет, финал нет, модель cognac, доля 3D 27 %
- проверки: первая склейка 1.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.36 с, цена на экране: нет
- текст: «Keep condoms flat, not crushed.» (`p_hook_25`)
- исходники: IMG_1440.MOV, IMG_1444.MOV, IMG_8801.MOV
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 7.9 с; -14.0 LUFS, пик -4.0 dBTP; SFX: click «phone tap 2.wav» 0.0 с, whoosh «soft whoosh 2.wav» 2.0 с, whoosh «swhoosh.wav» 3.5 с, click «gear click.wav» 3.7 с
- попыток: 1 (взята 1-я); луп SSIM: 0.971
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_p_gloves_pov_organic
- organic, 7.8 с, 4 планов, цвет black, сетка 123 BPM
- fix-03: мир gloves 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (gloves, black, руки gloves) → close (gloves, black, руки gloves) → palm (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Stop carrying loose condoms.» → «Hidden magnetic closure.» → «Looks like a mini wallet.» → «Stop carrying loose condoms.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 28 %
- проверки: первая склейка 1.47 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.44 с, цена на экране: нет
- текст: «Stop carrying loose condoms.» (`p_hook_22`)
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; -14.0 LUFS, пик -5.2 dBTP; SFX: click «phone tap 4.wav» 0.0 с, whoosh «air.wav» 2.2 с, whoosh «swoosh 2.wav» 3.7 с, click «phone tap 4.wav» 3.9 с
- попыток: 1 (взята 1-я); луп SSIM: 0.971
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 03_p_gloves_pov_promote
- promote, 8.8 с, 5 планов, цвет black, сетка 89 BPM
- fix-03: мир gloves 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (gloves, black, руки gloves) → close (gloves, black, руки gloves) → palm (gloves, black, руки gloves) → close (gloves, black, руки gloves) → card (gloves, black, руки gloves)
- тексты: «Wallets crush. This doesn't.» → «Closes with a magnet.» → «Discreet by design.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 25 %
- проверки: первая склейка 1.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.36 с, цена на экране: да
- текст: «Wallets crush. This doesn't.» (`p_hook_29`)
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 10.6 с; -14.0 LUFS, пик -4.0 dBTP; SFX: click «phone tap 1.wav» 0.0 с, whoosh «air.wav» 2.0 с, whoosh «swoosh 2.wav» 3.5 с, click «tap.wav» 3.7 с
- попыток: 6 (взята 3-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ с роликом 02_p_gloves_pov_organic общих отрезков 4 > 1; тот же первый план, что в 02_p_gloves_pov_organic; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 15.9 мин
- рендер: 17.1 мин
- загрузка на Диск: 2.1 мин
- всего: 50.0 мин