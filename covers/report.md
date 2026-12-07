# Обложки v3 — проверка на 10 роликах

- 2026-12-06/10 · cognac: ✅ C2-B1-L1-G0-T1-M2, кадр IMG_1444.MOV@0.28, ΔE 0.31, текст «Not in your / *wallet* anymore.», попыток 1, маска birefnet-general IoU 0.971; publish.py: читает как есть; выбор кадра без Claude (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.)
- 2026-12-06/11 · black: ✅ C4-B2-L4-G1-T4-M1, кадр IMG_1384.MOV@2.85, ΔE 0.46, текст «Carry two, / *quietly*.», попыток 1, маска birefnet-general IoU 0.995; publish.py: читает как есть; Claude выключен до конца запуска (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.); кадр по сумме баллов (Claude выключен)
- 2026-12-06/12 · cognac: ✅ C3-B4-L5-G2-T3-M4, кадр IMG_1438.MOV@0.28, ΔE 0.3, текст «No more *crushed* / wrappers.», попыток 1, маска birefnet-general IoU 0.981; publish.py: читает как есть; Claude выключен до конца запуска (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.); кадр по сумме баллов (Claude выключен)
- 2026-12-06/13 · black: ❌ cover: failed — нет годного кадра (отсеяно — нет места под текст: 28, кадр уже был на обложке: 3)
- 2026-12-07/1 · cognac: ✅ C4-B3-L3-G6-T1-M3, кадр IMG_1444.MOV@1.80, ΔE 0.3, текст «Forget / the *tin*.», попыток 1, маска birefnet-general IoU 0.968; publish.py: читает как есть; Claude выключен до конца запуска (400 Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.); кадр по сумме баллов (Claude выключен)
- 2026-12-07/2 · black: ❌ cover: failed — ни один рецепт не подошёл кадрам (1 кадров; C2: 40)
- 2026-12-07/3 · cognac: ❌ cover: failed — ни один рецепт не подошёл кадрам (2 кадров; текст на чехле или руке: 53, C2/T3: 19, C3: 6, G5: 2)
- TEST_2026-12-02_0048/1 · black: ❌ cover: failed — ни один рецепт не подошёл кадрам (2 кадров; C1: 77, C2: 3)
- TEST_2026-12-02_0048/2 · black: ❌ cover: failed — ни один рецепт не подошёл кадрам (1 кадров; C1: 18, C1/T1: 8, C2/T3: 7, B4 — вырез без руки у края: 4)
- TEST_2026-12-02_0048/3 · cognac: ❌ cover: failed — ни один рецепт не подошёл кадрам (1 кадров; C1: 40)

Обложек: 4 из 10; одинаковых рецептов: 0; минимум различий между любыми двумя: 5 осей
Claude (claude-haiku-5-5): 0 запросов ≈ $0.000
