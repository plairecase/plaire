# ИИ-агенты: вечерний запуск — сценарий на 2026-12-21

- 2026-12-21 — праздничный слот: утром ролик делает праздничный план, сценарий агентов — только для сравнения (тень)
- Разрешено на 2026-12-21: 9 сочетаний формат/цвет/мир; заблокировано ротацией: нет; нужен studio3d (не было неделю)
- Сценарист: кандидатов 3 за 122 с (batch)
- Проверки кода: прошли 3 из 3
- Критик: победитель 2026-12-21_ai3_problem_solution_black — 16 из 21 за 122 с (batch)
- Доработка сценариста принята

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 6358 | 0 | 5437 | 4059 | 0 | 0.0375 |
| critic | claude-sonnet-5-5 | batch | 1820 | 0 | 1836 | 1425 | 0 | 0.0126 |
| writer | claude-sonnet-5-5 | batch | 7229 | 5437 | 0 | 1490 | 0 | 0.0149 |

Claude: за этот запуск $0.065; сегодня $0.128; за месяц $1.43 из $10.00 (writer $0.298, critic $0.076, director $0.026, scout $0.059)

## Победитель

**2026-12-21_ai3_problem_solution_black** · формат problem_solution · black · мир lifestyle_other · 16 из 21 · после доработки

Хук (pain): «Wallet crushes condoms.»

1. problem_hook [in_hand, 5 долей]: «Wallet crushes condoms.»
2. reveal_inside [open_inside, 4 долей]: «Room for two.»
3. feature [close_click, 4 долей]: «Hidden magnet closes it.»
4. loop [луп, 3 долей]

TikTok:
```
Stop crushing it in your wallet: a slim condom case with a hidden magnetic closure. plaire.eu #plaire #condomcase #everydaycarry
```
Instagram:
```
A slim condom case keeps a condom from getting crushed in your wallet. plaire.eu #plaire #condomcase #midnightblack
```
Закреплённый: Where did your last condom get crushed? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-21_ai1_studio3d_black | 2 | 3 | 1 | 3 | 2 | 2 | 3 | 16 |
| 2026-12-21_ai2_question_answer_cognac | 2 | 2 | 3 | 2 | 2 | 2 | 3 | 16 |
| 2026-12-21_ai3_problem_solution_black | 3 | 3 | 2 | 2 | 2 | 1 | 3 | 16 |

**2026-12-21_ai1_studio3d_black**: hook — Контраст «Cards in the wallet. / Condoms here.» интригует, но без боли и без слова case в первом кадре.; clarity — Разделение ролей кошелёк/кейс понятно, «Mini wallet look» и «Room for two» закрывают вопрос.; novelty — Структура studio3d с open_inside и hard_stop_loop повторяет два недавних видео; новизна только в формулировке хука.; rhythm — Чёткая логика: хук, факт, раскрытый кейс с содержимым, чистая петля.; text — Коротко и спокойно, но «Ultra-slim. Mini wallet look.» суховато и по-каталожному.; captions — Тон ровный, но повторяет экранный текст, а #giftforhim сужает аудиторию; TikTok и Instagram идентичны.; feasibility — Все биты на перечисленных кадрах hero_closed, open_inside и loop.

**2026-12-21_ai2_question_answer_cognac**: hook — Прямой вопрос «Where do you keep a condom?» цепляет, но он нейтральный и не болевой.; clarity — Ответ «Two, in their own case.» объясняет, что это кейс, но превосходство над кошельком не раскрыто.; novelty — Новый формат question_answer и мир gloves; в недавних вопрос был лишь с шаблоном <V> <X> again.; rhythm — Есть действие в первом кадре и payoff с открытым кейсом, но второй answer про профиль слабее и петля короткая.; text — Живо и лаконично, «Ultra-slim in Cognac Brown» немного каталожно.; captions — Читается легко, тон в голосе бренда, но заглушка #edc малоинформативна.; feasibility — in_hand, open_inside, profile и loop укладываются в формат.

**2026-12-21_ai3_problem_solution_black**: hook — Боль «Condom crushed in your wallet» узнаваема и останавливает скролл.; clarity — Проблема, решение «Room for two.» и магнит показывают, почему кейс лучше кошелька.; novelty — Формат problem_solution и боль-хук новые, но close_click и open_inside встречались в недавних.; rhythm — Логика проблема → кейс → фича понятна, но payoff с содержимым идёт вторым, а петля короткая.; text — Коротко и без корпоративности; «Condom crushed in your wallet» чуть грубовато для спокойного тона.; captions — Instagram-подпись упоминает цену €29, которой нет в сценарии, и не совпадает с TikTok; тон рекламный.; feasibility — in_hand, open_inside, close_click и loop соответствуют списку кадров.

Просьбы критика: Captions: Instagram-подпись переписать без цены и €, одной строкой в голосе TikTok-версии, например про то, что кейс защищает от раздавленного презерватива в кошельке; сохранить condom case, plaire.eu и 3 хештега с #plaire.; Hook: смягчить «Condom crushed in your wallet» до калмного варианта вроде «Wallet crushes condoms.» максимум 4 слова.; Rhythm: поменять порядок, чтобы open_inside с «Room for two.» стоял последним перед петлёй, а close_click шёл вторым.

## Кандидаты

- 2026-12-21_ai1_studio3d_black — studio3d, black, studio_paper, comparison: «Cards in the wallet. / Condoms here.» — прошёл проверки кода
- 2026-12-21_ai2_question_answer_cognac — question_answer, cognac, gloves, question: «Where do you keep a condom?» — прошёл проверки кода
- 2026-12-21_ai3_problem_solution_black — problem_solution, black, lifestyle_other, pain: «Condom crushed in your wallet» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата life_pov (cognac, жизнь (карман, сумка, вечер)) не хватает кадров: открытый чехол, видно 2 внутри, в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split screen: tiny 3D case on the left, huge macro of the stitching on the right
- Wallet-versus-case size compare in 3D on a coloured field
- SFX click on the magnet closing, synced to the beat
