# ИИ-агенты: вечерний запуск — сценарий на 2026-12-22

- У соседнего дня сценарий уже есть (формат question_answer; цвет black) — этот его не повторяет
- Без чехла по утренней проверке «чехол в кадре» — вечером не беру: 1 планов
- Разрешено на 2026-12-22: 8 сочетаний формат/цвет/мир; заблокировано ротацией: нет; нужен studio3d (не было неделю)
- Сценарист: кандидатов 3 за 102 с (batch)
- Проверки кода: прошли 1 из 3
- Критик: лучший 2026-12-22_ai2_problem_solution_cognac — 14 из 21 за 102 с (batch)
- Доработка не прошла проверки кода — похожесть хука: «Condom ready, never crushed?» похож на ролик 2026-12-21 «Wallet crushes condoms.» (TF-IDF 0.24, эмб 0.38)
- Новый сценарий не вышел (лучший кандидат 2026-12-22_ai2_problem_solution_cognac: 14 из 21 < порога 15 — завтра шаблон daily_format) — остаётся прежний 2026-12-22_ai2_problem_solution_black

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 6240 | 5616 | 0 | 3632 | 0 | 0.0247 |
| critic | claude-sonnet-5-5 | batch | 1011 | 1820 | 0 | 473 | 0 | 0.0035 |
| writer | claude-sonnet-5-5 | batch | 6908 | 5616 | 0 | 1936 | 0 | 0.0169 |

Claude: за этот запуск $0.045; сегодня $0.146; за месяц $1.74 из $10.00 (writer $0.409, critic $0.095, director $0.180, scout $0.059)

## Победитель

**2026-12-22_ai2_problem_solution_black** · формат problem_solution · black · мир lifestyle_other · 16 из 21

Хук (pain): «Tired of crumpled condoms?»

1. problem_hook [in_hand, 5 долей]: «Tired of crumpled condoms?»
2. reveal_inside [open_inside, 5 долей]: «Two stay flat inside»
3. feature [close_click, 4 долей]: «Shuts with a click»
4. loop [луп, 2 долей]

TikTok:
```
Pockets are rough on foil. plaire.eu #plaire #condomcase #everydaycarry
```
Instagram:
```
Pockets are rough on foil. plaire.eu #plaire #condomcase #everydaycarry
```
Закреплённый: Where do you keep yours right now 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-22_ai2_problem_solution_black | 2 | 2 | 2 | 3 | 2 | 2 | 3 | 16 |

**2026-12-22_ai2_problem_solution_black**: hook — «Tired of crumpled condoms?» — понятная боль, но формула «Tired of…» довольно шаблонная и не цепляет визуально.; clarity — Слово condoms есть, и «Two stay flat inside» объясняет выгоду, но сравнения с кошельком или карманом нет.; novelty — Формат problem_solution с болью уже был дважды 21.12, но формулировка новая и отличается от студийных bold_claim.; rhythm — Действие в руке с первого кадра, затем открытый кейс с содержимым, клик и чистый луп.; text — Коротко и без корпоративщины, но тон скорее нейтральный, чем остроумный.; captions — «Pockets are rough on foil.» — спокойно и ясно, но чуть сухо и не про кейс; хэштеги на месте.; feasibility — Все биты используют перечисленные типы кадров, спецэффекты не нужны.

## Кандидаты

- 2026-12-22_ai1_studio3d_cognac — studio3d, cognac, studio_paper, fact: «Two condoms. Zero bulk.» — выбыл: нет кадров: cognac: нет кадра для бита 3 (open_inside: open_inside)
- 2026-12-22_ai2_problem_solution_black — problem_solution, black, lifestyle_other, pain: «Tired of crumpled condoms?» — прошёл проверки кода
- 2026-12-22_ai3_walletcheck_cognac — walletcheck, cognac, gloves, comparison: «Crumpled foil, or this?» — выбыл: монтаж: бит 2: «A condom case that stays flat» — 3 строки на экране в L2, максимум 2 (сократить в сценарии)

## Для форматов не хватает кадров — снять

- для формата gloves_story (black, перчатки) не хватает кадров: открывают чехол рукой — снять
- для формата gloves_story (cognac, перчатки) не хватает кадров: закрывают на магнит — снять
- для формата life_pov (black, жизнь (карман, сумка, вечер)) не хватает кадров: в кармане / сумке — снять
- для формата street_pov (black, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять
- для формата street_pov (cognac, улица, руки) не хватает кадров: открытый чехол, видно 2 внутри — снять

## Идеи сценариста для монтажёра (пока не умеет)

- Split-screen with a tiny case on one side and a macro of the stitching on the other, on a coloured field
- A click sound effect timed to the close on the beat
- Macro pan over the cognac texture before the first hook screen
