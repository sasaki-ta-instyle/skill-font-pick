# skill-font-pick

Claude Code 用のフォント提案 Skill。Mac のフォントライブラリをスキャンしてカタログ CSV を作り、お題（イメージ／書体ペアリング／類似書体）に応じて 5 書体を推薦する。

## 何ができる

- **イメージ／ムード提案**：「フランスっぽい」「ポテチパッケージ」「化粧品」「和食」「ストリート」など
- **書体ペアリング**：「Helvetica と相性のいい和文」「Garamond と合うサンセリフ」
- **類似書体／代替提案**：「Futura に似た書体」「秀英明朝の代わり」
- 推薦には **Pinterest / Behance / Are.na / Fonts In Use** の参考リンクが添付される

## インストール

```bash
git clone https://github.com/sasaki-ta-instyle/skill-font-pick \
  ~/.claude/skills/font-pick
```

## 初回セットアップ — カタログをビルドする

このスキルはあなたの Mac のフォントを CSV カタログ化してから動きます。**個人ごとのフォント環境を尊重**するため、catalog.csv はリポジトリには同梱せず、ローカルで生成します。

```bash
# 既定の走査ルートは ~/Library/Fonts
python3 ~/.claude/skills/font-pick/scripts/build_catalog.py --full

# Dropbox / Google Drive / 別フォルダのフォントを使いたい場合
export FONT_PICK_ROOT="$HOME/Library/CloudStorage/Dropbox/Fonts"
python3 ~/.claude/skills/font-pick/scripts/build_catalog.py --full
```

数千書体あると数分かかります。2 回目以降は `--sync`（差分更新）で即終了。

依存ライブラリは `fonttools` のみ。スクリプトが未インストールなら自動で `pip install --user` します。

## 使い方

Claude Code を再起動すれば、自然言語で：

```
モード雑誌っぽい欧文サンセリフを 5 つ
Helvetica と相性のいい和文を選んで
Futura に似た書体ある？
```

詳細仕様は [`SKILL.md`](./SKILL.md) を参照。

## ライセンス

MIT License — [`LICENSE`](./LICENSE) を参照。

スキャン対象になるフォント本体の著作権は各フォントベンダー／作者に帰属します。本リポジトリで配布しているのはコードと仕様ドキュメントのみで、フォントファイルそのものは含まれません。
