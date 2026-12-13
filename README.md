# KensyuMakeAgent

OpenAI Codexで、日本語チャットから研修を設計する初期版です。
質問への回答をMarkdownに保存し、構成の承認後に教材を作成します。

![研修作成Agentのイラスト](assets/training-agent-hero.png)

## はじめ方

### Codexで使う

1. Codexでこのリポジトリを開きます。
2. 「初心者向けPython研修を作りたい。6時間、8人、CSVを集計できるようにしたい」のように入力します。
3. Codexは `AGENTS.md` と `training-author` Skillを読み、必要な項目だけを質問します。
4. 提案された構成と時間配分を確認して「この構成v1を承認」と回答します。
5. 承認後に、研修原稿・講師ノート・演習・想定QA・PowerPointを作成します。

Codex用の永続的な指示は `AGENTS.md`、研修作成の手順は `.agents/skills/training-author/SKILL.md` にあります。Codexはリポジトリ内の `AGENTS.md` を作業時の指示として読み込み、プロジェクト内Skillを必要な作業で利用します。

CodexがSkillを読み込まない場合は、リポジトリ内の `AGENTS.md` と `.agents/skills/training-author/SKILL.md` が存在することを確認してください。
利用できるツールや編集権限は利用環境の設定に依存します。

### チャットの進め方

次のように、利用者は分かる範囲で回答するだけで進められます。エージェントは回答を保存し、不足している項目だけを質問します。

| 段階 | 利用者の入力例 | エージェントの動作・保存先 |
| --- | --- | --- |
| 1. 開始 | `初心者向けPython研修を作りたい。6時間、8人、CSVを集計したい` | 研修IDを決め、`output/<研修ID>/input/` と `output/<研修ID>/output/` を作成 |
| 2. ヒアリング | `対面、Windows 11、プログラミング未経験です` | 仕様書と `input/チャット記録.md` を更新。未回答の項目だけ質問 |
| 3. 条件追加 | `昼休憩45分、インターネット接続可、Excelを使います` | 時間、環境、題材を仕様書へ反映。以前の案があれば最新回答で更新 |
| 4. 構成確認 | `構成案を見せてください` | 時間割、到達目標、演習、教材範囲を `input/研修構成.md` に保存し、承認を依頼 |
| 5. 承認 | `構成v1を承認します` | 承認版を記録。対象版が不明な「OK」だけでは作成を開始しない |
| 6. 教材作成 | `承認した構成で教材を作成してください` | PowerPoint、講師ノート、演習、QAなどを `output/<研修ID>/output/` に生成 |
| 7. 再開 | `<研修ID>の続きを作って` | `input/` の仕様書とチャット記録を読み、回答済みの質問を繰り返さずに再開 |

最初の入力は次のように書けば十分です。

```text
初心者向けPython研修を作りたい。研修時間は6時間、参加者は8名です。
研修終了時には、Excelの売上表を集計して結果を保存できるようにしたいです。
```

題材、配布物、共有範囲などが決まっていない場合は「未定」と伝えてください。エージェントが勝手に合意済みとして扱わず、確認事項として残します。

## 会話の再開・直接編集

「python-basic の続きを作って」と対象を伝えます。
既存の `output/python-basic/input/` を読み、不足項目だけを質問します。仕様書を直接編集しても構いません。
複数の研修は別のIDで保存します。構成変更時は再承認して教材へ反映します。

## 保存されるもの

| 場所 | 内容 |
| --- | --- |
| AGENTS.md | Codex共通指示・既存ファイルの保護 |
| .agents/skills/training-author/ | Codex用の研修作成Skill |
| templates/ | 仕様書・構成・スライド・演習のひな形 |
| templates/slide-designs/ | 採用するPowerPoint1点と使い方のREADME。PowerPointはローカル保存 |
| templates/6時間研修_穴埋め_template.md | 6時間研修の原稿・スライド・演習の穴埋めシート |
| rules/ | 教育設計・教材作成・品質確認のルール |
| output/<研修ID>/input/ | 研修仕様、構成、入力資料、実習データ、チャット記録 |
| output/<研修ID>/output/ | PowerPoint、講師・受講者資料、演習、解答例、QA、ZIPなどの生成物 |

### スライドデザインの使い方

[共通テンプレートの案内](templates/slide-designs/README.md)に記載されたPowerPoint1点を使用します。共通フォルダには、研修作成に必要な採用版と案内を置きます。

研修を作成するエージェントは、使用するテンプレートを `output/<研修ID>/input/デザイン/` にコピーし、使用版を記録してから研修ごとの教材を作成します。テンプレートのコピーは `init_training.py` の自動処理には含まれません。

## PowerPointの生成

