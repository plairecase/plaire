# Шаг 4. Тестовые ролики (2026-12-20)

seed: `69438` (повторить тот же монтаж: run с этим seed)

**Праздники 2026-12-20** — фаза gift, промо FIRST20 вкл, отсечка 2026-12-20.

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
- organic, 13.0 с, 6 планов, цвет cognac, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 32 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (gloves, cognac, руки gloves) → a_detail_light_line (studio_paper, black) → a_fact_single (gloves, cognac, руки gloves) → a_fact_single (studio_paper, cognac) → a_fact_single (street_hands, black, руки bare) → cta (street_hands, cognac)
- тексты: «A one-person brand» → «Condom case, holds 2» → «Shipping across the EU» → «Arrives in a Plaire box» → «Order today for Christmas» → «Thanks for being here · plaire.eu»
- 3D: гибрид — сцены feature, end, пролёт на склейке 1→2, доля 3D 36 %
- проверки: первая склейка 2.33 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.32 с, цена на экране: нет
- сценарий `2026-12-20_x20a_mix_cognac` (gift_behind): a_introducing_open → a_detail_light_line → a_fact_single → a_fact_single → a_fact_single → cta; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #E7E2DA (чехол cognac), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 36% ролика; гибрид: бит 3 — сцена с выносками (Eco-leather); гибрид: 3D-пролёт чехла (black, целиком) на склейке 1→2, фон — рывок за ним; движение на склейке 4: угол 172.3° ≥ 45° (кадры едут в разные стороны)
- исходники: 4811470066641041424 2.MP4, 6796620381629818176.MP4, IMG_1278.mov, IMG_1384.MOV, IMG_1438.MOV, IMG_1948.MOV
- чехол в кадре: план 1 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%; план 5 6796620381629818176.MP4: чехол виден 62% → сдвиг +1.00 с, теперь 100%
- звук: музыка «ssstik.io_1796312983625», 129 BPM, с 26.1 с; слов нет (Whisper); -14.0 LUFS, пик -1.0 dBTP; SFX: whoosh «sweep.wav» 2.1 с, whoosh «harsh whoosh 1.wav» 2.2 с, hit «hit 808.wav» 2.3 с, pop «pop.wav» 2.8 с, whoosh «swoosh 2.wav» 4.4 с, tick «tap.wav» 4.9 с, tick «phone tap 3.wav» 5.5 с, whoosh «soft whoosh 2.wav» 6.8 с, whoosh «soft whoosh 1.wav» 7.3 с, shutter «shutter 3.wav» 8.8 с, tick «click.wav» 9.2 с, whoosh «swoosh 1.wav» 10.4 с, rise «riser into hit.wav» 11.1 с, whoosh «air.wav» 11.5 с
- качество (этап A): x264 crf 17, vmaf 98.11, 6455 кбит/с, 10.49 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 6 (кроп 2.0%); без стабилизации: кроп 11.9% > 8%; шумоподавление 0; шум планов 2.88, 5.62, 0.54, 1.1, 0.41, 3.22
- качество (этап C): текст за чехлом: нет (раскладка L1: мелкий шрифт за чехлом читается как обрезанный (QC 16.12))
- HyperFrames: склейки по плану найдены 5/5
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): ❌ text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion; Первый кадр: закрытый кошелёк без презерватива, хук «A one-person brand» не называет продукт и не говорит о пользе; Хук — про бренд, а не про проблему или выгоду; продукт назван только на третьем кадре; Текст «Condom case, holds 2» показан на закрытом чехле, двух презервативов не видно
- проверка: ❌ визуально: text_readable, text_matches_shot, first_frame_explains_product, first_2s_has_motion
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.6 мин
- нарезка: 2.2 мин
- рендер: 2.0 мин
- обложки: 0.0 мин
- загрузка на Диск: 1.2 мин
- всего: 28.2 мин
- Claude (визуальная проверка): 2 запросов ≈ $0.030
- Claude за сегодня $0.030, за месяц $1.33 из $10.00