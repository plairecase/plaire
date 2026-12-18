# ИИ-агенты: вечерний запуск — сценарий на 2026-12-19

- 2026-12-19 — праздничный слот: утром ролик делает праздничный план, сценарий агентов — только для сравнения (тень)
- Разрешено на 2026-12-19: 6 сочетаний формат/цвет/мир; заблокировано ротацией: studio3d
- Сценарист: кандидатов 3 за 102 с (batch)
- Проверки кода: прошли 1 из 3
- Критик: лучший 2026-12-19_ai2_question_answer_cognac — 14 из 21 за 143 с (batch)
- Доработка не прошла проверки кода — похожесть хука: «Condom bulge / in your pocket» похож на ролик 2026-12-18 «Crushed condoms / in your pocket?» (TF-IDF 0.42, эмб 0.73); похожесть подписи TikTok: «A condom case that won't bulge in your pocket.» похож на ролик 2026-12-18 «Crushed in your pocket? Try a condom case» (TF-IDF 0.24)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 5056 | 0 | 5270 | 4177 | 0 | 0.0365 |
| critic | claude-sonnet-5-5 | batch | 1199 | 0 | 1740 | 682 | 0 | 0.0081 |
| writer | claude-sonnet-5-5 | batch | 5896 | 5270 | 0 | 1571 | 0 | 0.0140 |

Claude: за этот запуск $0.059; сегодня $0.089; за месяц $0.76 из $10.00 (writer $0.111, critic $0.025, director $0.026, scout $0.059)

## Победителя нет

лучший кандидат 2026-12-19_ai2_question_answer_cognac: 14 из 21 < порога 15 — завтра шаблон daily_format

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-19_ai2_question_answer_cognac | 2 | 1 | 1 | 2 | 2 | 3 | 3 | 14 |

**2026-12-19_ai2_question_answer_cognac**: hook — Вопрос «Is this really / a condom case?» интригует на беззвучном просмотре, но это уже пятый вопросительный хук подряд, поэтому сила средняя.; clarity — Понятно, что это чехол для презервативов, но нет ответа, чем он лучше кошелька или кармана; «Ultra-slim.» объясняет слабо.; novelty — Формат вопрос-ответ с хуком-вопросом повторяет большую часть недавних видео; новизна только в перчатках и spin-зуме.; rhythm — Есть действие в первом кадре и раскрытие чехла с содержимым как кульминация, но профиль после раскрытия ослабляет финал; петля пустая, без текста.; text — Тексты короткие, спокойные, без корпоративщины и пошлости; «Yes. Two condoms inside.» уверенно, но остроумия немного.; captions — «condom case» в первой строке, есть призыв (ссылка в bio, вопрос в закрепе), 4 и 3 релевантных хештега.; feasibility — Все биты используют перечисленные планы (in_hand, open_inside, profile, loop), без лишних эффектов.

Просьбы критика: Clarity: replace «Ultra-slim.» with a line that contrasts with a wallet or pocket, max 5 words, e.g. about not bulging in a pocket; Novelty: replace the hook «Is this really / a condom case?» with a pain or surprise hook that is not a question, max 5 words; Novelty: add a short on-screen line in the loop beat that closes the thought and ties back to the hook, max 3 words

## Кандидаты

- 2026-12-19_ai1_problem_solution_black — problem_solution, black, studio_paper, pain: «Condom creased again» — выбыл: похожесть подписи TikTok: «Crushed condoms are over with this condom case.» похож на ролик 2026-12-18 «Crushed in your pocket? Try a condom case» (TF-IDF 0.22)
- 2026-12-19_ai2_question_answer_cognac — question_answer, cognac, gloves, question: «Is this really / a condom case?» — прошёл проверки кода
- 2026-12-19_ai3_studio_to_life_cognac — studio_to_life, cognac, mix, fact: «Ultra-slim condom case / in eco-leather» — выбыл: похожесть подписи TikTok: «An ultra-slim condom case in cognac eco-leather.» похож на ролик 2026-12-16 «secret santa but make it brave 😏 ultra-slim eco-leather condom case → plaire.eu · €19 for the first 20» (TF-IDF 0.23); монтаж: бит 1: «Ultra-slim condom case / in eco-leather» — 3 строки на экране в L4, максимум 2 (сократить в сценарии)

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата life_pov (cognac, жизнь (карман, сумка, вечер)) не хватает кадров: открытый чехол, видно 2 внутри, в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split-screen 3D: a small case on the left, a giant macro of the stitching on the right, on a coloured field
- Before/after on the beat: a creased condom in the pocket, then a hard cut to the flat case
- ASMR macro fly-over of the edge with a magnet click sound effect at the close
