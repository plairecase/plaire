# Plaire Auto-Edit

Автомонтаж роликов Plaire. Каждое утро GitHub Actions берёт исходники с Google Диска и кладёт в папку `Done` готовые ролики 9:16, обложки и подписи. Полная инструкция для Claude лежит в `.claude/skills/plaire-autoedit/SKILL.md`.

## Где мы сейчас

**Фаза 1, шаг 4:** шаблоны `p_one_line` и `n_statement`.

| шаг | что | статус |
|---|---|---|
| 1 | доступ к Диску, дерево папок, подтверждение путей | ✅ готово |
| 2 | `brand.json`, валидатор текста, `texts.json` | ✅ готово |
| 3 | индекс исходников с разметкой зрением | ✅ готово |
| 4 | шаблоны `p_one_line` и `n_statement` | — |
| 5 | обложки, подписи, `manifest.json`, проверка качества, отчёт | — |
| 6 | ежедневный запуск по расписанию, 7 дней без сбоев | — |

## Доступ к Google Диску (бесплатно, без Google Cloud)

Вход через rclone: это бесплатная программа, у которой уже есть своё проверенное Google приложение. Платная подписка и Google Cloud не нужны. Вход не истекает сам. Он слетает, только если вы отзовёте доступ в аккаунте Google («Безопасность → Сторонние приложения»).

1. Установите rclone на компьютер: https://rclone.org/downloads/
2. В терминале выполните `rclone authorize "drive"`, войдите в Google в открывшемся браузере, нажмите «Разрешить».
3. В терминале появится строка `{"access_token":…,"refresh_token":…}`. Скопируйте её целиком, от `{` до `}`.
4. Откройте папку Plaire на Диске. В адресе после `/folders/` стоит её ID.
5. Репозиторий → **Settings → Secrets and variables → Actions → New repository secret**:

| имя | что вставить |
|---|---|
| `GDRIVE_OAUTH_TOKEN` | строка из пункта 3 |
| `GDRIVE_ROOT_ID` | ID папки Plaire из пункта 4 |
| `ANTHROPIC_API_KEY` | ключ с https://console.anthropic.com (нужен с шага 3) |

6. **Actions → «Проверка Диска» → Run workflow.** В отчёте запуска появятся дерево папки Plaire и результат проверки записи. Скрипт создаёт только файл `_autoedit_state/healthcheck.txt` и больше ничего не меняет.

Запасной вариант (если когда-нибудь понадобится): сервисный аккаунт Google Cloud, секрет `GDRIVE_SA_JSON`. Писать в обычный «Мой диск» он не может, поэтому сейчас не используется.

## Правила

- Монтаж **ничего не публикует**. Он только кладёт файлы в `Done`. Публикацией занимается отдельный workflow «Публикация» (ниже).
- На Диске она пишет только в `Done` и `_autoedit_state`. Исходники, `3D`, `SFX` и `Music` не трогает.
- Секреты не попадают ни в код, ни в логи.

## Тексты

- Все факты, цвета, шрифт и запреты — только в `brand.json`. Поменять факт = поправить один файл.
- Банк хуков и CTA — `texts.json`. Добавили фразу → проверьте: `python3 -m qc.text_check`.
- Проверить одну фразу: `python3 -m qc.text_check "Holds 2. Feels like nothing."`

## Публикация (отдельно от монтажа)

Во вкладке Claude «Plaire — публикации» кнопка «Опубликовать» кладёт задание в `Plaire/_publish/queue`.
Сторож Google Apps Script (`scripts/publish_watcher.gs`, аккаунт plairecase) раз в минуту видит задание и запускает
workflow **«Публикация»** (`.github/workflows/publish.yml`, код `scripts/publish.py`): Instagram Reels публикуется сразу,
TikTok приходит черновиком во «Входящие» приложения. Ролик уходит через 1–3 минуты после нажатия.
Запасной проход по очереди по расписанию ≈ 11:40 и 17:40 по Таллину.
Результат — `Plaire/_publish/done/<id>.json`, вкладка показывает его сама.

| где | имя | что |
|---|---|---|
| Secrets | `IG_ACCESS_TOKEN` | токен Instagram (Meta → приложение Plaire Autopost → Instagram API → Generate token) |
| Secrets | `TIKTOK_CLIENT_SECRET` | Client secret приложения TikTok |
| Variables | `TIKTOK_CLIENT_KEY` | Client key приложения TikTok (не секрет, нужен в ссылке входа) |

Вход TikTok: Actions → Публикация → Run workflow → `tiktok_url` → открыть ссылку из лога → разрешить →
скопировать адрес `plaire.eu/?code=…` → Run workflow → `tiktok_auth`, в поле code вставить адрес (код живёт несколько минут).
Проверка без публикации: действие `check`. Опубликовать очередь сразу: `run_all`.
