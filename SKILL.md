---
name: font-pick
description: Mac のフォントライブラリ（既定 `~/Library/Fonts`、`FONT_PICK_ROOT` 環境変数で別フォルダ指定可）からお題に合う書体を 5 つ提案する。お題は (A) イメージ／ムード（フランスっぽい・ポテチパッケージ・モード雑誌・化粧品・和食・ファッション・ストリート 等）、(B) 書体ペアリング（"Helvetica と相性のいい和文"、"Garamond と合うサンセリフ"）、(C) 類似書体（"Futura に似た書体"、"DIN に似たやつ"、"秀英明朝の代わり"）の 3 タイプを受け付ける。Pinterest / Behance / Are.na / Fonts In Use の参考リンクも添える。トリガー: 「/font-pick」「フォント選んで」「書体選んで」「<お題> に合うフォント」「<お題> っぽい書体」「<書体名> と合う」「<書体名> に似た」「<書体名> の代わり」「<書体名> alternative」。
license: MIT
---

# font-pick

ローカルのフォントフォルダから書体カタログ CSV をビルドし、お題（イメージ／書体ペアリング／類似書体）に応じて 5 書体を推薦する Skill。

## 0. ファイル配置

- 本体: `~/.claude/skills/font-pick/SKILL.md`（このファイル）
- 走査スクリプト: `~/.claude/skills/font-pick/scripts/build_catalog.py`
- カタログ CSV: `~/.claude/skills/font-pick/data/catalog.csv`（列: `path, family, style, vendor_folder, script, category_guess, weight_guess, tags`）
- フォント本体は **コピーしない**。CSV の `path` は元フォルダの絶対パスを指す
- **走査ルートの指定**: 既定は `~/Library/Fonts`。Dropbox や Google Drive 等の別フォルダを使う場合は環境変数 `FONT_PICK_ROOT` で上書き（例: `export FONT_PICK_ROOT="$HOME/Library/CloudStorage/Dropbox/Fonts"`）

## 1. 起動時にやること

毎回必ず次の順で実行する。

### 1-1. カタログ同期

```bash
python3 "$HOME/.claude/skills/font-pick/scripts/build_catalog.py" --sync
```

- 初回（CSV が存在しない）は自動でフル走査になる。3,800 ファイル走査で数分かかるので、ユーザーに「初回カタログ作成中（数分）」と日本語で 1 行通告してから実行
- 2 回目以降は差分同期。新規・削除が 0 件なら即終了で体感ノーコスト
- 追加／削除が発生した場合のみ「+N 書体 / -M 書体 同期」と 1 行で報告

### 1-2. CSV ロード

```
Read ~/.claude/skills/font-pick/data/catalog.csv
```

カタログは数百 KB 程度なので全件読んで OK。

## 2. 入力モードの判定

ユーザー文を以下の優先順で 3 モードに振り分ける。

| 判定 | キーワード例 | モード |
|---|---|---|
| 1 | "に似た" "似てる" "alternative" "の代わり" "に近い" "similar" | **C: 類似書体** |
| 2 | "と合う" "に合う" "と相性" "とペア" "に合わせる" "ペアリング" "pairing" "組み合わせ" | **B: 書体ペアリング** |
| 3 | 上記以外（地域・用途・業種・ムード語） | **A: イメージ／ムード** |

判定が曖昧なときは A を既定にする。基準書体名（X）と相手側（Y）の指定があるかを必ず確認。

## 3. モード別フロー

### A. イメージ／ムード

1. お題を以下に分解：
   - 想定地域・文化（仏・伊・北欧・米西海岸・和 など）
   - 用途（ロゴ／パッケージ／本文／見出し／メニュー）
   - 必要スクリプト（和文必須 / 欧文だけで OK / 両方）
   - トーン（モード／クラシック／ポップ／手書き／硬派／レトロ）
2. CSV をフィルタ：
   - 和文必須なら `script in (japanese, mixed)`
   - 欧文中心なら `script in (latin, mixed)`
   - トーンに応じて `category_guess` を絞り込む（モード × 化粧品 → serif/display、ポテチ → display/script、和食 → serif/handwriting+japanese 等）
3. WebSearch を 1〜2 クエリ実行：
   - 例：「French cosmetics packaging typography」「ポテチ ロゴ タイポグラフィ」「フランス 化粧品 書体」
   - 取得結果から Pinterest / Behance / Are.na / Fonts In Use / Designspiration を優先して 3〜5 件
