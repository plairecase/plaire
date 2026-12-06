# Шаг 4. Тестовые ролики (2026-12-06)

seed: `69957` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.4 с, 4 планов, цвет cognac, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Stop carrying condoms loose.» → «Cognac Brown eco-leather.» → «Holds 2. Hidden magnet.» → «Stop carrying condoms loose.»
- 3D: переход t_flip_profile, 3D-планы нет, финал нет, модель cognac, доля 3D 13 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.78 с, цена на экране: нет
- сценарий `pro_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 29.8 с; слов нет (Whisper); -14.3 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «soft whoosh 1.wav» 1.4 с, whoosh «sweep.wav» 1.7 с, flicker «flicker v1 c.wav» 1.8 с, magnet «click.wav» 2.3 с, hit «end hit.wav» 2.3 с, whoosh «swhoosh.wav» 3.5 с, hit «end hit.wav» 3.7 с, pop «pop.wav» 4.1 с, tick «phone tap 1.wav» 5.1 с
- HyperFrames: склейки по плану найдены 2/3; надпись 2 «Cognac Brown eco-leather.» видна в 3 строки (или фон пёстрый)
- попыток: 1 (взята 1-я); луп SSIM: 0.99
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (66 кадр); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.82 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.91 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (0.83 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.91 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)

## 02_script_organic
- organic, 7.6 с, 4 планов, цвет black, сетка 126 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ❌
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «A home for your condoms.» → «Looks like a mini wallet.» → «Holds 2.» → «A home for your condoms.»
- 3D: переход t_tumble, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.9 с, цена на экране: нет
- сценарий `pro_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music; замечания монтажа: motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.5 LUFS, пик -1.5 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «soft whoosh 2.wav» 1.5 с, whoosh «swoosh 2.wav» 1.8 с, flicker «flicker v1 a.wav» 1.9 с, magnet «tap.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «swoosh 1.wav» 3.6 с, hit «end hit.wav» 3.8 с, whoosh «soft whoosh 2.wav» 4.5 с
- HyperFrames: склейки по плану найдены 2/3, лишние склейки/вспышки на 1.60 с
- попыток: 1 (взята 1-я); луп SSIM: 0.987
- визуально (Claude): —
- проверка: ❌ motion: посадка надписи 2 не на долю (68 кадр); пресеты текста отличаются от 01_script_organic меньше чем 3 (Apple motion §3.1); план: reading_time_ok; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись instagram похожа на один из последних 10 роликов (0.96 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.87 ≥ 0.8); подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.87 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.85 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (0.85 ≥ 0.8)

## Время

- нарезка: 3.9 мин
- рендер: 7.9 мин
- загрузка на Диск: 1.2 мин
- всего: 19.1 мин