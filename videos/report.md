# Шаг 4. Тестовые ролики (2026-12-06)

seed: `72471` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.8 с, 4 планов, цвет cognac, сетка 123 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Your condoms need a case.» → «Hidden magnetic closure.» → «Holds 2.» → «Your condoms need a case.»
- 3D: переход t_spiral, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.93 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.92 с, цена на экране: нет
- сценарий `fix_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795780760321», 123 BPM, с 0.0 с; слова (Whisper): «I'm gonna have to go to my eyes, get to see you there I'm gonna hide, I'm gonna »; -14.0 LUFS, пик -4.7 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «air.wav» 1.5 с, whoosh «swoosh 2.wav» 1.8 с, flicker «flash flicker.wav» 1.9 с, magnet «click.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «swhoosh.wav» 3.7 с, hit «end hit.wav» 3.9 с, tick «phone tap 3.wav» 4.9 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.994
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 10.4 с, 4 планов, цвет black, сетка 92 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Your condoms deserve better.» → «Ultra-slim eco-leather.» → «Holds 2.» → «Your condoms deserve better.»
- 3D: переход t_toss, 3D-планы нет, финал нет, модель black, доля 3D 6 %
- проверки: первая склейка 2.6 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.6 с, цена на экране: нет
- сценарий `fix_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313221517», 92 BPM, с 8.1 с; слова (Whisper): «I fell on my own, I fell on my own I fell on my own, I fell on my face I got a b»; -14.5 LUFS, пик -1.5 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «air.wav» 2.3 с, whoosh «swoosh 2.wav» 2.5 с, flicker «flicker v2.wav» 2.5 с, magnet «gear click.wav» 2.9 с, hit «end hit.wav» 2.9 с, whoosh «soft whoosh 2.wav» 3.6 с, whoosh «swoosh 1.wav» 5.0 с, hit «end hit.wav» 5.2 с, tick «phone tap 4.wav» 6.5 с
- HyperFrames: склейки по плану найдены 2/2; надпись 2 «Ultra-slim eco-leather.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.991
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 5.0 мин
- рендер: 8.1 мин
- загрузка на Диск: 0.3 мин
- всего: 23.2 мин