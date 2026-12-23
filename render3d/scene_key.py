"""Что решает вид клипа 3D-сцены: её функции и всё, на что они ссылаются. Правка чужой сцены эту не перерисовывает."""
from __future__ import annotations

import ast
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLES = {"SHOTS", "HIT", "SCENES", "START", "END", "TONE", "PAL", "FSTOP", "COLORS_OF", "OPENING", "BUILD", "MOVES", "CAMERA",
          "LIGHT", "TAPES", "ALONE"}


def used(files: tuple, roots: list[str]) -> str:
    """Текст функций roots и всех, кого они зовут. files — ((файл, приставка имён в нём), …); первый — без приставки."""
    defs = {}
    for name, pre in files:
        src = (HERE / name).read_text(encoding="utf-8")
        for node in ast.parse(src).body:
            who = [node.name] if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else \
                [t.id for a in node.targets for t in ast.walk(a) if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else []
            for w in who:
                defs[pre + w] = (ast.get_source_segment(src, node), node, pre)
    todo, seen = list(roots), set()
    while todo:
        k = todo.pop()
        k = next((x for x in (k, "hero." + k.split(".")[-1], "kit." + k.split(".")[-1]) if x in defs), k)
        if k in seen or k not in defs or k.split(".")[-1] in TABLES:
            continue
        seen.add(k)
        _, node, pre = defs[k]
        for n in ast.walk(node):
            if isinstance(n, ast.Name):
                todo.append(pre + n.id)
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                todo.append(f"{n.value.id}.{n.attr}")
    return "\n".join(defs[k][0] for k in sorted(seen))
