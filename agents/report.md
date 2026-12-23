# ИИ-агенты: вечерний запуск — сценарий на 2026-12-27

- Разрешено на 2026-12-27: 12 сочетаний формат/цвет/мир; заблокировано ротацией: punchline
- Сцены на завтра: fountain (cognac), gloves (cognac)
- Сценарист: кандидатов 3 за 82 с (batch)
- Проверки кода: прошли 3 из 3
- Критик: победитель 2026-12-27_ai2_question_answer_cognac — 19 из 21 за 82 с (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 4617 | 0 | 3951 | 2691 | 0 | 0.0260 |
| critic | claude-sonnet-5-5 | batch | 1735 | 2112 | 0 | 1300 | 0 | 0.0083 |

Claude: за этот запуск $0.034; сегодня $0.159; за месяц $2.18 из $10.00 (writer $0.561, critic $0.132, director $0.387, scout $0.059)

## Победитель

**2026-12-27_ai2_question_answer_cognac** · формат question_answer · cognac · сцена fountain · 19 из 21

Хук (question): «Park date: where / is the condom?»

1. question_hook [open_action, 5 долей]: «Park date: where / is the condom?»
2. open_inside [open_inside, 4 долей]: «Right here, two.»
3. close_click [close_click, 5 долей]: «Nobody will / know.»
4. loop [луп, 2 долей]

TikTok:
```
Where is it, on a day date? plaire.eu #plaire #condomcase #datingtips
```
Instagram:
```
Where is it, on a day date? plaire.eu #plaire #condomcase #datingtips
```
Закреплённый: Where do you keep yours on a date? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | story | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-27_ai1_street_pov_cognac | 2 | 2 | 3 | 2 | 2 | 2 | 2 | 15 |
| 2026-12-27_ai2_question_answer_cognac | 3 | 3 | 2 | 3 | 3 | 2 | 3 | 19 |
| 2026-12-27_ai3_gloves_story_cognac | 2 | 2 | 3 | 2 | 2 | 2 | 2 | 15 |

**2026-12-27_ai1_street_pov_cognac**: hook — «POV: the fountain / date goes well» — зацепляет интригой свидания, но без слова про презерватив не сразу ясно, о чём ролик.; clarity — Строка «Two condoms in.» объясняет продукт, но чем он лучше кошелька или кармана — не сказано.; novelty — Механика POV новая на фоне архива с «now you <V> <X>» и problem_solution; формулировка свежая.; rhythm — Строки укорачиваются, вторая читается быстро, а третья «Stroll on, / prepared.» ложится на щелчок, но чуть длинновата.; text — Звучит естественно и спокойно, но «Two condoms in.» суховато и телеграфно.; captions — «The date went well.» коротко и в тоне, но не говорит про продукт; продукт несёт #condomcase.; story — Свидание → два презерватива → «prepared» связаны, каждая строка опирается на предыдущую, но неожиданности в щелчке нет.

**2026-12-27_ai2_question_answer_cognac**: hook — «Park date: where / is the condom?» — прямой вопрос со словом condom, останавливает скролл.; clarity — За три секунды ясно: футляр для презервативов, который прячет их на свидании; «Nobody will know» объясняет преимущество перед карманом.; novelty — Механика вопрос-ответ нова для архива, но сама тема свидания довольно привычная.; rhythm — Длинная первая строка открывает, «Right here, two.» читается мгновенно, «Nobody will / know.» коротко ставит точку на щелчке.; text — Живая разговорная речь, с лёгким юмором и уверенностью, без пошлости.; captions — «Where is it, on a day date?» — понятный крючок, но «it» без контекста слегка размыто.; story — Вопрос — ответ в кадре — закрытие: щелчок буквально делает его незаметным, «Nobody will know» оплачивает хук с лёгким сюрпризом.

**2026-12-27_ai3_gloves_story_cognac**: hook — «A condom case, / curated.» — необычно и остроумно, но эффект больше интеллектуальный, чем останавливающий.; clarity — Ясно, что это футляр для презервативов, но польза против кошелька или кармана не раскрыта.; novelty — Музейная подача в белых перчатках совершенно нова для архива.; rhythm — Строки короткие, но «Two condoms.» просто перечисление, а «Handled with / respect.» чуть длиннее нужного.; text — Остроумно и в духе бренда, но «curated» чуть претенциозно.; captions — «Handle with care.» в тоне, но не про продукт, продукт только в #condomcase.; story — Экспонат → два презерватива → бережное закрытие, связь есть, но «Handled with respect» подошла бы почти к любому крючку про музей, сюрприза нет.

## Кандидаты

- 2026-12-27_ai1_street_pov_cognac — street_pov, cognac, street_hands, pov: «POV: the fountain / date goes well» — прошёл проверки кода
- 2026-12-27_ai2_question_answer_cognac — question_answer, cognac, street_hands, question: «Park date: where / is the condom?» — прошёл проверки кода
- 2026-12-27_ai3_gloves_story_cognac — gloves_story, cognac, gloves, bold_claim: «A condom case, / curated.» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- коньячный чехол: сцен, где одним дублем видно «закрыт → открыли, внутри два → закрыли», 3 — снять новое место (бар, такси, спальня, спортзал): 8–10 с без остановки, чехол крупно, сверху место для надписи
- чёрный чехол: сцен, где одним дублем видно «закрыт → открыли, внутри два → закрыли», 2 — снять новое место (бар, такси, спальня, спортзал): 8–10 с без остановки, чехол крупно, сверху место для надписи

## Идеи сценариста для монтажёра (пока не умеет)

- Split-screen: crumpled foil on the left, the closed cognac case on the right, cut on the beat
- Macro pan over the cognac eco-leather edge with the magnet click as the only sound
