# 研修アーカイブ

研修ごとに `output/<研修ID>/` を作成し、入力と生成物を分けて保存します。

```text
output/
└── <研修ID>/
    ├── input/   # 研修仕様、入力資料、実習データ、チャット記録
    ├── 配布版一覧.json  # 採用版、版ごとの所在・検証状態・SHA-256
    └── output/  # PowerPoint、講師・受講者資料、ZIPなどの生成物
```

新しい研修は次のコマンドで準備できます。

```powershell
python init_training.py --id python-basic
```

生成物はGit管理対象外です。同名出力や既存入力を上書きせず、必要なら版番号を更新してください。

生成したスライド原稿も研修内の `output/` に保存します。配布物が揃ったら、リポジトリルートの `releases.py register` で版を登録し、`--latest` で採用版を指定します。`python releases.py list` で全研修、`python releases.py list --id python-basic` で対象研修の所在・検証状態とハッシュの一致を確認できます。登録例はルートREADMEを参照してください。

索引は教材を移動・上書きしません。登録済み版は残し、新しい版名で追記します。ファイルが欠落・変更した版を、別の古い版へ自動で切り替えません。
