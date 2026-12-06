# Шаг 4. Тестовые ролики (2026-12-06)

seed: `60001` (повторить тот же монтаж: run с этим seed)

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
- organic, 8.2 с, 4 планов, цвет black, сетка 117 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Where do you keep your condoms?» → «Midnight Black eco-leather.» → «Holds 2.» → «Where do you keep your condoms?»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.04 с, цена на экране: нет
- сценарий `2026-12-06_studio3d_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796312702902», 118 BPM, с 0.0 с; слова (Whisper): «But only love can bring you home»; -14.0 LUFS, пик -2.9 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «air.wav» 1.6 с, whoosh «swhoosh.wav» 1.9 с, flicker «flicker v1 c.wav» 2.0 с, magnet «gear click.wav» 2.5 с, hit «end hit.wav» 2.5 с, whoosh «soft whoosh 1.wav» 3.3 с, whoosh «swoosh 1.wav» 3.9 с, pop «pop.wav» 4.5 с, tick «phone tap 1.wav» 5.6 с
- HyperFrames: склейки по плану найдены 2/3; надпись 2 «Midnight Black eco-leather.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.988
- визуально (Claude): —
- проверка: ❌ план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.92 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.92 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## Время

- нарезка: 1.3 мин
- рендер: 3.3 мин
- загрузка на Диск: 2.7 мин
- всего: 12.8 мин