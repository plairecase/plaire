# Шаг 4. Тестовые ролики (2026-12-09)

seed: `30434` (повторить тот же монтаж: run с этим seed)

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
- organic, 7.1 с, 4 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир gloves 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → close_click (gloves, black, руки gloves) → loop (gloves, black, руки gloves)
- тексты: «Your condoms need a case.» → «Holds 2.» → «Hidden magnetic closure.» → «Your condoms need a case.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.77 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.76 с, цена на экране: нет
- сценарий `2026-12-09_gloves_story_black` (premium_product): a_introducing_open → a_fact_single → close_click → loop; раскладка L1, анимация words, звук music
- исходники: IMG_1293.mov, IMG_1393.mov
- звук: музыка «ssstik.io_1796312766440», 136 BPM, с 0.0 с; слова (Whisper): «I'm gonna lie if I take over and I stay another day If that's all right, you sou»; -14.0 LUFS, пик -6.2 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «swoosh 1.wav» 1.6 с, hit «end hit.wav» 1.8 с, whoosh «air.wav» 2.4 с, whoosh «swoosh 2.wav» 3.3 с, hit «hit 808.wav» 3.5 с, magnet «gear click.wav» 4.5 с, hit «end hit.wav» 4.5 с
- HyperFrames: склейки по плану найдены 3/3; надпись 4 «Your condoms need a case.» выходит из безопасной зоны (x 0–1046)
- попыток: 1 (взята 1-я); луп SSIM: 0.899
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: C4-B1-L4-G2-T1-M4, кадр IMG_1293.mov@12.75, ΔE 0.33, попыток 1; лимит бюджета агентов — кадр по сумме баллов, без Claude; визуальная проверка обложки не выполнена (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.)

## Время

- нарезка: 3.6 мин
- рендер: 1.6 мин
- обложки: 3.6 мин
- загрузка на Диск: 3.2 мин
- всего: 20.0 мин