# Шаг 4. Тестовые ролики (2026-12-04)

seed: `41124` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.1 с, 4 планов, цвет cognac, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Your condoms deserve better.» → «Looks like a mini wallet.» → «Holds 2.» → «Your condoms deserve better.»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-04_clear_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-переход не попал в кадр B — заменён склейкой
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796313092113», 136 BPM, с 21.5 с; слова (Whisper): «1. Dope the Dope the Dope the Dope the Dope the Dope the Dope the Dope the Dope »; -14.0 LUFS, пик -1.6 dBTP; SFX: tick «phone tap 4.wav» 0.7 с, whoosh «soft whoosh 2.wav» 1.7 с, pop «pop.wav» 2.2 с, tick «phone tap 2.wav» 2.8 с, pop «pop.wav» 4.4 с, magnet «tap.wav» 5.0 с, tick «phone tap 1.wav» 5.4 с
- HyperFrames: склейки по плану найдены 3/3; надпись 2 «Looks like a mini wallet.» видна в 3 строки (или фон пёстрый)
- попыток: 2 (взята 2-я); луп SSIM: 0.984
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 7.1 с, 4 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Your wallet crushes condoms.» → «Midnight Black eco-leather.» → «Two condoms. One slim case.» → «Your wallet crushes condoms.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель black, доля 3D 12 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-04_clear_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313378281», 144 BPM, с 3.4 с; слов нет (Whisper); -14.3 LUFS, пик -1.5 dBTP; SFX: tick «phone tap 2.wav» 0.9 с, whoosh «soft whoosh 1.wav» 1.4 с, whoosh «swhoosh.wav» 1.6 с, click «gear click.wav» 2.2 с, tick «phone tap 4.wav» 3.2 с, pop «pop.wav» 4.4 с, magnet «tap.wav» 5.0 с, tick «click.wav» 5.4 с
- HyperFrames: склейки по плану найдены 2/3; надпись 1 «Your wallet crushes condoms.» видна в 3 строки (или фон пёстрый); надпись 2 «Midnight Black eco-leather.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.997
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (76 кадр); визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## Время

- нарезка: 7.3 мин
- рендер: 6.3 мин
- загрузка на Диск: 1.3 мин
- всего: 26.1 мин