# KensyuMakeAgent

OpenAI Codexで、日本語チャットから研修を設計する初期版です。
質問への回答をMarkdownに保存し、構成の承認後に教材を作成します。

研修の話の流れはPythonに限定しません。プログラミング言語、ラズパイ、PLCなど、技術分野が変わっても同じストーリー構造を使えます。

![研修作成Agentのイラスト](assets/training-agent-hero.png)

## はじめ方

### Codexで使う

1. Codexでこのリポジトリを開きます。
2. 「初心者向けPython研修を作りたい。6時間、8人、CSVを集計できるようにしたい」のように入力します。
3. Codexは `AGENTS.md` と `training-author` Skillを読み、必要な項目だけを質問します。
4. 提案された構成と時間配分を確認して「この構成v1を承認」と回答します。
5. 承認後に、受講者向けスライドと講師用進行原稿（Word）・演習・想定QAを作成します。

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
| 6. 教材作成 | `承認した構成で教材を作成してください` | PowerPoint、講師用Word原稿、演習、QAなどを `output/<研修ID>/output/` に生成 |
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
| templates/ | 仕様書・構成・講師原稿・スライド・演習のひな形 |
| templates/講師原稿_template.md | 導入、用語、体験、確認、接続を記述するストーリー原稿のひな形 |
| templates/研修ストーリー_template.md | プログラミング言語、ラズパイ、PLCなどに共通する章立てと時間の流れのひな形 |
| templates/6時間研修_穴埋め_template.md | 6時間研修の原稿・スライド・演習の穴埋めシート |
| rules/ | 教育設計・教材作成・品質確認のルール |
| output/<研修ID>/input/ | 研修仕様、構成、入力資料、実習データ、チャット記録 |
| output/<研修ID>/output/ | PowerPoint、講師用Word原稿、受講者資料、演習、解答例、QA、ZIPなどの生成物 |

## PowerPointとWordの生成

Python 3.10以降を使います。PowerShellでリポジトリのルートから実行してください。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe init_training.py --id python-basic
.venv\Scripts\python.exe generate.py --input output/python-basic/input/講師原稿.md --output output/python-basic/output/研修.pptx
.venv\Scripts\python.exe generate_manuscript.py --input output/python-basic/input/講師原稿.md --output output/python-basic/output/講師用進行原稿.docx
```

ひな形から試す場合：

```powershell
.venv\Scripts\python.exe generate.py --input templates/講師原稿_template.md --output output/sample/ストーリー研修.pptx
.venv\Scripts\python.exe generate_manuscript.py --input templates/講師原稿_template.md --output output/sample/ストーリー講師用進行原稿.docx
```

従来形式を試す場合：

```powershell
.venv\Scripts\python.exe generate.py --input templates/スライド原稿_template.md --output output/sample/研修.pptx
.venv\Scripts\python.exe generate_manuscript.py --input templates/スライド原稿_template.md --output output/sample/講師用進行原稿.docx
```

出力先に同名ファイルがある場合はエラーにして保護します。別の名前を指定してください。
入力をすべて検証してから出力します。本文が多い場合は内容を分割してください。

### ストーリー原稿の形式

新規研修では `講師原稿.md` を正本にします。先頭に導入を置き、次の順序を必ず守ります。

```text
表題 → 社員行動憲章 → 講師自己紹介 → 受講者自己紹介 → 目的・到達目標 → 学習単位
```

「社員行動憲章」スライドの表示内容は `1`、`2`、`3` だけです。各学習単位は `U01` から連続させ、用語、前提、体験、確認、接続、ヒント、再試行、所要時間、講師原稿を記載します。用語は `用語＝意味` の形式で書き、複数の用語は用語ごとに説明スライドへ分割します。1つの学習単位から、用語説明・体験・確認・次への接続に対応するスライドを生成します。

```markdown
## 学習単位

### 学習単位 U01｜CSVを読む
用語：CSV＝カンマで区切った表形式のデータ、行＝1件分のデータ、列＝データの項目
前提：ファイルと表の違い
体験：講師デモでCSVを読み込み、結果を予測する
確認：CSVの行と列を説明できる
接続：次は条件を指定して行を絞り込む
ヒント：列名を確認する
再試行：列名を表示してから、もう一度読み込む
所要時間：20分
講師原稿：用語を確認してからデモを行い、結果を受講者と確認します。
```

従来の `スライド原稿.md` 形式も引き続き読み込めます。既存教材を壊さず、新規作成からストーリー形式へ移行できます。

### スライド原稿の形式

汎用Markdown変換器ではなく、次の限定形式を読み取ります。

- ファイル先頭は任意の `# スライド原稿` 1行。
- `## 1. タイトル` で1枚を開始。番号は1から連続させる。
- 本文は `- 本文` の箇条書き1〜5個。各項目全角約36文字まで。
- コードはMarkdownのフェンス（```python 〜 ```）で記載すると、暗色のコード枠としてスライドに埋め込まれる。1枚24行以内にし、長いコードは配布資料へ分ける。
- スライド種類は `<!-- 種類: 表題 -->` のように指定する。基本種類は表題、自己紹介、説明、実習コード、実習、まとめ、休憩で、種類ごとにレイアウトが変わる。詳細は `rules/スライド種類ルール.md` を参照する。
- タイトルは全角約26文字まで。
- `### ノート` 以降を次のスライドまで講師ノートとして埋め込む。所要時間と説明を含める。
- 表・画像・入れ子・箇条書きの折り返しは本文では未対応。必要なら複数スライドや別の配布資料に分ける。
- ノート内はプレーンテキストとして扱う。図・ブランド指定・既存PowerPointテンプレートの適用は初期版の対象外。

### スライドと講師用原稿の分け方

スライドは受講者が読みやすいように、要点・図・操作手順・コードを短く表示します。講師が話す内容は、同じMarkdownの `### ノート` に自然な文章で記述し、`generate_manuscript.py` で別のWordファイルにします。Wordでは「スライド 01｜タイトル」のようにスライド番号を付け、所要時間、表示内容、講師用原稿、進行チェックを順にまとめます。PowerPointのノート欄だけに長い文章を詰め込むより、印刷・加筆・共有がしやすくなります。

講師用原稿は、問いかけ、要点の説明、理解確認と次へのつなぎの順で書くと自然です。所要時間は `所要時間：5分` の形式で必ず記載してください。

16:9、メイリオ、タイトル28pt・本文22ptで出力します。フォントの有無で表示が変わるため、PowerPointで最終確認してください。

## 既存ファイルと共有

テンプレートを直接書き換えず、研修ごとの `output/<研修ID>/input/` に原稿とチャット記録を保存します。
生成物は隣の `output/` に保存します。実際の研修データと生成物は標準でGit管理対象外です。
このリポジトリは公開されているため、社内情報や個人情報をコミットしないでください。
エージェントは明示的な依頼なしに教材をGitHubへ送信しません。

## 検証

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

検証対象は原稿の解析、不正入力の拒否、PowerPoint・スライド番号対応Word原稿の生成、既存出力の保護です。
Copilotとの実際の会話やPowerPointの表示は利用環境で確認が必要です。
AIへの指示は実行を支援するもので、すべての振る舞いを強制する仕組みではありません。
