# Шаг 4. Тестовые ролики (2026-12-04)

seed: `88291` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.6 с, 4 планов, цвет cognac, сетка 126 BPM
- монтаж по сценарию: мир studio_paper 62 % ❌ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → a_context (street_hands, cognac, руки bare) → loop (studio_paper, cognac)
- тексты: «Condoms, carried right.» → «Ultra-slim eco-leather.» → «Hidden magnetic closure.» → «Condoms, carried right.»
- 3D: переход t_spin_match, 3D-планы нет, финал нет, модель cognac, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.86 с, цена на экране: нет
- сценарий `2026-12-04_street2_cognac` (premium_product): a_introducing_open → a_fact_single → a_context → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1444.MOV, IMG_8801.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.6 LUFS, пик -1.5 dBTP; SFX: whoosh «soft whoosh 1.wav» 1.5 с, whoosh «swhoosh.wav» 1.8 с, magnet «gear click.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «box slide 2.wav» 3.7 с, pop «pop.wav» 4.8 с
- HyperFrames: склейки по плану найдены 2/3, лишние склейки/вспышки на 1.53 с; надпись 3 «Hidden magnetic closure.» выходит из безопасной зоны (x 0–1080)
- попыток: 1 (взята 1-я); луп SSIM: 0.985
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (83 кадр); план: world_consistency; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## 02_script_organic
- organic, 8.2 с, 4 планов, цвет black, сетка 117 BPM
- монтаж по сценарию: мир studio_paper 62 % ❌ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → close_click (street_hands, black, руки bare) → loop (studio_paper, black)
- тексты: «Where do you keep your condoms?» → «In a slim eco-leather case.» → «Hidden magnetic closure.» → «Where do you keep your condoms?»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 3.07 с, цена на экране: нет
- сценарий `2026-12-04_street2_black` (premium_product): a_introducing_open → a_fact_single → close_click → loop; раскладка L1, анимация words, звук music
- исходники: 6796620381629818176.MP4, IMG_1384.MOV
- звук: музыка «ssstik.io_1796312702902», 118 BPM, с 0.0 с; слова (Whisper): «But only love can bring you home»; -14.0 LUFS, пик -2.9 dBTP; SFX: whoosh «soft whoosh 1.wav» 1.6 с, whoosh «swoosh 2.wav» 1.9 с, magnet «gear click.wav» 2.5 с, hit «end hit.wav» 2.5 с, pop «pop.wav» 5.1 с, magnet «tap.wav» 5.8 с, hit «end hit.wav» 5.8 с
- HyperFrames: склейки по плану найдены 2/3; надпись 2 «In a slim eco-leather case.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.852
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (89 кадр); план: world_consistency; план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.84 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## Время

- нарезка: 3.0 мин
- рендер: 5.4 мин
- загрузка на Диск: 5.5 мин
- всего: 22.8 мин