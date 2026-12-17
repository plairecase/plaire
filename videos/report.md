# Шаг 4. Тестовые ролики (2026-12-17)

seed: `26382` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-17** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

## Индекс
- годных планов: 25
- по сценам: street 6, hands 12, pocket_bag 0, wallet_before 0, studio 7, indoor_lifestyle 0, other 0
- по мирам: street_hands 7, gloves 7, studio_paper 7, lifestyle_other 4
- открытый чехол, видно 2 шт.: 0
- оба цвета в кадре: 1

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
- organic, 11.1 с, 5 планов, цвет black, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 62 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (studio_paper, black) → slow_open (street_hands, black, руки bare) → close_click (gloves, black, руки gloves) → cta (studio_paper, cognac)
- тексты: «What's in the box?» → «Arrives in a Plaire box» → «A condom case» → «Hidden magnetic closure» → «Gift for him · plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.32 с, цена на экране: нет
- сценарий `2026-12-17_x17a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → slow_open → close_click → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 37% ролика; гибрид: бит 4 — сцена с выносками (Holds 2); движение на склейке 2: угол 130.0° ≥ 45° (кадры едут в разные стороны); движение на склейке 4: угол 51.5° ≥ 45° (кадры едут в разные стороны)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1393.mov, IMG_1438.MOV
- чехол в кадре: план 1 IMG_1384.MOV: момент лучше (красивее/резче/с движением, +0.39) — сдвиг +0.25 с; план 3 6796620381629818176.MP4: чехол виден 70% → сдвиг +1.00 с, теперь 100%; план 4 IMG_1393.mov: момент лучше (красивее/резче, +1.09) — сдвиг +1.00 с
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 26.1 с; слов нет (Whisper); -14.1 LUFS, пик -1.0 dBTP; SFX: whoosh «air.wav» 0.3 с, whoosh «harsh whoosh 2.wav» 2.1 с, hit «hit 808.wav» 2.3 с, tick «phone tap 2.wav» 3.2 с, whoosh «soft whoosh 1.wav» 4.4 с, whoosh «soft whoosh 2.wav» 5.5 с, whoosh «sweep.wav» 6.8 с, pop «pop.wav» 7.4 с, magnet «click.wav» 8.0 с, hit «end hit.wav» 8.0 с, whoosh «harsh whoosh 1.wav» 8.5 с, rise «riser into hit.wav» 9.3 с
- качество (этап A): x264 crf 17, vmaf 97.86, 5895 кбит/с, 8.2 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 2 из 5 (кроп 0.0%, 0.0%); шумоподавление 0; шум планов 5.62, 5.55, 0.4, 14.09, 1.11
- качество (этап C): текст за чехлом: нет (был 2026-12-16 — не чаще 1 ролика из 3)
- HyperFrames: склейки по плану найдены 4/4
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами
- обложка: выключена (config covers.enabled)

## 02_script_organic
- organic, 12.5 с, 6 планов, цвет black, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 65 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (studio_paper, black) → slow_open (street_hands, black, руки bare) → open_inside (studio_paper, cognac) → a_fact_single (gloves, cognac, руки gloves) → cta (studio_paper, cognac)
- тексты: «Still in his wallet?» → «Stop keeping condoms / in your wallet» → «Give him a case instead» → «Holds 2» → «Order by Dec 20 for Christmas» → «Free EU shipping · Link in bio»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-17_x17b_mix_black` (problem_solution): a_introducing_open → a_detail_light_line → slow_open → open_inside → a_fact_single → cta; раскладка L3, анимация words, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #7D3617 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 35% ролика; гибрид: бит 4 — сцена с выносками (Hidden magnetic closure); движение на склейке 2: угол 169.9° ≥ 45° (кадры едут в разные стороны)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1438.MOV, IMG_1440.MOV, IMG_1948.MOV
- чехол в кадре: план 3 6796620381629818176.MP4: чехол виден 62% → сдвиг +1.00 с, теперь 100%; план 4 IMG_1440.MOV: момент лучше (красивее/резче, +0.68) — сдвиг +1.00 с; план 5 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; слов нет (Whisper); -14.0 LUFS, пик -2.3 dBTP; SFX: whoosh «air.wav» 0.2 с, whoosh «harsh whoosh 2.wav» 1.7 с, hit «hit 808.wav» 1.9 с, tick «click.wav» 2.5 с, whoosh «harsh whoosh 1.wav» 3.6 с, whoosh «soft whoosh 1.wav» 4.3 с, whoosh «swhoosh.wav» 5.4 с, tick «phone tap 3.wav» 6.2 с, shutter «shutter 3.wav» 7.5 с, whoosh «soft whoosh 2.wav» 8.1 с, whoosh «swoosh 1.wav» 9.8 с, rise «riser into hit.wav» 10.5 с
- качество (этап A): x264 crf 17, vmaf 97.95, 5843 кбит/с, 9.15 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 6 (кроп 2.0%); шумоподавление 0; шум планов 6.09, 5.04, 0.41, 8.29, 2.9, 1.1
- качество (этап C): текст за чехлом: нет (был 2026-12-16 — не чаще 1 ролика из 3)
- HyperFrames: склейки по плану найдены 5/5; надпись 3 «Give him a case instead» выходит из безопасной зоны (x 0–1080); надпись 5 «Order by Dec 20 for Christmas» выходит из безопасной зоны (x 0–912)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ с роликом 01_script_organic общих отрезков 4 > 1; тот же первый план, что в 01_script_organic; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 5.0 мин
- нарезка: 4.4 мин
- рендер: 5.3 мин
- обложки: 0.9 мин
- загрузка на Диск: 4.2 мин
- всего: 40.2 мин