Python 3.10以降を使います。PowerShellでリポジトリのルートから実行してください。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe init_training.py --id python-basic
.venv\Scripts\python.exe generate.py --input output/python-basic/output/スライド原稿.md --output output/python-basic/output/研修_v1.pptx
```

ひな形から試す場合：

```powershell
.venv\Scripts\python.exe init_training.py --id sample
.venv\Scripts\python.exe generate.py --input templates/スライド原稿_template.md --output output/sample/output/研修_v1.pptx
```

出力先に同名ファイルがある場合はエラーにして保護します。別の名前を指定してください。
入力をすべて検証してから出力します。本文が多い場合は内容を分割してください。

### スライド原稿の形式

汎用Markdown変換器ではなく、次の限定形式を読み取ります。

- ファイル先頭は任意の `# スライド原稿` 1行。
- `## 1. タイトル` で1枚を開始。番号は1から連続させる。
- 本文は `- 本文` の箇条書き1〜5個。各項目全角約36文字まで。
- コードはMarkdownのフェンス（```python 〜 ```）で記載すると、暗色のコード枠として埋め込まれる。24行は解析上の上限。実際に収まる行数は本文量で変わり、本文22pt・コード15ptのまま配置を計算する。範囲超過・重なり・長すぎるコード行は出力前にエラーとする。内容を分割し、長いコードは配布資料へ分ける。
- スライド種類は `<!-- 種類: 表題 -->` のように指定する。基本種類は表題、自己紹介、説明、実習コード、実習、まとめ、休憩で、種類ごとにレイアウトが変わる。詳細は `rules/スライド種類ルール.md` を参照する。
- タイトルは全角約26文字まで。
- `### ノート` 以降を次のスライドまで講師ノートとして埋め込む。所要時間と説明を含める。
- 休憩は画像だけを表示する。スライド見出しの直後に `<!-- 画像: images/break.png -->` を指定する（原稿からの相対パス、PNG/JPEG）。全休憩共通の画像は生成コマンドに `--break-image assets/break.png` を追加して指定できる（実行場所からの相対パス）。個別指定を優先し、画像未指定・欠落時は出力しない。本文・コードは置かず、再開時刻などはノートへ記す。ページ番号も表示しない。画像内の文字の有無は目視確認する。
- 本文の折り返しを見込んで高さを計算する。表・一般スライドの画像・入れ子には未対応。必要なら複数スライドや別の配布資料に分ける。
- ノート内はプレーンテキストとして扱う。図・ブランド指定・既存PowerPointテンプレートの適用は初期版の対象外。

16:9、メイリオ、タイトル28pt・本文22ptで出力します。フォントの有無で表示が変わるため、PowerPointで最終確認してください。

## 既存ファイルと共有

研修作成時はテンプレートをコピーして使います。仕様・構成・チャット記録は `output/<研修ID>/input/`、生成したスライド原稿・PowerPoint・配布物は `output/<研修ID>/output/` に保存します。
旧 `workspace/` は旧形式として参照し、移動・削除しません。実際の研修データと生成物は標準でGit管理対象外です。
このリポジトリは公開されているため、社内情報や個人情報をコミットしないでください。
エージェントは明示的な依頼なしに教材をGitHubへ送信しません。

### 配布する版の選択

`output/<研修ID>/配布版一覧.json` に採用配布版・各版の所在・検証状態・SHA-256を記録します。初期化直後は未選定です。版名や更新日時から自動で選びません。

```powershell
python releases.py list
python releases.py list --id python-basic
python releases.py register --id python-basic --version v1 --learner output/受講者用_v1.zip --instructor output/講師用_v1.zip --quality output/品質チェック_v1.md --slides output/研修_v1.pptx --status "機械検証済み・表示確認待ち" --latest
```

登録パスは研修フォルダからの相対パスです。ZIP・品質チェックの実在とZIPの整合性を確認して登録します。`--slides` は任意で複数指定できます。登録済み版は変更せず、新しい版名を使います。`--latest` を付けた版を採用配布版とし、従来の版も残します。

一覧表示では全登録ファイルのサイズ・SHA-256を再確認し、欠落・変更時は終了コード1を返します。自動検査は記載された表示品質や解答分離まで保証しません。品質チェックの対象版・確認範囲も確認してください。旧形式の研修は未登録と表示し、現物と `配布状況.md` を確認してから扱います。

## 検証

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

検証対象は原稿の解析、不正入力の拒否、PowerPoint・講師ノートの生成、配置範囲と重なり、休憩画像、配布索引の欠落・変更検出、既存出力の保護です。
Copilotとの実際の会話やPowerPointの表示は利用環境で確認が必要です。
AIへの指示は実行を支援するもので、すべての振る舞いを強制する仕組みではありません。
