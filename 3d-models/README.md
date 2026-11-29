# 3d-models

Python (numpy のみ) でパラメトリックに 3D モデルを作るプロジェクト。

- `python models.py` … `output/` に OBJ / STL を書き出す
- `python preview.py` … `output/contact_sheet.png` を生成（matplotlib が必要）

モデル: sphere, torus_knot, vase, gear, spiral_stairs, mobius, rocket, snowman, heart
新しいモデルは `models.py` に関数を足して `MODELS` に登録するだけ。

## character.py
参考イラスト（キャップ・黒パーカー・カーゴパンツ）を元にしたデフォルメキャラ。
`python character.py` で `output/character.obj`（色付き .mtl）と4方向のプレビューを出力。
