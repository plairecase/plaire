# 3D, этап 1: проверка моделей

## plaire-case-midnight-black-open-rig.glb

- размеры: 7.6 × 8.0 × 1.0 см (ожидается ~7.6 × 8 × 1); тонкая ось: Z; вверх: Y (стандарт glTF)
- сеток: 1, узлов: 13 (Case, anchor_logo, anchor_snap_flap, anchor_flap_edge, anchor_flap_inside, Flap)
- материалы: Leather (цвет [1.0, 1.0, 1.0, 1.0], roughness 0.58, metal 0.0, текстура да, normal да); Edge paint (цвет [0.007, 0.007, 0.007, 1.0], roughness 0.5, metal 0.0, текстура нет, normal нет); Lining (цвет [1.0, 1.0, 1.0, 1.0], roughness 0.58, metal 0.0, текстура да, normal да); Magnet (цвет [0.658, 0.658, 0.687, 1.0], roughness 0.18, metal 1.0, текстура нет, normal нет); Window (цвет [1.0, 1.0, 1.0, 1.0], roughness 1.0, metal 1.0, текстура да, normal да)
- текстур: 7, анимаций: 1, узлы клапана: ['anchor_snap_flap', 'anchor_flap_edge', 'anchor_flap_inside', 'Flap']
- **можно показать открытым: да** (нужны анимация или отдельный узел клапана)
- Claude недоступен (BadRequestError) — сравнение цвета только по ΔE, без зрения
- попытка 1: материал {'roughness': None, 'tint': 1.0, 'normalScale': None}; ΔE2000 = 3.2; оттенок ±32.9°; Claude: совпадает = None
- попытка 2: материал {'roughness': None, 'tint': 0.85, 'normalScale': None, 'rgb': [1.0, 1.0, 0.937]}; ΔE2000 = 2.6; оттенок ±2.3°; Claude: совпадает = None
- створка: 3/4 при 0°, 25°, 90°, 150° — в листе (plaire-case-midnight-black-open-rig.glb)

## plaire-case-cognac-brown-open-rig.glb

- размеры: 7.6 × 8.0 × 1.0 см (ожидается ~7.6 × 8 × 1); тонкая ось: Z; вверх: Y (стандарт glTF)
- сеток: 1, узлов: 13 (Case, anchor_logo, anchor_snap_flap, anchor_flap_edge, anchor_flap_inside, Flap)
- материалы: Leather (цвет [1.0, 1.0, 1.0, 1.0], roughness 0.62, metal 0.0, текстура да, normal да); Edge paint (цвет [0.162, 0.027, 0.009, 1.0], roughness 0.5, metal 0.0, текстура нет, normal нет); Lining (цвет [1.0, 1.0, 1.0, 1.0], roughness 0.62, metal 0.0, текстура да, normal да); Magnet (цвет [0.658, 0.658, 0.687, 1.0], roughness 0.18, metal 1.0, текстура нет, normal нет); Window (цвет [1.0, 1.0, 1.0, 1.0], roughness 1.0, metal 1.0, текстура да, normal да)
- текстур: 7, анимаций: 1, узлы клапана: ['anchor_snap_flap', 'anchor_flap_edge', 'anchor_flap_inside', 'Flap']
- **можно показать открытым: да** (нужны анимация или отдельный узел клапана)
- попытка 1: материал {'roughness': 0.45, 'tint': 0.85, 'normalScale': 0.5, 'rgb': [1.0, 1.0, 0.3]}; ΔE2000 = 5.6; оттенок ±11.7°; Claude: совпадает = None
- попытка 2: материал {'roughness': 0.45, 'tint': 0.85, 'normalScale': 0.5, 'rgb': [1.0, 0.994, 0.151]}; ΔE2000 = 5.3; оттенок ±10.9°; Claude: совпадает = None
- попытка 3: материал {'roughness': 0.45, 'tint': 0.85, 'normalScale': 0.5, 'rgb': [1.0, 0.99, 0.077]}; ΔE2000 = 5.2; оттенок ±10.5°; Claude: совпадает = None
- створка: 3/4 при 0°, 25°, 90°, 150° — в листе (plaire-case-cognac-brown-open-rig.glb)
