# ИИ-агенты: замер (этап 1) — сценарий на 2026-12-18

- Разрешено на 2026-12-18: 6 сочетаний формат/цвет/мир; заблокировано ротацией: studio3d
- Сценарист: кандидатов 3 за 82 с (batch)
- Проверки кода: прошли 2 из 3
- Критик: победитель 2026-12-18_ai2_problem_solution_black — 20 из 21 за 82 с (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 4352 | 0 | 5270 | 3524 | 0 | 0.0325 |
| critic | claude-sonnet-5-5 | batch | 1611 | 0 | 1740 | 896 | 0 | 0.0096 |

Claude: за этот запуск $0.042; сегодня $0.316; за месяц $0.64 из $10.00 (writer $0.060, critic $0.017, scout $0.059)

## Победитель

**2026-12-18_ai2_problem_solution_black** · формат problem_solution · black · мир studio_paper · 20 из 21

Хук (pain): «Crushed condoms / in your pocket?»

1. problem_hook [hero_closed, 5 долей]: «Crushed condoms / in your pocket?»
2. reveal_inside [open_inside, 4 долей]: «Two, kept flat.»
3. feature [hero_closed, 5 долей]: «Eco-leather. Ultra-slim.»
4. loop [луп, 2 долей]

TikTok:
```
Crushed in your pocket? Try a condom case
Eco-leather, holds 2, hidden magnetic closure
#condomcase #plaire #everydaycarry #midnightblack
```
Instagram:
```
A condom case that keeps two protected and flat, with a hidden magnetic closure. Free EU shipping · 14-day returns
Link in bio — plaire.eu
#condomcase #plaire #ecoleather
```
Закреплённый: What's the worst place you've found a crumpled condom? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-18_ai2_problem_solution_black | 3 | 3 | 3 | 2 | 3 | 3 | 3 | 20 |
| 2026-12-18_ai3_question_answer_cognac | 2 | 2 | 1 | 2 | 2 | 3 | 3 | 15 |

**2026-12-18_ai2_problem_solution_black**: hook — Боль-хук «Crushed condoms / in your pocket?» считывается сразу и цепляет без звука.; clarity — Сразу понятно, что это кейс для презервативов, и чем он лучше кармана: держит два плоскими.; novelty — Формат problem_solution с болевым хуком новый: в архиве только bold_claim и question с одинаковой структурой.; rhythm — Есть проблема, затем открытый кейс с содержимым и петля. Но первый кадр hero_closed статичен, действия нет.; text — «Two, kept flat.» и «Eco-leather. Ultra-slim.» короткие, спокойные, без корпоративного языка.; captions — «condom case» в первой строке, есть призыв «Link in bio», 4 релевантных хэштега в TikTok и 3 в Instagram.; feasibility — Все биты используют заявленные типы кадров, hero_closed и open_inside; эффектов сверх списка нет.

**2026-12-18_ai3_question_answer_cognac**: hook — Вопрос «Where do you carry / a condom?» понятен, но мягче боли, и вопрос-хук уже часто использовался.; clarity — Ответ «In a case. Holds 2.» понятен, но не объясняет, чем кейс лучше кошелька или кармана.; novelty — Question-хук повторяет почти половину архива; новизна только в паре question_answer и мире gloves.; rhythm — Начинается с in_hand, то есть с действия, и есть открытый кейс. Но структура ответа повторяется в двух битах.; text — Тексты короткие и чистые, но «Slim eco-leather» звучит как характеристика, без остроумия.; captions — «condom case» в первой строке, есть призыв и 4 хэштега в TikTok. Закреплённый вопрос вовлекает.; feasibility — Биты in_hand, open_inside и profile соответствуют форматам; type_on и zoom_blur не выходят за пакет.

## Кандидаты

- 2026-12-18_ai1_studio_to_life_cognac — studio_to_life, cognac, mix, fact: «Ultra-slim condom case / in eco-leather» — выбыл: похожесть подписи TikTok: «A condom case that looks like a mini wallet» похож на ролик 2026-12-15 «a condom case that looks like a mini wallet. gift for him, sorted 🎁 €19 for the first 20 buyers, no code needed → plaire.eu · order by Dec 20 for Christmas» (TF-IDF 0.40); монтаж: бит 1: «Ultra-slim condom case / in eco-leather» — 3 строки на экране в L1, максимум 2 (сократить в сценарии)
- 2026-12-18_ai2_problem_solution_black — problem_solution, black, studio_paper, pain: «Crushed condoms / in your pocket?» — прошёл проверки кода
- 2026-12-18_ai3_question_answer_cognac — question_answer, cognac, gloves, question: «Where do you carry / a condom?» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата life_pov (cognac, жизнь (карман, сумка, вечер)) не хватает кадров: открытый чехол, видно 2 внутри, в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split-screen 3D scale: a small case on the left and a huge macro of the stitching on the right, on a coloured field.
- Before/after wipe on a beat: a crumpled pack becomes a case, with a click SFX on the magnet.
- Slow macro pan over the eco-leather texture with the text revealing word by word on a coloured field.
