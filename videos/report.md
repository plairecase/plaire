# Шаг 4. Тестовые ролики (2026-12-03)

seed: `30513` (повторить тот же монтаж: run с этим seed)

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
- organic, 9.3 с, 4 планов, цвет cognac, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_hero_show_footage (studio_paper, cognac) → a_hero_show_3d (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Where do you keep yours?» → «Holds 2.» → «Hidden magnetic closure.» → «Where do you keep yours?»
- 3D: переход нет, 3D-планы hero_reveal, финал нет, модель cognac, доля 3D 30 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.78 с, цена на экране: нет
- сценарий `2026-12-03_rich_cognac` (premium_product): a_introducing_open → a_hero_show_footage → a_hero_show_3d → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 27.9 с; слова (Whisper): «Children of the sky»; -14.2 LUFS, пик -1.0 dBTP; SFX: whoosh «air.wav» 1.8 с, whoosh «box slide 1.wav» 4.1 с
- HyperFrames: склейки по плану найдены 3/3, лишние склейки/вспышки на 4.50 с; надпись 1 «Where do you keep yours?» видна в 3 строки (или фон пёстрый); надпись 2 «Holds 2.» видна в 3 строки (или фон пёстрый); надпись 3 «Hidden magnetic closure.» выходит из безопасной зоны (x 139–1080)
- попыток: 1 (взята 1-я); луп SSIM: 0.989
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 7.8 с, 4 планов, цвет black, сетка 123 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_detail_light_line (studio_paper, black) → loop (studio_paper, black)
- тексты: «Holds 2. / Ultra-slim.» → «Hidden magnet.» → «Midnight Black eco-leather.» → «Holds 2. / Ultra-slim.»
- 3D: переход нет, 3D-планы light_line, финал нет, модель black, доля 3D 25 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.95 с, цена на экране: нет
- сценарий `2026-12-03_rich_black` (premium_product): a_introducing_open → open_inside → a_detail_light_line → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796312943901», 123 BPM, с 4.1 с; слова (Whisper): «Я скажу с ума, не мало, мало, мало, мало, мало, мало, мало, тебя, знаю я с ума, »; -14.0 LUFS, пик -4.4 dBTP; SFX: magnet «phone tap 1.wav» 3.0 с
- HyperFrames: склейки по плану найдены 3/3, лишние склейки/вспышки на 4.23 с; надпись 1 «Holds 2. / Ultra-slim.» видна в 3 строки (или фон пёстрый); надпись 2 «Hidden magnet.» выходит из безопасной зоны (x 89–765); надпись 3 «Midnight Black eco-leather.» выходит из безопасной зоны (x 302–1080); надпись 3 «Midnight Black eco-leather.» видна в 3 строки (или фон пёстрый); надпись 4 «Holds 2. / Ultra-slim.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.993
- визуально (Claude): —
- проверка: ❌ визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 4.7 мин
- рендер: 11.4 мин
- всего: 27.2 мин