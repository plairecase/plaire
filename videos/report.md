# Шаг 4. Тестовые ролики (2026-12-16)

seed: `30969` (повторить тот же монтаж: run с этим seed)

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
- organic, 10.4 с, 5 планов, цвет cognac, сетка 92 BPM
- монтаж по сценарию: мир studio_paper 56 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, cognac, руки gloves) → a_detail_light_line (studio_paper, cognac) → a_fact_single (studio_paper, black) → cta (gloves, cognac, руки gloves) → cta (studio_paper, black)
- тексты: «Secret Santa idea. / Bold one.» → «A condom case» → «Ultra-slim, eco-leather» → «€19 · No code needed» → «plaire.eu»
- 3D: переход нет, 3D-планы light_line, финал нет, модель cognac, доля 3D 19 %
- проверки: первая склейка 2.6 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.6 с, цена на экране: нет
- сценарий `2026-12-16_x16a_mix_cognac` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → cta → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-переход не попал в кадр B — заменён склейкой
- исходники: IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV
- чехол в кадре: план 1 IMG_1948.MOV: чехол виден 70% → сдвиг +0.96 с, теперь 100%; план 4 IMG_1948.MOV: чехол виден 0% → сдвиг +2.00 с, теперь 100%
- звук: музыка «ssstik.io_1796313221517», 92 BPM, с 10.7 с; слова (Whisper): «I fell on my face, I got up and on, I fell on my face, and up on my own, I fell »; -14.1 LUFS, пик -1.0 dBTP; SFX: whoosh «soft whoosh 2.wav» 0.2 с, hit «end hit.wav» 2.6 с, whoosh «harsh whoosh 1.wav» 6.3 с
- качество (этап A): x264 crf 17, vmaf 98.05, 7714 кбит/с, 10.03 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 5 (кроп 0.0%); шумоподавление 0; шум планов 2.97, 1.11, 6.09, 0.85, 5.02
- качество (этап C): текст за чехлом: нет (над чехлом нет места под надпись)
- HyperFrames: склейки по плану найдены 4/4; надпись 1 «Secret Santa idea. / Bold one.» выходит из безопасной зоны (x 0–882); надпись 4 «€19 · No code needed» выходит из безопасной зоны (x 0–906)
- попыток: 3 (взята 3-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, shots_feel_continuous, text_matches_shot, one_location, first_frame_explains_product, hook_states_benefit, looks_cheap; В первом кадре нет открытого кейса и презерватива — товар выглядит как обычный кошелёк, а хук «Secret Santa idea. Bold one.» не называет пользу; Текст в кадре 3 размыт и бледный на светлом фоне, плохо читается; Текст «Ultra-slim, eco-leather» в кадре 6 размыт и контрастность низкая
- проверка: ❌ визуально: text_readable, shots_feel_continuous, text_matches_shot, one_location, first_frame_explains_product, hook_states_benefit, looks_cheap; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 3.5 мин
- нарезка: 3.1 мин
- рендер: 7.7 мин
- обложки: 0.1 мин
- загрузка на Диск: 2.2 мин
- всего: 30.1 мин
- Claude (визуальная проверка): 8 запросов ≈ $0.099
- Claude за сегодня $0.107, за месяц $0.11 из $10.00