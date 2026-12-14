# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `72801` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-26** — фаза new_year, промо FIRST20 вкл, отсечка нет.
Не вышли: x26b (пропущенный день не переносится).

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
- organic, 10.7 с, 5 планов, цвет cognac, сетка 112 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → open_inside (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → cta (studio_paper, cognac) → cta (studio_paper, cognac)
- тексты: «Christmas money? / Spend it well.» → «Condom case, holds 2» → «Free EU shipping» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.13 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.14 с, цена на экране: нет
- сценарий `2026-12-26_x26a_studio_cognac_spare` (premium_product): a_introducing_open → open_inside → a_fact_single → cta → cta; раскладка L1, анимация words, звук sfx_only
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: ⚠️ без музыки (папка Music пустая); -13.9 LUFS, пик -3.1 dBTP; SFX: whoosh «air.wav» 0.2 с, tick «phone tap 1.wav» 2.7 с, tick «phone tap 3.wav» 3.7 с, whoosh «air.wav» 5.1 с, pop «pop.wav» 6.9 с, whoosh «soft whoosh 1.wav» 9.3 с
- HyperFrames: склейки по плану найдены 4/4
- попыток: 1 (взята 1-я); луп SSIM: 0.428
- визуально (Claude): —
- проверка: ❌ аудио 103 кбит/с < 256; луп разорван (SSIM 0.43 < 0.85); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: cover: failed — C4-B2-L1-G1-T4-M1 [IMG_1444.MOV@2.52]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.81 ≥ 0.75; C3-B3-L1-G1-T3-M3 [IMG_1438.MOV@1.52]: pHash близко к обложке 0

## Время

- нарезка: 2.2 мин
- рендер: 1.9 мин
- обложки: 6.5 мин
- загрузка на Диск: 2.1 мин
- всего: 18.2 мин