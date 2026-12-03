# Шаг 4. Тестовые ролики (2026-12-04)

seed: `37573` (повторить тот же монтаж: run с этим seed)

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
- organic, 12.5 с, 4 планов, цвет cognac, сетка 96 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, cognac) → a_hero_show_footage (studio_paper, cognac) → a_hero_show_3d (studio_paper, cognac) → loop (studio_paper, cognac)
- тексты: «Where do you keep yours?» → «Holds 2.» → «Hidden magnetic closure.» → «Where do you keep yours?»
- 3D: переход нет, 3D-планы нет, финал нет, модель cognac, доля 3D 0 %
- проверки: первая склейка 2.5 с, склейки на долях ✅, целые такты ✅, самый длинный план 3.76 с, цена на экране: нет
- сценарий `2026-12-03_trans3d_cognac` (premium_product): a_introducing_open → a_hero_show_footage → a_hero_show_3d → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-переход t_spin_match не встал: нет склейки, где чехол закрыт в конце A и начале B; 3D-бит a_hero_show_3d: 3D только в переходах (config edit.three_d) — на реальном плане
- исходники: IMG_1438.MOV, IMG_1440.MOV, IMG_1444.MOV
- звук: музыка «ssstik.io_1795714360011.audio», 96 BPM, с 0.0 с; слов нет (Whisper); -14.0 LUFS, пик -3.8 dBTP; SFX: whoosh «air.wav» 2.4 с, whoosh «box slide 1.wav» 5.6 с
- HyperFrames: склейки по плану найдены 3/3
- попыток: 1 (взята 1-я); луп SSIM: 0.988
- визуально (Claude): —
- проверка: ❌ визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## 02_script_organic
- organic, 7.4 с, 4 планов, цвет black, сетка 129 BPM
- монтаж по сценарию: мир studio_paper 100 % ✅ · руки ✅ · цвет ✅ · время чтения ✅
- планы: a_introducing_open (studio_paper, black) → open_inside (studio_paper, black) → a_detail_light_line (studio_paper, black) → loop (studio_paper, black)
- тексты: «Holds 2. / Ultra-slim.» → «Hidden magnet.» → «Midnight Black eco-leather.» → «Holds 2. / Ultra-slim.»
- 3D: переход нет, 3D-планы нет, финал нет, модель black, доля 3D 0 %
- проверки: первая склейка 1.87 с, склейки на долях ✅, целые такты ✅, самый длинный план 1.86 с, цена на экране: нет
- сценарий `2026-12-03_trans3d_black` (premium_product): a_introducing_open → open_inside → a_detail_light_line → loop; раскладка L1, анимация reveal, звук music; замечания монтажа: 3D-переход t_flip_profile не встал: нет склейки, где чехол закрыт в конце A и начале B; 3D-бит a_detail_light_line: 3D только в переходах (config edit.three_d) — на реальном плане; motion: удар акцента надписи 4 не на долю (не хватило места)
- исходники: IMG_1384.MOV, IMG_1386.MOV
- звук: музыка «ssstik.io_1796313035331», 129 BPM, с 21.9 с; слов нет (Whisper); -14.0 LUFS, пик -6.1 dBTP; SFX: magnet «phone tap 1.wav» 2.9 с
- HyperFrames: склейки по плану найдены 3/3
- попыток: 1 (взята 1-я); луп SSIM: 0.985
- визуально (Claude): —
- проверка: ❌ визуальный пакет отличается от 01_script_organic меньше чем в 3 полях; визуальная проверка не выполнена (тестовый запуск без Claude) — посмотрите ролик сами

## Время

- нарезка: 4.0 мин
- рендер: 2.5 мин
- загрузка на Диск: 3.7 мин
- всего: 21.9 мин