# Шаг 4. Тестовые ролики (2026-12-03)

seed: `26783` (повторить тот же монтаж: run с этим seed)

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
- organic, 12.5 с, 4 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_hero_show_footage (studio_paper, cognac) → a_hero_show_3d (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Ultra-slim condom case.» → «Look inside.» → «Hidden magnetic closure. / Eco-leather.» → «Ultra-slim condom case.»
- 3D: переход нет, 3D-планы hero_reveal, финал нет, модель cognac, доля 3D 30 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 3.76 с, цена на экране: нет
- сценарий `TEST_apple_studio_apple` (premium_product): a_introducing_open → a_hero_show_footage → a_hero_show_3d → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796313147311», 96 BPM, с 5.0 с; -14.0 LUFS, пик -3.4 dBTP; SFX: whoosh «air.wav» 2.4 с, whoosh «air.wav» 5.6 с
- попыток: 1 (взята 1-я); луп SSIM: 0.988
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 8.2 с, 4 планов, цвет black, сетка 117 BPM
- монтаж по сценарию: мир studio_paper 75 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_match_cut_pair (street_hands, black, руки bare) → loop (studio_paper, black)
- тексты: «Black. Slim. / Yours.» → «Hidden magnetic closure.» → «Ultra-slim. / Eco-leather.» → «Black. Slim. / Yours.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.04 с, цена на экране: нет
- сценарий `TEST_apple_mix_apple` (premium_product): a_introducing_open → open_inside → a_match_cut_pair → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313308723», 118 BPM, с 0.0 с; -14.0 LUFS, пик -2.3 dBTP; SFX: magnet «phone tap 2.wav» 3.2 с, whoosh «soft whoosh 1.wav» 4.0 с
- попыток: 1 (взята 1-я); луп SSIM: 0.988
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 2.9 мин
- рендер: 4.7 мин
- всего: 11.2 мин