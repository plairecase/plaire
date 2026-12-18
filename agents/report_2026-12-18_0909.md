# ИИ-агенты: вечерний запуск — сценарий на 2026-12-19

- 2026-12-19 — праздничный слот: утром ролик делает праздничный план, сценарий агентов — только для сравнения (тень)
- Разрешено на 2026-12-19: 6 сочетаний формат/цвет/мир; заблокировано ротацией: studio3d
- Сценарист: кандидатов 3 за 143 с (batch)
- Проверки кода: прошли 1 из 3
- Критик: лучший 2026-12-19_ai1_problem_solution_black — 13 из 21 за 122 с (batch)
- Доработка: критик 14 из 21 (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 5053 | 5362 | 0 | 4197 | 0 | 0.0263 |
| critic | claude-sonnet-5-5 | batch | 1178 | 0 | 1836 | 746 | 0 | 0.0086 |
| writer | claude-sonnet-5-5 | batch | 5942 | 5362 | 0 | 1671 | 0 | 0.0146 |
| critic | claude-sonnet-5-5 | batch | 1173 | 1836 | 0 | 725 | 0 | 0.0049 |

Claude: за этот запуск $0.054; сегодня $0.212; за месяц $0.88 из $10.00 (writer $0.206, critic $0.052, director $0.026, scout $0.059)

## Победителя нет

лучший кандидат 2026-12-19_ai1_problem_solution_black: 13 из 21 < порога 15 — завтра шаблон daily_format (доработка не помогла)

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-19_ai1_problem_solution_black | 2 | 2 | 1 | 2 | 2 | 2 | 2 | 13 |

**2026-12-19_ai1_problem_solution_black**: hook — Боль понятна и цепляет: «Condom foil torn / before the night?», но фраза чуть неуклюжая, а кадр hero_closed статичен.; clarity — Ясно, что это кейс для презервативов, который защищает фольгу. Но не показано, чем он лучше кошелька или кармана.; novelty — Формат problem_solution с pain-хуком и теми же битами (problem_hook → reveal_inside → feature → loop) уже был 12-18, структура повторяется.; rhythm — Логика ровная: проблема, раскрытие с содержимым, фича, луп. Но первый кадр — закрытый hero без действия, и два hero_closed в разных битах.; text — Коротко, без корпоративщины: «Holds 2.», «Slim eco-leather.» Тон спокойный, но хук звучит скорее тревожно, чем остроумно.; captions — Одна строка, тон ровный, есть condom case, plaire.eu и 3 хэштега. Формулировка «keeps two protected and ready» немного шаблонная.; feasibility — Все биты соответствуют перечисленным типам кадров, эффект zoom_blur заявлен, ничего лишнего не нужно.

Просьбы критика: Novelty: смени механику хука с боли про порванную фольгу на сравнение с кошельком или карманом (например, «Not a wallet.» или «Pocket-proof.»), максимум 4 слова; Clarity: в бите feature замени «Slim eco-leather.» на текст, объясняющий выигрыш перед карманом или кошельком, например «No more crushed foil.», максимум 5 слов; Rhythm: в первом бите поставь действие вместо статичного закрытого hero, например открытие кейса или рука, достающая его, в рамках доступных типов кадров

После доработки — **2026-12-19_ai1_problem_solution_cognac**: 14 из 21 (hook 1, clarity 3, novelty 1, rhythm 2, text 2, captions 2, feasibility 3)

## Кандидаты

- 2026-12-19_ai1_problem_solution_black — problem_solution, black, studio_paper, pain: «Condom foil torn / before the night?» — прошёл проверки кода
- 2026-12-19_ai2_question_answer_cognac — question_answer, cognac, gloves, question: «Where do condoms go / on a night out?» — выбыл: экран 1 «Where do condoms go / on a night out?»: 8 слов на экране, максимум 6; монтаж: бит 1: «Where do condoms go / on a night out?» — 3 строки на экране в L4, максимум 2 (сократить в сценарии)
- 2026-12-19_ai3_studio_to_life_cognac — studio_to_life, cognac, mix, pov: «POV: your condom case / is this slim» — выбыл: экран 1 «POV: your condom case / is this slim»: 7 слов на экране, максимум 6; монтаж: бит 1: «POV: your condom case / is this slim» — 3 строки на экране в L5, максимум 2 (сократить в сценарии); монтаж: бит 1: «POV: your condom case / is this slim» читается 2.05 с, а бит 2.00 с — сократить текст

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата life_pov (cognac, жизнь (карман, сумка, вечер)) не хватает кадров: открытый чехол, видно 2 внутри, в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Opening split screen: a small 3D case on the left and a macro of the stitching on the right, on a coloured field.
- A 'before and after' beat-synced swipe from a loose, creased foil to the closed case, using a whip cut on the beat.
- A SFX click on the magnetic close, with the text 'Click.' appearing exactly on the sound.
- A macro pan over the eco-leather texture on a coloured field, with no voice, ending on the logo.
