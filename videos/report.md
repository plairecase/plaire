# Шаг 4. Тестовые ролики (2026-12-17)

seed: `22357` (повторить тот же монтаж: run с этим seed)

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
- organic, 12.3 с, 6 планов, цвет black, сетка 117 BPM
- монтаж по сценарию: мир studio_paper 67 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → a_detail_light_line (studio_paper, black) → slow_open (street_hands, black, руки bare) → open_inside (studio_paper, cognac) → a_fact_single (gloves, cognac, руки gloves) → cta (studio_paper, cognac)
- тексты: «Still in his wallet?» → «Stop keeping condoms / in your wallet» → «Give him a case instead» → «Holds 2» → «Order by Dec 20 for Christmas» → «Free EU shipping · Link in bio»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 2.03 с, склейки на долях ✅, целые такты ✅, самый длинный план 2.56 с, цена на экране: нет
- сценарий `2026-12-17_x17b_mix_black` (problem_solution): a_introducing_open → a_detail_light_line → slow_open → open_inside → a_fact_single → cta; раскладка L3, анимация words, звук music; замечания монтажа: 3D-бит a_detail_light_line: гибрид — реальный план (3D в сценах гибрида); гибрид: хук — реальный кадр, финал — сцена на поле #7D3617 (чехол black), студийная декорация (подиум, арка, свет из окна), логотип — файл владельца; 3D 33% ролика; гибрид: бит 4 — сцена с выносками (Hidden magnetic closure)
- исходники: 6796620381629818176.MP4, IMG_1384.MOV, IMG_1438.MOV, IMG_1440.MOV, IMG_1948.MOV
- чехол в кадре: план 3 6796620381629818176.MP4: чехол виден 67% → сдвиг +1.00 с, теперь 100%; план 5 IMG_1948.MOV: чехол виден 0% → сдвиг +2.25 с, теперь 100%
- звук: музыка «ssstik.io_1796313308723», 118 BPM, с 0.0 с; слова (Whisper): «Maybe we can't jump the crowd like this pool without sound Where the crazy peopl»; -14.0 LUFS, пик -1.2 dBTP; SFX: whoosh «soft whoosh 1.wav» 1.8 с, hit «end hit.wav» 2.0 с, whoosh «swhoosh.wav» 3.9 с, whoosh «swoosh 1.wav» 5.9 с, shutter «shutter clicks 1.wav» 7.7 с, whoosh «harsh whoosh 1.wav» 9.4 с, magnet «gear click.wav» 10.1 с, hit «end hit.wav» 10.1 с
- качество (этап A): x264 crf 17, vmaf 97.7, 6054 кбит/с, 9.28 МБ, цвет bt709/bt709/bt709/tv; стабилизировано 1 из 6 (кроп 0.5%); шумоподавление 0; шум планов 5.56, 5.81, 0.41, 7.69, 2.94, 4.61
- качество (этап C): текст за чехлом: нет (был 2026-12-16 — не чаще 1 ролика из 3)
- HyperFrames: склейки по плану найдены 5/5; надпись 3 «Give him a case instead» выходит из безопасной зоны (x 36–1080); надпись 5 «Order by Dec 20 for Christmas» выходит из безопасной зоны (x 0–912)
- попыток: 1 (взята 1-я); луп SSIM: —
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами; подпись tiktok похожа на один из последних 10 роликов (1.00 ≥ 0.8); подпись instagram похожа на один из последних 10 роликов (1.00 ≥ 0.8)
- обложка: выключена (config covers.enabled)

## Время

- качество (этап A): 2.3 мин
- нарезка: 1.9 мин
- рендер: 2.8 мин
- обложки: 0.2 мин
- загрузка на Диск: 1.3 мин
- всего: 26.0 мин