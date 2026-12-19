# ИИ-агенты: вечерний запуск — сценарий на 2026-12-20

- 2026-12-20 — праздничный слот: утром ролик делает праздничный план, сценарий агентов — только для сравнения (тень)
- Разрешено на 2026-12-20: 4 сочетаний формат/цвет/мир; заблокировано ротацией: studio3d
- Сценарист: кандидатов 3 за 62 с (batch)
- Проверки кода: прошли 3 из 3
- Критик: победитель 2026-12-20_ai1_problem_solution_cognac — 18 из 21 за 62 с (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 6601 | 0 | 5437 | 4372 | 0 | 0.0393 |
| critic | claude-sonnet-5-5 | batch | 1772 | 0 | 1836 | 1130 | 0 | 0.0111 |

Claude: за этот запуск $0.050; сегодня $0.326; за месяц $1.30 из $10.00 (writer $0.246, critic $0.063, director $0.026, scout $0.059)

## Победитель

**2026-12-20_ai1_problem_solution_cognac** · формат problem_solution · cognac · мир gloves · 18 из 21

Хук (pain): «Bent condom, again.»

1. problem_hook [in_hand, 5 долей]: «Bent condom, again.»
2. reveal_inside [open_inside, 5 долей]: «Holds 2.»
3. feature [profile, 5 долей]: «Ultra-slim.»
4. loop [луп, 1 долей]

TikTok:
```
A condom case that holds 2 and stays slim in any jacket. plaire.eu #plaire #condomcase #datenight
```
Instagram:
```
Keep it flat and safe in a slim condom case. Holds 2. plaire.eu #plaire #condomcase #mensaccessories
```
Закреплённый: Where does yours usually end up? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-20_ai1_problem_solution_cognac | 3 | 2 | 3 | 2 | 3 | 2 | 3 | 18 |
| 2026-12-20_ai2_question_answer_cognac | 2 | 2 | 3 | 2 | 2 | 3 | 3 | 17 |
| 2026-12-20_ai3_studio_to_life_black | 1 | 2 | 2 | 2 | 1 | 2 | 2 | 12 |

**2026-12-20_ai1_problem_solution_cognac**: hook — Боль-хук «Bent condom, again.» короткий, узнаваемый, останавливает скролл без звука.; clarity — Понятно, что это кейс для презервативов и защищает от помятости; сравнение с кошельком неявное.; novelty — Формат problem_solution и боль-хук новы: в архиве только bold_claim xmas.; rhythm — Действие в кадре сразу, открытый кейс с содержимым во втором бите, петля есть; профиль в конце слабее.; text — «Bent condom, again.», «Holds 2.», «Ultra-slim.» коротко, сухо, с лёгкой иронией.; captions — Тон ровный, ясно; TikTok-подпись чуть функциональна, но хороша.; feasibility — in_hand, open_inside и profile — штатные планы, спецэффектов не нужно.

**2026-12-20_ai2_question_answer_cognac**: hook — «Where do condoms live?» интригует, но слабее боли и не так остро.; clarity — Ответ «Here. Holds 2.» понятен, но преимущество перед кошельком не объяснено.; novelty — Вопрос-ответ — новая механика и структура относительно архива.; rhythm — Вопрос, раскрытие и закрытый кейс логичны, но финал hero_closed идёт после payoff, петля работает средне.; text — Остроумно, но «€29.» звучит как цена-продажа, выбивается из тона.; captions — Остроумная связка «cards have a home», тон бренда, ясно и коротко.; feasibility — Все планы доступны, формат простой.

**2026-12-20_ai3_studio_to_life_black**: hook — «Ultra-slim condom case» — сухая фактура, нет интриги, скролл не остановит.; clarity — Сразу ясно, что это кейс для презервативов, но выгода перед кошельком не показана.; novelty — Студия→жизнь — новая структура, но открытие a_introducing_open уже много раз было в архиве.; rhythm — Начинается со статичного закрытого кейса, а не с действия; payoff есть, петля есть.; text — «Ships to all EU countries» — корпоративная логистика, не бренд-голос и не к кадру in_hand.; captions — Ясно и по делу, но суховато.; feasibility — Планы есть, но «на улице» с in_hand — натяжка, а смесь миров рискованна.

## Кандидаты

- 2026-12-20_ai1_problem_solution_cognac — problem_solution, cognac, gloves, pain: «Bent condom, again.» — прошёл проверки кода
- 2026-12-20_ai2_question_answer_cognac — question_answer, cognac, gloves, question: «Where do condoms live?» — прошёл проверки кода
- 2026-12-20_ai3_studio_to_life_black — studio_to_life, black, mix, fact: «Ultra-slim condom case» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата life_pov (cognac, жизнь (карман, сумка, вечер)) не хватает кадров: открытый чехол, видно 2 внутри, в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split screen of a crumpled pocket on the left and a flat case on the right, cut on the beat.
- Macro pan across the stitching on a coloured field with a magnet click sound effect.
- A 3D case spinning on a Midnight Black field, then match-cut to a real hand holding it.
