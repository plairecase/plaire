# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `60381` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-16** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 9.5 с, 5 планов, цвет cognac, сетка 126 BPM
- монтаж по сценарию: мир studio_paper 60 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (studio_paper, black) → cta (studio_paper, black) → cta (gloves, cognac, руки gloves)
- тексты: «Secret Santa idea. / Bold one.» → «A condom case» → «Ultra-slim, eco-leather» → «€19 · No code needed» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %; Blender: light_sweep_cognac, dark_macro_edge_cognac (3.8 с)
- проверки: первая склейка 1.9 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.9 с, цена на экране: нет
- сценарий `2026-12-16_x16a_mix_cognac` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: Blender «light_sweep_cognac»; гибрид: хук и финал — сцены на поле #E7E2DA (чехол cognac), логотип — файл владельца; 3D 60% ролика; гибрид: бит 3 — тёмная 3D-вставка «dark_macro_edge_cognac» со вспышками на склейках
- исходники: IMG_1278.mov, IMG_1384.MOV, IMG_1438.MOV, lib3d/dark_macro_edge_cognac.mp4, lib3d/light_sweep_cognac.mp4
- чехол в кадре: план 3 IMG_1384.MOV: момент лучше (красивее/резче, +0.65) — сдвиг -0.82 с; план 5 IMG_1278.mov: чехол виден 0% → сдвиг -1.40 с, теперь 100%
- звук: музыка «ssstik.io_1795714331915.audio», 129 BPM, с 0.0 с; слов нет (Whisper); -13.8 LUFS, пик -1.0 dBTP; SFX: hit «end hit.wav» 1.9 с, whoosh «swoosh 2.wav» 5.5 с, magnet «tap.wav» 8.3 с, hit «end hit.wav» 8.3 с
- качество (этап A): x264 crf 17, vmaf 97.77, 4388 кбит/с, 5.23 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 5 (кроп 2.7%); шумоподавление 0; шум планов 5.78, 0.96, 0.14, 5.83, 1.18
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 4/4
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad; Нет руки ни в одном кадре, кейс везде закрыт — не видно презерватива внутри, не показано «Holds 2»; Первый кадр: «Secret Santa idea. Bold one.» не называет продукт, закрытый кейс похож на обычный кошелёк; Кадр 5 почти полностью чёрный, кейс едва виден как узкая полоска; текст «Ultra-slim, eco-leather» плохо связан с кадром
- проверка: ❌ визуально: text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.1 мин
- нарезка: 2.0 мин
- рендер: 1.3 мин
- обложки: 0.0 мин
- загрузка на Диск: 1.8 мин
- всего: 17.9 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.029
- Claude за сегодня $0.269, за месяц $0.27 из $10.00