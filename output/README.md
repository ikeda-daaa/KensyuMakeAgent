# 研修アーカイブ

研修ごとに `output/<研修ID>/` を作成し、入力と生成物を分けて保存します。

```text
output/
└── <研修ID>/
    ├── input/   # 研修仕様、入力資料、実習データ、チャット記録
    └── output/  # PowerPoint、講師・受講者資料、ZIPなどの生成物
```

新しい研修は次のコマンドで準備できます。

```powershell
python init_training.py --id python-basic
```

生成物はGit管理対象外です。同名出力や既存入力を上書きせず、必要なら版番号を更新してください。
