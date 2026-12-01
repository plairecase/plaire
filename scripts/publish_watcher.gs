// Сторож автопостинга Plaire (Google Apps Script, аккаунт plairecase).
// Раз в минуту смотрит папку Plaire/_publish/queue. Если там появилось задание —
// запускает GitHub workflow «Публикация» (action=run_all), и ролик уходит через 1–3 минуты.
// Нужное свойство скрипта (Project Settings → Script properties): GITHUB_TOKEN —
// fine-grained токен GitHub только для репозитория plaire, право Actions: Read and write.
// Один раз запустить функцию setup (создаёт ежеминутный триггер).

const QUEUE_ID = '1Tw_gUjiMK9gJ8zahzJEBxbOUohS9S8EQ';
const REPO = 'plairecase/plaire';
const REF = 'claude/exciting-ride-up11d0';
const RETRY_MS = 20 * 60 * 1000;   // если задание висит 20 минут — запустить ещё раз

function check() {
  const props = PropertiesService.getScriptProperties();
  const it = DriveApp.getFolderById(QUEUE_ID).getFiles();
  let newest = 0, count = 0;
  while (it.hasNext()) {
    const f = it.next();
    if (f.isTrashed()) continue;
    count++;
    newest = Math.max(newest, f.getDateCreated().getTime());
  }
  if (!count) return;
  const last = Number(props.getProperty('lastDispatch') || 0);
  if (newest <= last && Date.now() - last < RETRY_MS) return;   // уже запущено
  const token = props.getProperty('GITHUB_TOKEN');
  if (!token) { console.log('Нет свойства GITHUB_TOKEN'); return; }
  const r = UrlFetchApp.fetch(`https://api.github.com/repos/${REPO}/actions/workflows/publish.yml/dispatches`, {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json' },
    payload: JSON.stringify({ ref: REF, inputs: { action: 'run_all' } }),
  });
  if (r.getResponseCode() === 204) {
    props.setProperty('lastDispatch', String(Date.now()));
    console.log(`Запущена публикация (${count} в очереди)`);
  } else {
    console.log('GitHub ответил ' + r.getResponseCode() + ': ' + r.getContentText().slice(0, 300));
  }
}

function setup() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('check').timeBased().everyMinutes(1).create();
  check();
}
