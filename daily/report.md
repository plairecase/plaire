# Шаг 4. Тестовые ролики (2026-12-02)

seed: `96592` (повторить тот же монтаж: run с этим seed)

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
- тексты: «The condom case done quietly.» → «Eco-leather, ultra-slim.» → «Out the door, ready.» → «The condom case done quietly.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 28 %
- проверки: первая склейка 0.97 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.38 с, цена на экране: нет
- текст: «The condom case done quietly.» (`p_hook_b015`)
- исходники: 6796620381629818176.MP4, IMG_1386.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; -14.1 LUFS, пик -1.0 dBTP; SFX: click «shutter clicks 2.wav» 0.0 с, whoosh «soft whoosh 1.wav» 0.9 с, whoosh «air.wav» 1.6 с, whoosh «swoosh 1.wav» 3.1 с, click «phone tap 2.wav» 3.4 с, whoosh «soft whoosh 2.wav» 5.6 с
- попыток: 1 (взята 1-я); луп SSIM: 0.989
- визуально (Claude): —
- проверка: ✅

## 02_p_gloves_pov_organic
- organic, 8.1 с, 5 планов, цвет black, сетка 89 BPM
- fix-03: мир gloves 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (gloves, black, руки gloves) → close (gloves, black, руки gloves) → palm (gloves, black, руки gloves) → close (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «No more crushed condoms.» → «Hidden magnetic closure.» → «Pocket-sized.» → «No more crushed condoms.»
- 3D: переход fly, 3D-планы нет, финал нет, модель black, доля 3D 27 %
- проверки: первая склейка 1.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.36 с, цена на экране: нет
- текст: «No more crushed condoms.» (`p_hook_b004`)
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1795780819059», 89 BPM, с 7.9 с; -14.0 LUFS, пик -3.5 dBTP; SFX: click «tap.wav» 0.0 с, whoosh «box slide 2.wav» 1.3 с, whoosh «soft whoosh 1.wav» 2.0 с, whoosh «swoosh 2.wav» 3.5 с, click «phone tap 2.wav» 3.7 с, whoosh «air.wav» 6.0 с, whoosh «air.wav» 7.0 с
- попыток: 1 (взята 1-я); луп SSIM: 0.972
- визуально (Claude): —
- проверка: ✅

- Пропущены шаблоны (мало исходников): p_life_pov (organic), p_studio_pov (organic), p_street_pov (organic), p_studio_pov (organic), p_life_pov (organic), p_street_pov (organic)
## Время

- нарезка: 3.0 мин
- рендер: 4.1 мин
- загрузка на Диск: 3.1 мин
- всего: 17.0 мин