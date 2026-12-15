# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `69339` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-17** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

## Индекс
- годных планов: 27
- по сценам: street 11, hands 8, pocket_bag 0, wallet_before 0, studio 6, indoor_lifestyle 2, other 0
- по мирам: street_hands 12, gloves 7, studio_paper 6, lifestyle_other 2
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
- organic, 12.3 с, 6 планов, цвет black, сетка 117 BPM
- монтаж по сценарию: мир gloves 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → open_inside (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → a_fact_single (gloves, black, руки gloves) → cta (gloves, black, руки gloves)
- тексты: «Still in his wallet?» → «Stop keeping condoms / in your wallet» → «Give him a case instead» → «Holds 2» → «Order by Dec 20 for Christmas» → «Free EU shipping · Link in bio»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.56 с, цена на экране: нет
- сценарий `2026-12-17_x17b_gloves_black` (problem_solution): a_introducing_open → a_fact_single → open_inside → a_fact_single → a_fact_single → cta; раскладка L3, анимация words, звук music
- исходники: IMG_1393.mov, IMG_1945.mov, IMG_1948.MOV
- звук: музыка «ssstik.io_1796313308723», 118 BPM, с 0.0 с; слова (Whisper): «Maybe we can't jump the crowd like this pool without sound Where the crazy peopl»; -14.1 LUFS, пик -1.2 dBTP; SFX: whoosh «soft whoosh 1.wav» 0.2 с, whoosh «swhoosh.wav» 1.8 с, hit «end hit.wav» 2.0 с, pop «pop.wav» 2.5 с, whoosh «swoosh 2.wav» 3.9 с, hit «hit 808.wav» 4.1 с, whoosh «soft whoosh 1.wav» 4.8 с, whoosh «sweep.wav» 5.9 с, hit «hit 808.wav» 6.1 с, whoosh «soft whoosh 2.wav» 6.9 с, whoosh «swoosh 1.wav» 7.5 с, hit «hit 808.wav» 7.7 с, tick «click.wav» 8.2 с, whoosh «swhoosh.wav» 9.5 с, hit «end hit.wav» 9.7 с, whoosh «soft whoosh 2.wav» 11.0 с
- качество (этап A): x264 crf 17, vmaf 99.19, 16060 кбит/с, 24.63 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 4 из 6 (кроп 0.0%, 0.0%, 0.0%, 0.0%); шумоподавление 0; шум планов 3.29, 2.66, 10.27, 8.41, 1.27, 2.89
- HyperFrames: склейки по плану найдены 5/5, лишние склейки/вспышки на 5.67 с; надпись 1 «Still in his wallet?» выходит из безопасной зоны (x 0–1005); надпись 2 «Stop keeping condoms / in your wallet» выходит из безопасной зоны (x 172–1078); надпись 5 «Order by Dec 20 for Christmas» выходит из безопасной зоны (x 0–940); надпись 6 «Free EU shipping · Link in bio» выходит из безопасной зоны (x 0–1051)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись pinned_comment похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: cover: failed — нет годного кадра (отсеяно — чехол у края кадра: 12, нет места под текст: 8, чехол 2.0% кадра — мелко: 3, чехол 1.9% кадра — мелко: 2, чехол виден < 80 % (индекс): 2, чехол 3.3% кадра — мелко: 1, чехо

## Время

- качество (этап A): 3.6 мин
- нарезка: 3.2 мин
- рендер: 1.7 мин
- обложки: 1.3 мин
- загрузка на Диск: 2.1 мин
- всего: 20.3 мин