# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `94893` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-24** — фаза christmas, промо FIRST20 вкл, отсечка 2026-12-20.
Не вышли: x24b (пропущенный день не переносится).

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
- organic, 12.5 с, 5 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → open_inside (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → cta (studio_paper, cognac)
- тексты: «Merry Christmas / from Plaire» → «A one-person brand» → «Condom case, holds 2» → «Thanks for being here this year» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-24_x24a_studio_cognac_spare` (gift_behind): a_introducing_open → a_fact_single → open_inside → a_fact_single → cta; раскладка L1, анимация words, звук music
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; слов нет (Whisper); -14.0 LUFS, пик -2.7 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, whoosh «swoosh 1.wav» 2.3 с, hit «hit 808.wav» 2.5 с, tick «phone tap 1.wav» 3.1 с, whoosh «swhoosh.wav» 4.8 с, hit «hit 808.wav» 5.0 с, whoosh «soft whoosh 1.wav» 6.5 с, whoosh «swoosh 1.wav» 7.3 с, hit «hit 808.wav» 7.5 с, tick «click.wav» 8.2 с, tick «phone tap 1.wav» 9.4 с, whoosh «sweep.wav» 9.8 с, hit «end hit.wav» 10.0 с, whoosh «soft whoosh 2.wav» 10.9 с
- HyperFrames: склейки по плану найдены 4/4
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: cover: failed — C4-B2-L2-G1-T4-M1 [IMG_1444.MOV@2.40]: pHash близко к обложке 01_script_organic (2 < 12); SSIM с обложкой 01_script_organic 0.81 ≥ 0.75; C3-B3-L1-G1-T3-M3 [IMG_1438.MOV@1.52]: pHash близко к обложке 0

## Время

- нарезка: 3.9 мин
- рендер: 3.0 мин
- обложки: 7.6 мин
- загрузка на Диск: 1.2 мин
- всего: 28.0 мин