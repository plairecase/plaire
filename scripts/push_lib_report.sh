#!/usr/bin/env bash
# Превью 3D-библиотеки Blender → ветка autoedit-reports, папка 3d_library/ (только 3D-рендеры и отчёт, без реальных
# кадров и ID Диска). Параллельные запуски тоже пишут в эту ветку — до 3 попыток с повторным fetch.
set -u
D=${REP_DIR:-3d_library}                 # папка в ветке (film — фильм с физикой)
files=()
for f in "$@"; do [ -f "$f" ] && files+=("$f"); done
[ ${#files[@]} -gt 0 ] || { echo "нечего выкладывать"; exit 0; }
git config user.name "plaire-autoedit"
git config user.email "plaire-autoedit@users.noreply.github.com"
for i in 1 2 3; do
  rm -rf rep; git worktree prune
  if git fetch -q origin autoedit-reports 2>/dev/null; then
    git worktree add -q rep FETCH_HEAD && git -C rep checkout -q -B autoedit-reports
  else
    git worktree add -q --orphan -b autoedit-reports rep
  fi
  rm -rf "rep/$D" && mkdir -p "rep/$D"
  for f in "${files[@]}"; do
    n=$(basename "$f"); [ "$n" = "plan_report.md" ] && n=report.md
    cp "$f" "rep/$D/$n"
  done
  (cd rep && git add -A && { git commit -q -m "3D-библиотека $(date -u +%F\ %H:%M) (run ${GITHUB_RUN_ID:-local})" || { echo "нечего коммитить"; exit 0; }; } && git push -q origin autoedit-reports) && exit 0
  echo "push не прошёл, попытка $i"; sleep $((i * 10))
done
exit 0
