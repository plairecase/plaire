# Шаг 4. Тестовые ролики (2026-12-02)

seed: `23453` (повторить тот же монтаж: run с этим seed)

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

## 01_p_studio_pov_organic
- organic, 7.8 с, 4 планов, цвет cognac, сетка 123 BPM
- fix-03: мир studio_paper 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ✅
- планы: inside (studio_paper, cognac) → palm (studio_paper, cognac) → studio_closed (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Carry condoms. Look classy.» → «Low-key by design.» → «Ultra-slim profile.» → «Carry condoms. Look classy.»
- 3D: переход fly, 3D-планы нет, финал нет, модель cognac, доля 3D 28 %
- проверки: первая склейка 1.47 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.44 с, цена на экране: нет, не хватает: hands
- текст: «Carry condoms. Look classy.» (`p_hook_b018`)
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; -14.0 LUFS, пик -5.6 dBTP; SFX: click «shutter clicks 2.wav» 0.0 с, whoosh «soft whoosh 2.wav» 1.4 с, whoosh «air.wav» 2.2 с, whoosh «swoosh 1.wav» 3.7 с, click «tap.wav» 3.9 с, whoosh «box slide 1.wav» 6.2 с
- попыток: 1 (взята 1-я); луп SSIM: 0.977
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_p_street_pov_organic
- organic, 7.5 с, 5 планов, цвет cognac, сетка 96 BPM
- fix-03: мир street_hands 100 %, смен мира 0 ✅ · руки ✅ · цвет ✅ · текст = план ✅ · внутри в первые 3 с ❌
- планы: street (street_hands, cognac, руки bare) → close (street_hands, cognac) → palm (street_hands, cognac, руки bare) → close (street_hands, cognac, руки bare) → loop (street_hands, cognac, руки bare)
- тексты: «Carry condoms like a grown-up.» → «Closes with a magnet.» → «Looks like a mini wallet.» → «Carry condoms like a grown-up.»
- 3D: переход fly, 3D-планы нет, финал нет, модель cognac, доля 3D 28 %
- проверки: первая склейка 1.27 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.19 с, цена на экране: нет
- текст: «Carry condoms like a grown-up.» (`p_hook_b012`)
- исходники: -6741131299191009673.MP4, 4811470066641041424 2.MP4, IMG_8801.MOV
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; -14.0 LUFS, пик -3.7 dBTP; SFX: click «shutter clicks 1.wav» 0.0 с, whoosh «air.wav» 1.2 с, click «phone tap 4.wav» 2.2 с, whoosh «box slide 2.wav» 3.4 с, whoosh «air.wav» 4.0 с, whoosh «swoosh 2.wav» 5.4 с, click «click.wav» 5.7 с, whoosh «air.wav» 6.5 с
- попыток: 6 (взята 2-я); луп SSIM: 0.922
- визуально (Claude): —
- проверка: ❌ план: inside_early; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

- Пропущены шаблоны (мало исходников): p_life_pov (organic), p_life_pov (organic), p_life_pov (organic), p_life_pov (organic), p_life_pov (organic)
## Время

- нарезка: 5.8 мин
- рендер: 13.3 мин
- загрузка на Диск: 0.3 мин
- всего: 26.3 мин