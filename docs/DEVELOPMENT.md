# 開発ガイド

## ブランチ

- `master` が唯一の開発ブランチです。常にビルドとテストが通る状態を保ちます。
- 変更は `master` からブランチを切り、`master` 向けの Pull Request で出します。
- リリースはタグ（`v6.4.0` など）で行います。リリース用のブランチはありません。

## セットアップ

Windows と Python 3.12 が必要です。

```ps1
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## テスト

```ps1
$env:PYTHONPATH = "DMMGamePlayerFastLauncher"
python -m unittest discover -s test -v
```

Pull Request では GitHub Actions が同じテストを `windows-latest` で実行します。`test_schtasks.py` はタスクスケジューラにタスクを登録するため、管理者権限が必要です。

## ビルド

[Inno Setup 6](https://jrsoftware.org/isinfo.php) が必要です。

```ps1
.\tools\build.ps1
```

`dist` にインストーラーと zip ができます。Pull Request でも GitHub Actions がビルドし、結果を artifact として保存します。

## リリース

1. `DMMGamePlayerFastLauncher/static/env.py` の `VERSION` を更新する Pull Request をマージする。
1. `master` にタグを付けて push する。

   ```ps1
   git tag v6.4.0
   git push origin v6.4.0
   ```

1. GitHub Actions がビルドし、ドラフトのリリースを作成する。内容を確認して公開する。

タグと `VERSION` が一致しない場合、ビルドは失敗します。インストーラーのバージョンは `VERSION` から自動で設定されます。

## DMM GAMES PLAYER のバージョン追従

DMM は古いバージョンのクライアントからのリクエストを拒否します。`dgp-version` ワークフローが 1 時間ごとに公式の最新バージョンを確認し、変わっていれば `lib/DGPSessionBase.py` の `DGP5_VERSION` / `DGP5_ELECTRON_VERSION` を更新する Pull Request を作成します。

手元で実行する場合（7z が必要です）:

```ps1
python tools\dgp_version.py
```
