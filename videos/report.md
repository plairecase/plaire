# Шаг 4. Тестовые ролики (2026-12-02)

seed: `69763` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.6 с, 4 планов, цвет black, сетка 126 BPM
- fix-03: мир studio_paper 69 %, смен мира 1 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (studio_paper, black) → studio_closed (studio_paper, black) → street (street_hands, black, руки bare) → loop (studio_paper, black)
- тексты: «Keep two ready.» → «Eco-leather. Ultra-slim.» → «Everyday carry.» → «Keep two ready.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 28 %
- проверки: первая склейка 1.43 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.38 с, цена на экране: нет
- текст: «Keep two ready.» (`p_hook_b067`)
- исходники: 6796620381629818176.MP4, IMG_1386.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; -14.1 LUFS, пик -1.0 dBTP; SFX: click «tap.wav» 0.0 с, click «phone tap 1.wav» 1.0 с, whoosh «air.wav» 2.1 с, whoosh «swoosh 2.wav» 3.6 с, click «phone tap 2.wav» 3.8 с, whoosh «soft whoosh 1.wav» 6.1 с
- попыток: 1 (взята 1-я); луп SSIM: 0.994
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_p_gloves_pov_organic
- organic, 7.5 с, 5 планов, цвет black, сетка 96 BPM
- fix-03: мир gloves 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (gloves, black, руки gloves) → close (gloves, black, руки gloves) → palm (gloves, black, руки gloves) → close (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Your condoms deserve a case.» → «Magnetic close.» → «Fits in your palm.» → «Your condoms deserve a case.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 28 %
- проверки: первая склейка 1.27 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.19 с, цена на экране: нет
- текст: «Your condoms deserve a case.» (`p_hook_b046`)
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; -14.0 LUFS, пик -2.4 dBTP; SFX: click «tap.wav» 0.0 с, whoosh «box slide 2.wav» 1.2 с, whoosh «air.wav» 3.4 с, whoosh «air.wav» 4.0 с, whoosh «swhoosh.wav» 5.4 с, click «tap.wav» 5.7 с, whoosh «box slide 2.wav» 6.5 с
- попыток: 2 (взята 2-я); луп SSIM: 0.974
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

- Пропущены шаблоны (мало исходников): p_life_pov (organic), p_studio_pov (organic), p_street_pov (organic), p_life_pov (organic), p_studio_pov (organic), p_street_pov (organic), p_studio_pov (organic), p_life_pov (organic), p_street_pov (organic)
## Время

- нарезка: 5.7 мин
- рендер: 7.3 мин
- загрузка на Диск: 1.1 мин
- всего: 26.1 мин