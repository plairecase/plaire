# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `36035` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-15** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 14.1 с, 7 планов, цвет black, сетка 136 BPM
- монтаж по сценарию: мир studio_paper 75 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (studio_paper, black) → a_fact_single (gloves, cognac, руки gloves) → open_inside (studio_paper, cognac) → a_fact_single (studio_paper, cognac) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «Gift for him / that isn't socks» → «A condom case» → «Looks like a mini wallet» → «Holds 2» → «Order by Dec 20 for Christmas» → «€19 for the first 20» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %; Blender: dark_macro_logo_black (2.2 с)
- проверки: первая склейка 2.2 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.21 с, цена на экране: нет
- сценарий `2026-12-15_x15a_mix_black` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → open_inside → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #C27F61 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 44% ролика; гибрид: бит 4 — сцена с выносками (Hidden magnetic closure); гибрид: бит 2 — тёмная 3D-вставка «dark_macro_logo_black» со вспышками на склейках
- исходники: IMG_1384.MOV, IMG_1438.MOV, IMG_1440.MOV, IMG_1948.MOV, lib3d/dark_macro_logo_black.mp4
- чехол в кадре: план 3 IMG_1948.MOV: чехол виден 0% → сдвиг +2.07 с, теперь 100%; план 6 IMG_1948.MOV: чехол виден 7% → сдвиг -0.96 с, теперь 100%
- звук: музыка «ssstik.io_1796313378281», 144 BPM, с 6.8 с; слов нет (Whisper); -14.3 LUFS, пик -1.5 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, flicker «flash flicker.wav» 2.2 с, hit «end hit.wav» 2.2 с, tick «phone tap 1.wav» 3.1 с, whoosh «soft whoosh 1.wav» 4.2 с, pop «pop.wav» 4.8 с, whoosh «harsh whoosh 2.wav» 6.0 с, whoosh «air.wav» 6.5 с, whoosh «swoosh 2.wav» 7.7 с, tick «phone tap 2.wav» 8.8 с, shutter «shutter clicks 2.wav» 10.1 с, whoosh «box slide 2.wav» 10.5 с, whoosh «swhoosh.wav» 11.6 с, rise «riser into hit.wav» 12.4 с
- качество (этап A): x264 crf 17, vmaf 98.11, 6399 кбит/с, 11.28 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 7 (кроп 0.0%); шумоподавление 0; шум планов 5.8, 0.36, 2.91, 8.3, 5.22, 0.89, 6.29
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 6/6; надпись 3 «Looks like a mini wallet» выходит из безопасной зоны (x 0–881); надпись 6 «€19 for the first 20» выходит из безопасной зоны (x 41–947)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.2 мин
- нарезка: 2.5 мин
- рендер: 2.7 мин
- обложки: 0.1 мин
- загрузка на Диск: 1.0 мин
- всего: 22.7 мин