# ИИ-агенты: замер (этап 1) — сценарий на 2026-12-25

- Разрешено на 2026-12-25: 4 сочетаний формат/цвет/мир; заблокировано ротацией: punchline
- Сцены на завтра: gloves_black (black)
- Сценарист: кандидатов 3 за 62 с (batch)
- Проверки кода: прошли 3 из 3
- Критик: победитель 2026-12-25_ai1_gloves_story_black — 17 из 21 за 102 с (batch)
- Доработка сценариста принята

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 4233 | 0 | 4019 | 1503 | 0 | 0.0198 |
| critic | claude-sonnet-5-5 | batch | 1810 | 0 | 2145 | 1441 | 0 | 0.0133 |
| writer | claude-sonnet-5-5 | batch | 4922 | 4019 | 0 | 1381 | 0 | 0.0120 |

Claude: за этот запуск $0.045; сегодня $0.114; за месяц $2.29 из $10.00 (writer $0.593, critic $0.145, director $0.455, scout $0.059)

## Победитель

**2026-12-25_ai1_gloves_story_black** · формат gloves_story · black · сцена gloves_black · 17 из 21 · после доработки

Хук (pov): «POV: you curate / a condom case»

1. a_introducing_open [open_action, 5 долей]: «POV: you curate / a condom case»
2. open_inside [open_inside, 4 долей]: «Two, / under the strap.»
3. close_click [close_click, 5 долей]: «Exhibit closed / for the night.»
4. loop [луп, 2 долей]

TikTok:
```
White gloves for a condom case, because it earns them. plaire.eu #plaire #condomcase #giftforhim
```
Instagram:
```
White gloves for a condom case, because it earns them. plaire.eu #plaire #condomcase #giftforhim
```
Закреплённый: Which colour would you put in the museum, Cognac Brown or Midnight Black? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | story | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-25_ai1_gloves_story_black | 3 | 1 | 3 | 3 | 2 | 2 | 3 | 17 |
| 2026-12-25_ai2_question_answer_black | 2 | 1 | 1 | 2 | 2 | 2 | 1 | 11 |
| 2026-12-25_ai3_problem_solution_black | 2 | 2 | 1 | 2 | 2 | 2 | 1 | 12 |

**2026-12-25_ai1_gloves_story_black**: hook — Белые перчатки и «POV: you curate a rare exhibit» сразу интригуют, в беззвучной ленте это заметно.; clarity — Видно двух презервативов, но почему это лучше кошелька или кармана, не сказано; музейная метафора важнее пользы.; novelty — Музейная концепция и слово «exhibit» новые, в архиве ничего похожего; POV уже был, но формулировка другая.; rhythm — Строки сокращаются: «POV: you curate a rare exhibit» → «Two condoms, on display.» → «Exhibit closed for the night.», последняя точно на щелчке.; text — Естественно, остроумно и спокойно, не пошло; «you curate a rare exhibit» чуть искусственно.; captions — «Handled with white gloves, because it earns it.» понятно по видео и в тоне бренда; третий хэштег #giftforhim не про сам хук, но допустим.; story — Экспонат из строки 1 показан в строке 2 («on display») и закрыт в строке 3 щелчком: «Exhibit closed for the night» — маленький сюрприз, верный для щелчка.

**2026-12-25_ai2_question_answer_black**: hook — Вопрос «Is a condom case worth gloves?» цепляет и называет продукт, но формат вопроса уже много раз был.; clarity — Продукт понятен, но «kept safe» ничего не объясняет про преимущество перед кошельком.; novelty — Формат question_answer и механика вопроса уже были в архиве несколько раз; только перчатки новые.; rhythm — Строки короткие и ровные, но линия 3 не короче и не острее предыдущих, финал мягкий.; text — Естественный английский, но «Some things deserve care» звучит как общая фраза.; captions — «Why the gloves? Because small things deserve care.» понятно в паре с видео, но без него «the gloves» неясны.; story — Тема общая, но «Some things deserve care» подошла бы под любой хук; сюрприза нет.

**2026-12-25_ai3_problem_solution_black**: hook — «Where did that condom go?» узнаваемая боль, но на фоне с перчатками контраст слабый.; clarity — Понятно, что это чехол и что презервативы лежат на месте; преимущество перед карманом угадывается.; novelty — Боль и поиск уже были в архиве («<X> <V> out at <X>», «where is the <X>»); перчатки к тексту отношения не имеют.; rhythm — Строки короткие, финал на щелчке, но «Now you never fumble.» не заметно короче.; text — Живая речь, но «fumble» и «that condom» слегка неловки для спокойного тона бренда.; captions — «Find it in one calm move, not a frantic search.» понятно, но «it» зависит от видео.; story — Строки связаны, но визуал (медленные перчатки, музей) не про суету; «Now you never fumble» подошло бы под любой хук о поиске.

Просьбы критика: Line 2: добавь пользу, видимую в кадре, например что два презерватива лежат под ремешком, а не просто «on display»; максимум 4 слова.; Line 1: оставь музейный POV, но проверь, что слово «condom» или «case» звучит где-то до щелчка, чтобы за 3 секунды было ясно, что это чехол.

## Кандидаты

- 2026-12-25_ai1_gloves_story_black — gloves_story, black, gloves, pov: «POV: you curate / a rare exhibit» — прошёл проверки кода
- 2026-12-25_ai2_question_answer_black — question_answer, black, gloves, question: «Is a condom case / worth gloves?» — прошёл проверки кода
- 2026-12-25_ai3_problem_solution_black — problem_solution, black, gloves, pain: «Where did that / condom go?» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- коньячный чехол: сцен, где одним дублем видно «закрыт → открыли, внутри два → закрыли», 3 — снять новое место (бар, такси, спальня, спортзал): 8–10 с без остановки, чехол крупно, сверху место для надписи
- чёрный чехол: сцен, где одним дублем видно «закрыт → открыли, внутри два → закрыли», 3 — снять новое место (бар, такси, спальня, спортзал): 8–10 с без остановки, чехол крупно, сверху место для надписи

## Идеи сценариста для монтажёра (пока не умеет)

- Macro close-up of the strap holding two condoms, slow pan on eco-leather texture, magnet click sound
- Before/after cut: crumpled loose item versus tidy case, cut on the beat
