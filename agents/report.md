# ИИ-агенты: вечерний запуск — сценарий на 2026-12-23

- Разрешено на 2026-12-23: 20 сочетаний формат/цвет/мир; заблокировано ротацией: нет; нужен studio3d (не было неделю)
- Сценарист: кандидатов 3 за 102 с (batch)
- Проверки кода: прошли 0 из 3
- Новый сценарий не вышел (все кандидаты выбыли на проверках кода — завтра шаблон daily_format) — остаётся прежний 2026-12-23_ai3_question_answer_black

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 6563 | 0 | 5616 | 3537 | 0 | 0.0355 |

Claude: за этот запуск $0.035; сегодня $0.245; за месяц $1.84 из $10.00 (writer $0.445, critic $0.095, director $0.215, scout $0.059)

## Победитель

**2026-12-23_ai3_question_answer_black** · формат question_answer · black · мир lifestyle_other · 14 из 21 · после доработки

Хук (question): «Where do you keep condoms?»

1. question_hook [in_hand, 5 долей]: «Where do you keep condoms?»
2. answer [open_inside, 5 долей]: «Not in your wallet. Here.»
3. answer [close_click, 5 долей]: «Magnet clicks shut.»
4. loop [луп, 1 долей]

TikTok:
```
Where do you keep condoms? Here. plaire.eu #plaire #condomcase #minimalwallet
```
Instagram:
```
Where do you keep condoms? Here. plaire.eu #plaire #condomcase #minimalwallet
```
Закреплённый: Pocket, bag or somewhere else? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-23_ai3_question_answer_black | 2 | 1 | 3 | 2 | 2 | 1 | 3 | 14 |

**2026-12-23_ai3_question_answer_black**: hook — Прямой вопрос «Where do you keep condoms?» цепляет и интригует, но он довольно общий и без яркой боли.; clarity — Понятно, что это футляр для презервативов, но нет сравнения с кошельком или карманом и непонятно, чем он лучше.; novelty — Формат question_answer и вопросная механика совсем новые на фоне архива, где сплошь bold_claim и problem_solution.; rhythm — Действие в первом кадре, раскрытие с двумя презервативами как payoff и щелчок магнита; луч короткий, но петля из 1 юнита слабовата.; text — Короткий, спокойный, без корпоративщины: «Here. Slim, with two inside.» и «Magnet clicks shut.» в голосе бренда, но без остроумия.; captions — «Your bag has a new secret.» не связано с вопросом и сужает продукт до сумки; в TikTok и Instagram одинаково, хэштег #nightout случайный.; feasibility — Все биты используют перечисленные кадры (in_hand, open_inside, close_click, loop) и простые эффекты.

Просьбы критика: Clarity: change the answer line to «Not in your wallet. Here.» or similar, max 6 words, so the case is clearly better than a wallet or pocket.; Captions: replace «Your bag has a new secret.» with a hook phrase that echoes the question, e.g. «Where do you keep condoms? Here.», max 60 chars.; Captions: swap #nightout for a more fitting third hashtag such as #minimalwallet and keep #plaire #condomcase.

После доработки — **2026-12-23_ai3_question_answer_black**: 17 из 21 (hook 2, clarity 2, novelty 3, rhythm 2, text 3, captions 2, feasibility 3)

## Кандидаты

- 2026-12-23_ai1_studio3d_cognac — studio3d, cognac, studio_paper, bold_claim: «Two condoms. Zero bulge.» — выбыл: нет кадров: cognac: нет кадра для бита 3 (open_inside: open_inside)
- 2026-12-23_ai2_problem_solution_cognac — problem_solution, cognac, gloves, pain: «Crushed condom in your pocket?» — выбыл: похожесть хука: «Crushed condom in your pocket?» похож на ролик 2026-12-21 «Your wallet crushes condoms.» (TF-IDF 0.31, эмб 0.64)
- 2026-12-23_ai3_question_answer_black — question_answer, black, lifestyle_other, question: «Where do you keep condoms?» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split-screen 3D scale shot: a tiny case on the left, a giant macro of the stitching on the right
- Beat-synced before and after: a crushed wrapper in a pocket cuts to the slim case, with a click SFX on the close
- Macro pan across the eco-leather texture on a coloured 3D field, ending on a logo end card
