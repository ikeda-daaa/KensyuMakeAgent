# KensyuMakeAgent

VS CodeのGitHub Copilotで、日本語チャットから研修を設計する初期版です。
質問への回答をMarkdownに保存し、構成の承認後に教材を作成します。

![研修作成Agentのイラスト](assets/training-agent-hero.png)

## はじめ方

### Codexで使う

1. Codexでこのリポジトリを開きます。
2. 「初心者向けPython研修を作りたい。3時間、8人、CSVを集計できるようにしたい」のように入力します。
3. Codexは `AGENTS.md` と `training-author` Skillを読み、必要な項目だけを質問します。
4. 提案された構成と時間配分を確認して「この構成v1を承認」と回答します。
5. 承認後に、研修原稿・講師ノート・演習・想定QA・PowerPointを作成します。

Codex用の永続的な指示は `AGENTS.md`、研修作成の手順は `.agents/skills/training-author/SKILL.md` にあります。Codexはリポジトリ内の `AGENTS.md` を作業時の指示として読み込み、プロジェクト内Skillを必要な作業で利用します。

### GitHub Copilotで使う

1. このリポジトリをクローンし、VS Codeでフォルダを開きます。
2. GitHub Copilotを利用できるアカウントでサインインします。
3. Copilot Chatのエージェント選択から **Training Agent** を選びます。
4. 「初心者向けPython研修を作りたい。3時間、8人、CSVを集計できるようにしたい」のように話しかけます。
5. 質問に回答します。結果は workspace/<研修ID>/研修仕様.md に保存されます。
6. 提案された構成と時間配分を確認して「この構成v1を承認」と回答します。
7. 教材ができたら内容と表示を確認します。

エージェントが見つからない場合は .github/agents/training.agent.md があることと、VS Code・Copilotの更新状態を確認し、ウィンドウを再読み込みしてください。
定義形式は [VS Code公式ドキュメント](https://code.visualstudio.com/docs/agent-customization/custom-agents) を参照してください。
利用できるツールや編集権限は利用環境の設定に依存します。

## 会話の再開・直接編集

「workspace/python-basic の続きを作って」と対象を伝えます。
既存の仕様書を読み、不足項目だけを質問します。仕様書を直接編集しても構いません。
複数の研修は別のIDで保存します。構成変更時は再承認して教材へ反映します。

## 保存されるもの

| 場所 | 内容 |
| --- | --- |
| .github/agents/ | 研修作成エージェント1つ |
| .github/copilot-instructions.md | 共通指示・既存ファイルの保護 |
| templates/ | 仕様書・構成・スライド・演習のひな形 |
| rules/ | 教育設計・教材作成・品質確認のルール |
| workspace/<研修ID>/ | 仕様書、構成、スライド原稿、講師ノート、演習、解答例、QA、事前準備、アンケート |
| output/<研修ID>/ | PowerPointなどの生成物 |

## PowerPointの生成

Python 3.10以降を使います。PowerShellでリポジトリのルートから実行してください。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe generate.py --input workspace/python-basic/スライド原稿.md --output output/python-basic/研修.pptx
```

ひな形から試す場合：

```powershell
.venv\Scripts\python.exe generate.py --input templates/スライド原稿_template.md --output output/sample/研修.pptx
```

出力先に同名ファイルがある場合はエラーにして保護します。別の名前を指定してください。
入力をすべて検証してから出力します。本文が多い場合は内容を分割してください。

### スライド原稿の形式

汎用Markdown変換器ではなく、次の限定形式を読み取ります。

- ファイル先頭は任意の `# スライド原稿` 1行。
- `## 1. タイトル` で1枚を開始。番号は1から連続させる。
- 本文は `- 本文` の箇条書き1〜5個。各項目全角約36文字まで。
- タイトルは全角約26文字まで。
- `### ノート` 以降を次のスライドまで講師ノートとして埋め込む。所要時間と説明を含める。
- 表・画像・コードブロック・入れ子・箇条書きの折り返しは本文では未対応。必要なら複数スライドや別の配布資料に分ける。
- ノート内はプレーンテキストとして扱う。図・ブランド指定・既存PowerPointテンプレートの適用は初期版の対象外。

16:9、メイリオ、タイトル28pt・本文22ptで出力します。フォントの有無で表示が変わるため、PowerPointで最終確認してください。

## 既存ファイルと共有

テンプレートを直接書き換えず、研修ごとのフォルダに原稿を作ります。
実際の研修データと生成物は標準でGit管理対象外です。
このリポジトリは公開されているため、社内情報や個人情報をコミットしないでください。
エージェントは明示的な依頼なしに教材をGitHubへ送信しません。

## 検証

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

検証対象は原稿の解析、不正入力の拒否、PowerPoint・講師ノートの生成、既存出力の保護です。
Copilotとの実際の会話やPowerPointの表示は利用環境で確認が必要です。
AIへの指示は実行を支援するもので、すべての振る舞いを強制する仕組みではありません。
