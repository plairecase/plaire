# Шаг 4. Тестовые ролики (_xmas_TEST)

seed: `73258` (повторить тот же монтаж: run с этим seed)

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
- organic, 10.0 с, 5 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 56 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_detail_light_line (gloves, cognac, руки gloves) → a_fact_single (studio_paper, black) → cta (studio_paper, black) → cta (gloves, cognac, руки gloves)
- тексты: «Secret Santa idea. / Bold one.» → «A condom case» → «Ultra-slim, eco-leather» → «€19 · No code needed» → «plaire.eu»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %; Blender: dark_macro_edge_cognac (1.9 с)
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.51 с, цена на экране: нет
- сценарий `2026-12-16_x16a_mix_cognac` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #E7E2DA (чехол cognac), логотип — файл владельца; 3D 44% ролика; гибрид: бит 3 — тёмная 3D-вставка «dark_macro_edge_cognac» со вспышками на склейках
- исходники: IMG_1278.mov, IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV, lib3d/dark_macro_edge_cognac.mp4
- чехол в кадре: план 2 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 3 IMG_1384.MOV: момент лучше (красивее/резче, +0.65) — сдвиг -0.85 с
- звук: музыка «ssstik.io_1796312915328», 99 BPM, с 22.1 с; слов нет (Whisper); -14.0 LUFS, пик -5.7 dBTP; SFX: whoosh «harsh whoosh 2.wav» 1.7 с, hit «hit 808.wav» 1.9 с, flicker «flash flicker.wav» 3.8 с, whoosh «soft whoosh 1.wav» 5.4 с, whoosh «box slide 2.wav» 7.3 с, magnet «tap.wav» 7.9 с, hit «end hit.wav» 7.9 с
- качество (этап A): x264 crf 17, vmaf 97.97, 5434 кбит/с, 6.81 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 0 из 5; без стабилизации: кроп 11.9% > 8%; шумоподавление 0; шум планов 1.14, 2.95, 0.15, 5.79, 0.63
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 4/4; надпись 2 «A condom case» выходит из безопасной зоны (x 27–843)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_not_cut, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad, looks_cheap; В кадре 1 корпус закрыт, презерватива не видно — понятно только по тексту «Secret Santa idea», который не называет продукт; Хук «Secret Santa idea. Bold one.» не называет выгоду или проблему, это скорее настроение; В кадрах 1–2 почти нет движения, кейс просто лежит статично
- проверка: ❌ «Ultra-slim, eco-leather» исчезает раньше конца плана; визуально: text_readable, text_not_cut, text_matches_shot, first_frame_explains_product, first_2s_has_motion, empty_background_ratio, looks_like_ad, looks_cheap; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 1.6 мин
- нарезка: 1.4 мин
- рендер: 1.3 мин
- обложки: 1.8 мин
- загрузка на Диск: 7.9 мин
- всего: 26.2 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.032
- Claude за сегодня $0.032, за месяц $0.36 из $10.00