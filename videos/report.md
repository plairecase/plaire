# Шаг 4. Тестовые ролики (2026-12-03)

seed: `32909` (повторить тот же монтаж: run с этим seed)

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
- organic, 10.2 с, 4 планов, цвет cognac, сетка 117 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_hero_show_footage (studio_paper, cognac) → a_hero_show_3d (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Where do you keep yours?» → «Holds 2.» → «Hidden magnetic closure.» → «Where do you keep yours?»
- 3D: переход нет, 3D-планы hero_reveal, финал нет, модель cognac, доля 3D 30 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 3.07 с, цена на экране: нет
- сценарий `2026-12-03_rich_cognac` (premium_product): a_introducing_open → a_hero_show_footage → a_hero_show_3d → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796313308723», 118 BPM, с 0.0 с; слова (Whisper): «Maybe we can't jump the crowd like this pool without sound Where the crazy peopl»; -14.0 LUFS, пик -2.3 dBTP; SFX: whoosh «soft whoosh 2.wav» 2.0 с, whoosh «box slide 2.wav» 4.5 с
- HyperFrames: склейки по плану найдены 3/3
- попыток: 1 (взята 1-я); луп SSIM: 0.998
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 7.4 с, 4 планов, цвет black, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_detail_light_line (studio_paper, black) → loop (studio_paper, black)
- тексты: «Holds 2. / Ultra-slim.» → «Hidden magnet.» → «Midnight Black eco-leather.» → «Holds 2. / Ultra-slim.»
- 3D: переход нет, 3D-планы light_line, финал нет, модель black, доля 3D 25 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.86 с, цена на экране: нет
- сценарий `2026-12-03_rich_black` (premium_product): a_introducing_open → open_inside → a_detail_light_line → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 23.7 с; слов нет (Whisper); -14.0 LUFS, пик -6.2 dBTP; SFX: magnet «phone tap 4.wav» 2.9 с
- HyperFrames: склейки по плану найдены 3/3
- попыток: 1 (взята 1-я); луп SSIM: 0.997
- визуально (Claude): —
- проверка: ❌ визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 4.0 мин
- рендер: 10.5 мин
- всего: 20.6 мин