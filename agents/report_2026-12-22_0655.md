# ИИ-агенты: вечерний запуск — сценарий на 2026-12-23

- Разрешено на 2026-12-23: 24 сочетаний формат/цвет/мир; заблокировано ротацией: нет; нужен studio3d (не было неделю)
- Сценарист: кандидатов 3 за 123 с (batch)
- Проверки кода: прошли 0 из 3
- Из запаса — к критику: «magic», «detective»
- Критик: победитель 2026-12-23_bank_magic_black — 19 из 21 за 82 с (batch)

## Расход

| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |
|---|---|---|---|---|---|---|---|---|
| writer | claude-sonnet-5-5 | batch | 6562 | 0 | 5690 | 3393 | 0 | 0.0349 |
| critic | claude-sonnet-5-5 | batch | 1286 | 0 | 1820 | 800 | 0 | 0.0089 |

Claude: за этот запуск $0.044; сегодня $0.303; за месяц $1.90 из $10.00 (writer $0.480, critic $0.104, director $0.215, scout $0.059)

## Победитель

**2026-12-23_bank_magic_black** · формат punchline · black · мир street_hands · 19 из 21 · из запаса «magic»

Хук (bold_claim): «Now you see / condoms.»

1. a_introducing_open [open_action, 5 долей]: «Now you see / condoms.»
2. open_inside [open_inside, 4 долей]: «Both of them.»
3. close_click [close_click, 5 долей]: «Now you don't.»
4. loop [луп, 2 долей]

TikTok:
```
Nothing up my sleeve, two in my pocket. plaire.eu #plaire #condomcase #edc
```
Instagram:
```
Nothing up my sleeve, two in my pocket. plaire.eu #plaire #condomcase #edc
```
Закреплённый: Want to see it again? 👇

## Оценки критика

| кандидат | hook | clarity | novelty | rhythm | text | captions | feasibility | сумма |
|---|---|---|---|---|---|---|---|---|
| 2026-12-23_bank_magic_black | 2 | 2 | 3 | 3 | 3 | 3 | 3 | 19 |
| 2026-12-23_bank_detective_black | 2 | 2 | 2 | 3 | 3 | 2 | 3 | 17 |

**2026-12-23_bank_magic_black**: hook — «Now you see / condoms.» — интригующий фокус-приём, но слово condoms появляется неожиданно, без боли.; clarity — Понятно, что внутри презервативы и кейс скрывает их, но чем лучше кошелька — только намёк на дискретность.; novelty — Новый механизм: фокус «Now you see / Now you don't», в архиве такого нет, формат punchline новый.; rhythm — Действие с первого кадра, открытие с содержимым («Both of them.»), закрытие «Now you don't.» замыкает петлю.; text — Коротко, остроумно, спокойно; игра с фразой фокусника без пошлости.; captions — «Nothing up my sleeve, two in my pocket.» — остроумно, в тоне бренда и поддерживает тему фокуса.; feasibility — Только открыть и закрыть кейс в кадре, всё из списанных типов шотов.

**2026-12-23_bank_detective_black**: hook — «The case of the / missing condoms.» — игра слов с case, цепляет, но боль слабая.; clarity — Идея потерянных презервативов и кейса, который держит два вместе, читается, но игра слов отвлекает.; novelty — Детективный сюжет свежий, но механика pain-хука ближе к уже использованным в архиве.; rhythm — Открытие сразу, «Found: 2.» как выплата, «Case closed.» хорошо замыкает петлю.; text — Коротко, остроумно, спокойно, без пошлости.; captions — «Detectives checked every pocket.» — забавно, но без связи с продуктом менее ясно.; feasibility — Те же простые шоты открытия и закрытия кейса, ничего лишнего.

## Кандидаты

- 2026-12-23_ai1_studio3d_black — studio3d, black, studio_paper, question: «Condom without the bulge?» — выбыл: нет кадров: black: нет кадра для бита 3 (open_inside: open_inside)
- 2026-12-23_ai2_life_pov_black — life_pov, black, lifestyle_other, pain: «Crushed condom in your pocket?» — выбыл: похожесть хука: «Crushed condom in your pocket?» похож на ролик 2026-12-21 «Your wallet crushes condoms.» (TF-IDF 0.31, эмб 0.64)
- 2026-12-23_ai3_punchline_black — punchline, black, gloves, objection: «Not a tin. / A condom case.» — выбыл: нет кадров: black: нет кадра для бита 3 (close_click: close_click)
- 2026-12-23_bank_magic_black — punchline, black, street_hands, bold_claim: «Now you see / condoms.» — прошёл проверки кода
- 2026-12-23_bank_detective_black — punchline, black, street_hands, pain: «The case of the / missing condoms.» — прошёл проверки кода

## Идеи сценариста для монтажёра (пока не умеет)

- Split screen with a tiny case on the left and a huge macro of the stitching on the right, on a coloured 3D field.
- A before and after cut on the beat: a crumpled pocket turns into the case flat in a pocket.
