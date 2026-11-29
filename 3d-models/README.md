# 3d-models

Python (numpy のみ) でパラメトリックに 3D モデルを作るプロジェクト。

- `python models.py` … `output/` に OBJ / STL を書き出す
- `python preview.py` … `output/contact_sheet.png` を生成（matplotlib が必要）

モデル: sphere, torus_knot, vase, gear, spiral_stairs, mobius, rocket, snowman, heart
新しいモデルは `models.py` に関数を足して `MODELS` に登録するだけ。

## character.py
参考イラスト（キャップ・黒パーカー・カーゴパンツ）を元にしたデフォルメキャラ。
`python character.py` で `output/character.obj`（色付き .mtl）と4方向のプレビューを出力。

## blender_character.py（Blender 版・おすすめ）
`pip install bpy`（Python 3.13 / Blender 5.x）で Blender を Python モジュールとして使う。
Skin モディファイア＋サブディビジョンで体と服を作り、Cycles（CPU）＋ Freestyle 輪郭線で三面図をレンダリング。

    python blender_character.py          # SAMPLES=48 などで画質調整、RENDER=0 でモデル出力のみ

出力: `output/character_blender.glb`（Web/ゲームエンジン向け）, `.blend`, `character_sheet.png`