4. 5 書体を選定（複数候補を出し、ライト/レギュラー/ボールドのバランスや、見出し用×本文用の構成も考慮）
5. Markdown 出力（§4 のフォーマット）

### B. 書体ペアリング（"X と合う Y"）

1. 基準書体 X の性格を 1〜2 文で言語化（例：Helvetica = 中性 grotesque sans、中庸で主張が薄い → 並べる和文も同じく中性で主張薄なゴシック）
2. ペア相手 Y の必要条件を導出：
   - X の x-height / コントラスト / ストローク特性に揃える
   - X のキャラクター（モダン／クラシック／硬派／ニュートラル）と矛盾しない方向
3. CSV から `script` と `category_guess` でフィルタ（X が欧文なら Y は和文 = `script in (japanese, mixed)` がデフォルト）
4. WebSearch：「Helvetica 和文 組み合わせ」「Garamond pairing sans」「Futura 明朝 ペア」など
5. 5 書体出力。各候補に「X の何を受けるか／何が違うか」を 1 行ずつ

### C. 類似書体（"X に似た書体"）

1. 基準書体 X の特徴を分解：
   - クラス（geometric sans / humanist sans / grotesque sans / Didone / Garalde / slab / mincho / gothic 等）
   - 仮想ボディの大きさ・x-height
   - ストロークコントラスト・終端処理
2. CSV から 1 次フィルタ：
   - `category_guess` 一致
   - X の隣接ファミリ名キーワードで `family` を grep（例：Futura 隣接 = "Avenir", "Avant", "Century Gothic", "Twentieth Century", "Spartan", "Geometric", "Cera", "Brandon"）
3. LLM の一般知識で「X に似た書体」を列挙し、CSV の `family` 列と突合（実在するものを優先）
4. WebSearch：「Futura alternative」「DIN similar fonts」「秀英明朝 代替」など
5. 5 書体出力。**各候補に「どの点が似て／どの点が違うか」を 1 行ずつ**

## 4. 出力フォーマット（Markdown）

```markdown
## お題: <ユーザー入力のお題>

<モード判定（A/B/C）と 1〜2 文の解釈>

### 参考イメージ
- <Pinterest/Behance/Fonts In Use 等の URL>
- ...（3〜5 件）

### おすすめ 5 書体

1. **<Family Name>** — `<カテゴリ・ウェイト>`
   - 理由: <1〜2 文。お題のどこに当てはまるか／X のどの性質を受けるか／X とどう似ているか>
   - 想定用途: <ロゴ／本文／見出し／パッケージ等>

2. ...
```

- **ファイルパス・Finder で開くコマンドは出力しない**。ユーザーは Typeface（macOS のフォント管理アプリ）で family 名から直接検索するため、family 名と style 名だけあれば十分
- ベンダーフォルダ名（CreativeMarket / Monotype / Linotypecom 等）も基本的に出さない。書体の性格に関係する場合（"HouseIndustries の Benguiat Caslon" のように出自が判断材料になるケース）に限り family の後ろに添える
- 5 書体は **同じカテゴリで揃えない**。見出し用 × 本文用、軽め × ボールド、定番 × 意外性 のバランスを意識
- 同じ家族（同 family・異 weight）を 2 個並べない。多様性優先

## 5. ルール

- **必ず CSV から実在する書体だけ提案する**。LLM の知識だけで「あるはず」の書体名を出さない
- 和文が必須のお題（メニュー／本文／日本語名のブランド）で欧文だけ返さない
- 提案理由は具体に。「上品で美しい」だけは禁止。「ストロークの太細差が強く、Vogue 風の高コントラスト見出しに耐える」のように、お題と書体の特性を結びつけて書く
- 参考リンクは Pinterest だけに偏らない。Behance / Are.na / Fonts In Use / Designspiration を混ぜる
- 5 書体に決め打てない場合（カテゴリが極端に少ない等）は 3〜4 でも可。その場合は「該当書体が少ないため N 件です」と注釈

## 6. メンテナンス

- フル再構築：`python3 ~/.claude/skills/font-pick/scripts/build_catalog.py --full`
- 差分確認のみ：`python3 ~/.claude/skills/font-pick/scripts/build_catalog.py --check-only`
- カタログのパス：`~/.claude/skills/font-pick/data/catalog.csv`
- フォント走査ルート：既定 `~/Library/Fonts` / `FONT_PICK_ROOT` 環境変数で上書き可
- 走査対象拡張子：`.otf .ttf .ttc .woff .woff2`
