# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `71136` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-15** — фаза gift, промо FIRST20 вкл, отсечка нет.
Не вышли: x15b (пропущенный день не переносится).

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
- organic, 12.5 с, 6 планов, цвет black, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_fact_single (studio_paper, black) → open_inside (studio_paper, black) → cta (studio_paper, black) → cta (studio_paper, black)
- тексты: «Gift for him / that isn't socks» → «A condom case» → «Looks like a mini wallet» → «Holds 2» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.5 с, цена на экране: нет
- сценарий `2026-12-15_x15a_studio_black` (gift_behind): a_introducing_open → open_inside → a_fact_single → open_inside → cta → cta; раскладка L1, анимация reveal, звук sfx_only
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: ⚠️ без музыки (папка Music пустая); -14.2 LUFS, пик -3.1 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «air.wav» 3.4 с, whoosh «soft whoosh 1.wav» 5.2 с, whoosh «air.wav» 7.1 с, whoosh «soft whoosh 1.wav» 9.0 с, whoosh «soft whoosh 2.wav» 11.4 с
- HyperFrames: склейки по плану найдены 5/5
- попыток: 1 (взята 1-я); луп SSIM: 0.792
- визуально (Claude): —
- проверка: ❌ аудио 120 кбит/с < 256; луп разорван (SSIM 0.79 < 0.85); визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: cover: failed — C4-B2-L2-G1-T4-M1 [IMG_1386.MOV@5.58]: pHash близко к обложке 01_script_organic (4 < 12); SSIM с обложкой 01_script_organic 0.76 ≥ 0.75; C3-B3-L3-G1-T3-M3 [IMG_1386.MOV@5.58]: pHash близко к обложке 0

## Время

- нарезка: 3.2 мин
- рендер: 2.7 мин
- обложки: 5.6 мин
- загрузка на Диск: 3.0 мин
- всего: 24.0 мин