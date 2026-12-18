# ИИ-агенты: вечерний запуск — сценарий на 2026-12-19

- 2026-12-19 — праздничный слот: утром ролик делает праздничный план, сценарий агентов — только для сравнения (тень)
- Разрешено на 2026-12-19: 6 сочетаний формат/цвет/мир; заблокировано ротацией: studio3d
- Сценарист: кандидатов 3 за 102 с (batch)
- Проверки кода: прошли 1 из 3
- Критик: лучший 2026-12-19_ai2_question_answer_black — 14 из 21 за 122 с (batch)
- Доработка: критик 12 из 21 (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 5053 | 0 | 5362 | 4928 | 0 | 0.0404 |
| critic | claude-sonnet-5-5 | batch | 1164 | 0 | 1746 | 747 | 0 | 0.0084 |
| writer | claude-sonnet-5-5 | batch | 5883 | 5362 | 0 | 1701 | 0 | 0.0147 |
| critic | claude-sonnet-5-5 | batch | 1159 | 1746 | 0 | 781 | 0 | 0.0052 |

Claude: за этот запуск $0.069; сегодня $0.158; за месяц $0.83 из $10.00 (writer $0.166, critic $0.039, director $0.026, scout $0.059)

## Победителя нет

лучший кандидат 2026-12-19_ai2_question_answer_black: 14 из 21 < порога 15 — завтра шаблон daily_format (доработка не помогла)

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-19_ai2_question_answer_black | 2 | 2 | 3 | 2 | 2 | 1 | 2 | 14 |

**2026-12-19_ai2_question_answer_black**: hook — Вопрос «Where does your condom live?» цепляет и немного забавен, но кадр статичный (закрытый кейс), без действия.; clarity — «Here. Holds 2.» показывает назначение, но чем лучше кошелька или кармана — не сказано; «condom case» в тексте не звучит.; novelty — Формат question_answer и формулировка новые, в недавних видео такого нет; ближайший — «why not just a <X>», но механика другая.; rhythm — Ответ с открытым кейсом на 2-м бите — хорошо, но первый кадр без действия, а третий бит снова закрытый кейс ослабляет финал; петля пустая.; text — Короткий и спокойный текст, с лёгким юмором; «Eco-leather. Ultra-slim.» — набор характеристик, суховато.; captions — В TikTok-подписи две фразы вместо одной строки, хэштегов 3, но Instagram-версия вводит «free EU shipping» вне сценария; формулировка «Give your condoms their own condom case» повторяет слово.; feasibility — Биты используют стандартные типы кадров (hero_closed, open_inside, loop), но зум-спин на закрытом кейсе при пустом тексте петли требует аккуратной сборки.

Просьбы критика: Captions: сократить TikTok до одной строки, например «Where your condom lives. Holds 2.» + plaire.eu + ровно 3 хэштега с #plaire; Captions: в Instagram убрать «free EU shipping» и оставить одну короткую строку без повторов слова condom; Hook: добавить действие в первый кадр, например руку, берущую кейс, и заменить третий бит «Eco-leather. Ultra-slim.» на короткую фразу про то, что внутри не мнётся, как в кошельке

После доработки — **2026-12-19_ai2_question_answer_black**: 12 из 21 (hook 2, clarity 2, novelty 2, rhythm 1, text 2, captions 1, feasibility 2)

## Кандидаты

- 2026-12-19_ai1_problem_solution_cognac — problem_solution, cognac, gloves, pain: «Creased condom, torn foil» — выбыл: похожесть подписи TikTok: «a condom case keeps flat and safe from creases» похож на ролик 2026-12-18 «why not just a wallet a condom case keeps flat closes with a and still looks like a mini wallet order by dec 20 for christmas» (TF-IDF 0.28)
- 2026-12-19_ai2_question_answer_black — question_answer, black, studio_paper, question: «Where does your condom live?» — прошёл проверки кода
- 2026-12-19_ai3_studio_to_life_cognac — studio_to_life, cognac, mix, fact: «Condom case that holds 2» — выбыл: похожесть подписи TikTok: «a condom case in that looks like a mini wallet» похож на ролик 2026-12-17 «a condom case that looks like a mini wallet gift for him sorted €19 for the first 20 buyers no code needed order by dec 20 for christmas» (TF-IDF 0.33)

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата life_pov (cognac, жизнь (карман, сумка, вечер)) не хватает кадров: открытый чехол, видно 2 внутри, в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split screen for the hook: small closed case on the left, a huge macro of the stitching on the right
- Beat-synced flip between a creased condom and the flat case, as a before and after transition
- SFX click on the magnet closing, with no voice
- A short ASMR macro pan along the edge of the case, ending on the logo end card
