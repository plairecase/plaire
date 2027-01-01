# ИИ-агенты: вечерний запуск — сценарий на 2027-01-11

- Разрешено на 2027-01-11: 4 сочетаний формат/цвет/мир; заблокировано ротацией: punchline
- Сцены на завтра: gloves_black (black)
- Сценарист: кандидатов 3 за 62 с (batch)
- 2027-01-11_ai1_gloves_story_black: взяты его запасные строки «Why so careful / with this one?» → «A condom case, / holds two.» → «Eco-leather, / ultra-slim.» (как написано — похожесть хука: «Why white / gloves?» похож на ролик 2026-12-31 «White gloves / for a reason.» (TF-IDF 0.61, эмб 0.93))
- Проверки кода: прошли 2 из 3
- Из запаса — к критику: «inwallet», «whycase», «madefor»
- Критик: победитель 2027-01-11_bank_whycase_black — 18 из 21 за 82 с (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 4352 | 0 | 5486 | 1283 | 0 | 0.0217 |
| critic | claude-sonnet-5-5 | batch | 2995 | 0 | 2919 | 1845 | 0 | 0.0181 |

Claude: за этот запуск $0.040; сегодня $0.141; за месяц $0.14 из $10.00 (writer $0.043, critic $0.031, director $0.013, scout $0.054)

## Победитель

**2027-01-11_bank_whycase_black** · формат punchline · black · сцена gloves_black · 18 из 21 · из запаса «whycase»

Хук (question): «Why a case / for condoms?»

1. a_introducing_open [open_action, 5 долей]: «Why a case / for condoms?»
2. open_inside [open_inside, 4 долей]: «Keeps them / neat and flat.»
3. close_click [close_click, 5 долей]: «And it looks good.»
4. loop [луп, 2 долей]

TikTok:
```
A small case that makes a lot of sense.

An eco-leather condom case with a hidden magnet.
Order yours at plaire.eu. Link in bio.

#plaire #condomcase #mensfashion
```
Instagram:
```
A small case that makes a lot of sense.

An eco-leather condom case with a hidden magnet.
Order yours at plaire.eu. Link in bio.

#plaire #condomcase #mensfashion
```
Закреплённый: Foil or eco-leather? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | story | сумма |
|---|---|---|---|---|---|---|---|---|
| 2027-01-11_ai1_gloves_story_black | 2 | 2 | 3 | 2 | 1 | 2 | 1 | 13 |
| 2027-01-11_ai3_studio3d_black | 1 | 3 | 2 | 3 | 1 | 2 | 1 | 13 |
| 2027-01-11_bank_inwallet_black | 2 | 3 | 3 | 2 | 1 | 2 | 2 | 15 |
| 2027-01-11_bank_whycase_black | 3 | 2 | 2 | 3 | 3 | 2 | 3 | 18 |
| 2027-01-11_bank_madefor_black | 2 | 3 | 2 | 2 | 1 | 2 | 1 | 13 |

**2027-01-11_ai1_gloves_story_black**: hook — Вопрос «Why so careful with this one?» цепляет, но говорит о перчатках, а не о жизни зрителя.; clarity — «A condom case, holds two» понятно, но выгода лишь перечислена: материал и размер.; novelty — Механика «музейная бережность» новая, в архиве её нет.; rhythm — Строки короткие, но последняя — просто два признака, без точки.; text — «Why so careful with this one?» и «Eco-leather, ultra-slim.» — это телеграфный список без артиклей.; captions — «A condom case made with the care of a small treasure.» ясно, но слегка высокопарно.; story — Вопрос про осторожность не получает ответа: строки 2 и 3 — перечень характеристик.

**2027-01-11_ai3_studio3d_black**: hook — «No button. No zip.» — описание вещи, без обращения к зрителю, непонятно без продолжения.; clarity — «This condom case holds two» и «A hidden magnet» — ясно, что это и чем хорошо.; novelty — Отрицательный приём «No… No…» свежий, хотя тема магнита знакома.; rhythm — Короткие строки, последняя «A hidden magnet.» попадает на щелчок.; text — «No button. No zip.» — телеграфный стиль, без подлежащего, неясно, о чём речь.; captions — «This condom case closes with a hidden magnet.» понятно и добавляет деталь.; story — Это список свойств; строка 3 про магнит не отвечает на строку 1 и подошла бы к любому кейсу.

**2027-01-11_bank_inwallet_black**: hook — «Coins, receipts, condoms?» — ясный вопрос из жизни зрителя, но слегка похож на пункт перечня.; clarity — «Give condoms a case» и в подписи condom case; причина понятна: место отдельно от мелочи.; novelty — Новая механика: кошелёк с мелочью против отдельного кейса, в архиве её нет.; rhythm — Строки короткие, но «Like this one.» на щелчке слабовата.; text — «Give condoms a case.» звучит как приказ и странный оборот, слово «case» без «condom».; captions — «Your wallet has enough to carry.» естественно, но без видео не ясно, о чём речь.; story — Вопрос, ответ «case» и указание на кейс связаны, но строка 3 не даёт причины, просто указывает.

**2027-01-11_bank_whycase_black**: hook — «Why a case for condoms?» — прямой простой вопрос, спорит с привычкой зрителя, плюс «condoms» сразу.; clarity — Понятно, что кейс для презервативов, и есть польза: аккуратно и плоско, но «condom case» не произнесено.; novelty — Вопрос «зачем» уже был в архиве («why a X for X»), но формулировка иная.; rhythm — Три короткие строки, вторая читается быстро, последняя завершает на щелчке.; text — Простой разговорный английский, спокойный тон, понятно с первого раза.; captions — «A small case that makes a lot of sense.» естественно, но не называет condom case.; story — Вопрос, ответ про аккуратность, причина «looks good» — единое сообщение, хочется такой кейс.

**2027-01-11_bank_madefor_black**: hook — «Made only for condoms.» ясное утверждение, но не обращено к зрителю.; clarity — «This condom case» на экране и польза «только для презервативов», плюс свойства.; novelty — Формулировка «made for» свежая, но заявление-утверждение знакомо.; rhythm — Строка 2 очень короткая, строка 3 — три слова-прилагательных, ритм ровный.; text — «Slim. Soft. Magnetic.» — телеграфный список, без связи.; captions — «A proper case instead of a wallet pocket.» понятно и добавляет мысль.; story — Строка 3 — перечень свойств, подошла бы к любому кейсу; вопроса нет.

## Кандидаты

- 2027-01-11_ai1_gloves_story_black — gloves_story, black, gloves, question: «Why so careful / with this one?» — прошёл проверки кода
- 2027-01-11_ai2_problem_solution_black — problem_solution, black, gloves, pain: «Loose foil / gets crumpled.» — выбыл: «Loose foil / gets crumpled.»: мятая упаковка: на съёмке золотая обёртка в чехле сама мятая — кадр спорит с текстом — нужны простые слова, понятные с первого чтения; экран 3 «Two, ultra-slim.»: чехол уже закрыт, а строка про то, что внутри
- 2027-01-11_ai3_studio3d_black — studio3d, black, gloves, fact: «No button. / No zip.» — прошёл проверки кода
- 2027-01-11_bank_inwallet_black — punchline, black, gloves, pain: «Coins, receipts, / condoms?» — прошёл проверки кода
- 2027-01-11_bank_whycase_black — punchline, black, gloves, question: «Why a case / for condoms?» — прошёл проверки кода
- 2027-01-11_bank_madefor_black — punchline, black, gloves, bold_claim: «Made only / for condoms.» — прошёл проверки кода

## Для форматов не хватает кадров — снять

- чёрный чехол: сцен, где одним дублем видно «закрыт → открыли, внутри два → закрыли», 3 — снять новое место (бар, такси, спальня, спортзал): 8–10 с без остановки, чехол крупно, сверху место для надписи

## Идеи сценариста для монтажёра (пока не умеет)

- Add a macro shot of the magnet edge just before the click.
- Try a split screen of a crumpled foil and the flat case.
