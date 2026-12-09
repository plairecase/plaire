# Шаг 4. Тестовые ролики (2026-12-09)

seed: `3671` (повторить тот же монтаж: run с этим seed)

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
- тексты: «Your condoms need a case.» → «Hidden magnetic closure.» → «Holds 2.» → «Your condoms need a case.»
- 3D: переход t_spiral, 3D-планы нет, финал нет, модель cognac, доля 3D 12 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.65 с, цена на экране: нет
- сценарий `2026-12-09_studio3d_cognac` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1796312766440», 136 BPM, с 0.0 с; слова (Whisper): «I'm gonna lie if I take over and I stay another day If that's all right, you sou»; -14.0 LUFS, пик -6.2 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «air.wav» 1.4 с, whoosh «swhoosh.wav» 1.6 с, flicker «flicker v1 a.wav» 1.7 с, magnet «gear click.wav» 2.2 с, hit «end hit.wav» 2.2 с, whoosh «swoosh 2.wav» 3.3 с, hit «hit 808.wav» 3.5 с, tick «tap.wav» 4.4 с, tick «phone tap 3.wav» 5.3 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.992
- визуально (Claude): —
- проверка: ✅
- обложка: C2-B4-L4-G1-T1-M4, кадр IMG_1438.MOV@2.88, ΔE 0.31, попыток 1; лимит бюджета агентов — кадр по сумме баллов, без Claude; визуальная проверка обложки не выполнена (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.)

## 02_script_organic
- organic, 7.6 с, 4 планов, цвет black, сетка 126 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → loop (studio_paper, black)
- тексты: «Your condoms deserve better.» → «Ultra-slim eco-leather.» → «Holds 2.» → «Your condoms deserve better.»
- 3D: переход t_toss, 3D-планы нет, финал нет, модель black, доля 3D 13 %
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.9 с, цена на экране: нет
- сценарий `2026-12-09_studio3d_black` (premium_product): a_introducing_open → a_fact_single → open_inside → loop; раскладка L1, анимация reveal, звук music
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -14.3 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «soft whoosh 2.wav» 1.5 с, whoosh «swoosh 1.wav» 1.8 с, flicker «flicker v1 c.wav» 1.9 с, magnet «tap.wav» 2.4 с, hit «end hit.wav» 2.4 с, whoosh «sweep.wav» 3.6 с, hit «hit 808.wav» 3.8 с, pop «pop.wav» 4.2 с, tick «tap.wav» 5.2 с
- HyperFrames: склейки по плану найдены 2/2
- попыток: 1 (взята 1-я); луп SSIM: 0.972
- визуально (Claude): —
- проверка: ✅
- обложка: C3-B2-L5-G0-T3-M1, кадр IMG_1384.MOV@3.55, ΔE 0.47, попыток 1; Claude выключен до конца запуска (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.); кадр по сумме баллов (Claude выключен)

## Время

- нарезка: 4.6 мин
- рендер: 9.5 мин
- обложки: 6.9 мин
- загрузка на Диск: 5.9 мин
- всего: 41.1 мин