# Шаг 4. Тестовые ролики (TEST_2026-12-01_1853)

seed: `43986` (повторить тот же монтаж: run с этим seed)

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

## 01_p_gloves_pov_organic
- organic, 7.8 с, 5 планов, цвет black, сетка 123 BPM
- fix-03: мир gloves 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (gloves, black, руки gloves) → close (gloves, black, руки gloves) → palm (gloves, black, руки gloves) → close (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Eco-leather. Magnetic. Ultra-slim.» → «Looks like a mini wallet.» → «Eco-leather. Magnetic. Ultra-slim.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 28 %
- проверки: первая склейка 1.47 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.44 с, цена на экране: нет
- текст: «Eco-leather. Magnetic. Ultra-slim.» (`p_hook_04`)
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; -14.0 LUFS, пик -5.6 dBTP; SFX: click «gear click.wav» 0.0 с, magnet «soft whoosh 1.wav» 1.9 с, whoosh «air.wav» 3.1 с, whoosh «swoosh 2.wav» 4.7 с, click «charge with taps.wav» 4.9 с
- попыток: 1 (взята 1-я); луп SSIM: 0.971
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_p_studio_to_life_organic
- organic, 8.1 с, 4 планов, цвет cognac, сетка 89 BPM
- fix-03: мир studio_paper 71 %, смен мира 1 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (studio_paper, cognac) → studio_closed (studio_paper, cognac) → street (street_hands, cognac, руки bare) → loop (studio_paper, cognac)
- тексты: «No more crushed wrappers.» → «Eco-leather. Ultra-slim.» → «Made to carry.» → «No more crushed wrappers.»
- 3D: переход fly, 3D-планы нет, финал нет, модель cognac, доля 3D 27 %
- проверки: первая склейка 1.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.36 с, цена на экране: нет
- текст: «No more crushed wrappers.» (`p_hook_19`)
- исходники: IMG_1440.MOV, IMG_1444.MOV, IMG_8801.MOV
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 5.2 с; -14.0 LUFS, пик -3.5 dBTP; SFX: click «shutter clicks 2.wav» 0.0 с, whoosh «air.wav» 2.0 с, whoosh «swoosh 2.wav» 3.5 с, click «shutter clicks 1.wav» 3.7 с
- попыток: 1 (взята 1-я); луп SSIM: 0.982
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 03_p_studio_to_life_promote
- promote, 6.7 с, 4 планов, цвет black, сетка 123 BPM
- fix-03: мир studio_paper 64 %, смен мира 1 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (studio_paper, black) → studio_closed (studio_paper, black) → street (street_hands, black, руки bare) → card (studio_paper, black)
- тексты: «Introducing Plaire.» → «Eco-leather. Ultra-slim.» → «Made to carry.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.47 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.95 с, цена на экране: да
- текст: «Introducing Plaire.» (`p_hook_01`)
- исходники: 6796620381629818176.MP4, IMG_1386.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; -14.0 LUFS, пик -5.6 dBTP; SFX: click «tap.wav» 0.0 с, click «phone tap 2.wav» 2.4 с, click «tap.wav» 4.4 с
- попыток: 6 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ длительность 6.7 с вне 9–15 с; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 18.3 мин
- рендер: 18.7 мин
- загрузка на Диск: 0.3 мин
- всего: 44.9 мин