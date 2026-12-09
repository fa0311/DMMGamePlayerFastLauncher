# 開発ガイド

## ブランチ

- `master` が唯一の開発ブランチです。常にビルドとテストが通る状態を保ちます。
- 変更は `master` からブランチを切り、`master` 向けの Pull Request で出します。
- リリースはタグ（`v6.4.0` など）で行います。リリース用のブランチはありません。

## セットアップ

[uv](https://docs.astral.sh/uv/) が必要です。Python は uv が用意します（ビルドと CI は 3.12）。Windows のほか、Linux のデスクトップでも動きます（[Linux デスクトップで使う](LINUX.md)）。

```ps1
uv sync --python 3.12
```

依存関係は `pyproject.toml` に書き、`uv.lock` で固定します。足すときは `uv add <パッケージ>`（画面側は `--group gui`）、更新は `uv lock --upgrade` です。

| 場所 | 中身 | 入れ方 |
|---|---|---|
| `dependencies` | Python パッケージ `dmmgameplayer` に必要なもの | 常に入る |
| `cli` グループ | `cli.py` に必要なもの | `uv sync --no-default-groups --group cli` |
| `gui` グループ | 設定画面とショートカットからの起動に必要なもの | `uv sync`（既定で全グループが入る） |
| `build` グループ | PyInstaller | 同上 |
| `dev` グループ | ruff と、翻訳キーのチェックに使う PyYAML | 同上。これだけなら `uv sync --only-group dev` |

ソースから設定画面を動かすときは、ヘルプタブに表示するライセンス一覧を先に作ります（ビルドと Docker イメージでは自動で作られます）。

```ps1
uv run python tools\licenses.py LICENSE assets\license\LICENSE
```

## テスト

```ps1
$env:PYTHONPATH = "DMMGamePlayerFastLauncher"
uv run python -m unittest discover -s test -v
```

Pull Request では GitHub Actions が同じテストを `windows-latest` と `ubuntu-latest` で実行します。`test_schtasks.py` はタスクスケジューラにタスクを登録するため、管理者権限が必要です。片方の OS でしか動かないテスト（`test_windows.py`・`test_schtasks.py`・`test_linux.py`）は、もう一方では skip されます。

lint と翻訳キーのチェックも Pull Request で実行されます。手元では次のとおりです。

```ps1
uv run ruff check .
uv run ruff format --check .
uv run python tools\i18n.py
```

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

### プレリリース

リリース前に実機で試すときは、`VERSION` を更新したあと、`VERSION` に `-` と任意の名前を続けたタグを付けます。

```ps1
git tag v6.5.0-rc.1
git push origin v6.5.0-rc.1
```

GitHub Actions がビルドし、プレリリースとして公開します。プレリリースは最新のリリースにならないので、利用者のランチャーに更新の通知は出ません。問題がなければ、同じコミットに `v6.5.0` のタグを付けて正式にリリースします。

プレリリース版のランチャーが表示するバージョンは `VERSION`（`v6.5.0`）です。公開済みのリリースより新しいので、更新の通知は出ません。

## DMM GAMES PLAYER のバージョン追従

DMM は古いバージョンのクライアントからのリクエストを拒否します。`dgp-version` ワークフローが 1 時間ごとに公式の最新バージョンを確認し、変わっていれば `dmmgameplayer/dgp_version.py` を生成し直す Pull Request を作成します。

手元で実行する場合（7z が必要です）:

```ps1
python tools\dgp_version.py
```

## コードの構成

DMM とやり取りしてゲームをインストール・更新する部分は、Python パッケージ `dmmgameplayer/` にあります（[使い方](PYTHON.md)）。画面にも CLI にも依存せず、単体で PyPI に公開できる形にしてあります。設定画面と CLI は `DMMGamePlayerFastLauncher/` にあり、このパッケージを使います。

| モジュール | 役割 |
|---|---|
| `DMMGamePlayerFastLauncher.py` | エントリポイント。引数に応じて設定画面（`app.py`）か起動処理（`launch.py`）を開く |
| `launch.py` | ショートカットから起動されたときの処理。`GameLauncher` がゲームを、`LanchLauncher` が DMM GAMES PLAYER を起動する |
| `cli.py` | Linux 向けの CLI。[Docker のイメージ](DOCKER.md)が使う。`search`・`add`（マイゲームに追加）・`install`・`update`・`uninstall`・`remove`（マイゲームから削除）・`launch`（Wine で起動）・`list` |
| `dmmgameplayer/client.py` | `DMMClient`：パッケージの窓口。ログイン・マイゲーム・インストール・更新・アンインストールと、起動に必要な情報（`LaunchInfo`）の取得。`TokenStore`：アクセストークンの置き場所。`cli.py` はこれだけを使う |
| `dmmgameplayer/dgp_session.py` | `DgpSession`：DMM GAMES PLAYER の API クライアント。`Device`：DMM に伝える PC の情報。API のエラーは `DgpApiError` とそのサブクラス |
| `dmmgameplayer/game_files.py` | `GameFiles`：ゲームの最新版のファイル一覧と、その検査・ダウンロード。検査済みのファイルは更新日時を一覧の値に揃えておき、次回はサイズと更新日時が同じなら中身を読まない。`verify=True` は全ファイルを読む |
| `dmmgameplayer/game_install.py` | `GameInstall`：マイゲームのゲームを、install API の応答をもとに DMM GAMES PLAYER と同じ順（外部モジュール→専用インストーラー→ファイル）・同じ場所・同じ記録（`dmmgame.cnf`）でインストールする。`GameUninstall`：uninstall API の応答をもとに、専用のアンインストーラーの実行かフォルダーの削除でアンインストールする |
| `dmmgameplayer/game_store.py` | `StoreSearch`：ストアの無料ゲームの検索（1 ページずつ）。`StoreGame`：見つかったゲームとマイゲームへの追加。`StoreGameDetail`：ストアのページに載っている説明・動作環境・画像・ダウンロードサイズ。`MyGame`：マイゲームの一覧と、マイゲームからの削除。`GameAgreement`：ゲームの利用規約の取得と同意 |
| `dmmgameplayer/installed_games.py` | `InstalledGames`：インストール済みのゲームの一覧 `dmmgame.cnf` の読み書き（`game`・`add_game`・`set_version`・`remove_game`）。DMM GAMES PLAYER と同じ形式で、`cli.py` も同じ形式で持つ |
| `lib/dgp_player.py` | `DgpPlayer`：この PC にインストールされている DMM GAMES PLAYER（`dmmgame.cnf` の場所、トークンの保存、起動中かどうか） |
| `lib/account.py` | `Account`：ランチャーに取り込んだ DMM のアカウント。アクセストークンの置き場所と、期限切れのときのログインし直し |
| `dmmgameplayer/login.py` | `Login`：利用者にログインさせる方法のインターフェース。`LoginRedirect`：ログイン後に移動するページからコードを取り出す |
| `dmmgameplayer/browser.py` | `Browser` と `BrowserLogin`：PC のブラウザーでログインさせる `Login` の実装 |
| `lib/game_run.py` | `GameRun`：ゲーム 1 回分の実行。通常の起動、管理者としての起動、起動してすぐ止める、の 3 通り |
| `lib/transaction.py` | `Transaction`：途中で失敗したら、それまでのファイルの変更を元に戻す |
| `lib/error_message.py` | 例外から、利用者に見せる文言を選ぶ |
| `lib/operating_system.py` | `OperatingSystem`：OS によって違うこと（既定のフォルダー、プロセスの起動と昇格、トークンの保護、ショートカットの作成、起動コマンドの前置きの既定値、ゲームを何で起動するかなど）のインターフェース。`OperatingSystem.current()` が実行中の OS の実装を返す |
| `lib/windows.py` | `Windows`：Win32 API・PowerShell を使う実装。`Schtasks`：UAC を出さずに起動するためのタスクスケジューラのタスク |
| `lib/linux.py` | `Linux`：Linux デスクトップの実装。ゲームは Wine で動かし、ショートカットは `.desktop` ファイルにする |
| `dmmgameplayer/runtime.py` | `Runtime`：ゲーム（Windows のプログラム）を何で起動するかのインターフェース。起動コマンドの先頭に付けるものと、ゲームから見た `%USERPROFILE%` を返す。`Native` は Windows そのもの |
| `dmmgameplayer/wine.py` | `Wine`・`Proton`：Linux での `Runtime`。`WinePrefix`：Wine または Proton のプレフィックスと、その中の Windows のフォルダー。`DrmAuthToken`：DRM で保護されたゲームが起動時に読むトークンの書き出し。`cli.py` も使う |
| `lib/process_manager.py` | `ProcessIdManager`：ある時点より後に始まったプロセスを探す |
| `models/` | 設定ファイル（JSON）と画面の入力欄を結ぶデータクラス |
| `tab/` | 設定画面の各タブ |
| `static/` | 定数と設定の読み込み |

## 実装の約束事

- **`dmmgameplayer/` は UI にも OS にも依存させない。** このパッケージは `pyproject.toml` の `dependencies` だけで動きます（ブラウザーでのログインだけは `browser` の追加依存）。`i18n`・`tkinter`・`win32` や、`DMMGamePlayerFastLauncher/` 以下のモジュールを import しません。CI の `package` ジョブが、パッケージだけを入れた環境で import できることを確かめます。
- **OS によって違う処理は `OperatingSystem` に置く。** `win32`・`ctypes.windll`・`os.startfile` などを呼ぶのは `lib/windows.py` だけです。ほかのモジュールは `OperatingSystem.current()` を通して使い、`sys.platform` で分岐しません。`lib/windows.py` は Linux でも import できるように、pywin32 を使う場所で import します。
- **例外はデータと英語の素のメッセージだけを持つ。** 利用者に見せる文言は `lib/error_message.py` に登録します。新しい例外に専用の文言を付けるときは、関数を 1 つ足します。

  ```python
  @error_message.register
  def _(error: DgpLoginRequiredError) -> str:
      return i18n.t("app.lib.login_required") + "\n" + str(error)
  ```

  タブでの入力や選択が使えないときは `InputError`（`lib/toast.py`）に翻訳済みの文言を渡します。こちらはトーストに出るだけで、ログにトレースバックは残りません。

  API の `result_code` に対応する例外は、`DgpApiError` のサブクラスに `RESULT_CODE` を書けば `DgpApiError.from_response` が選びます。
- **ファイルを書き換える保存処理は `Transaction` で囲む。** 書き換える前に `tx.track(path)` を呼んでおくと、ブロックの途中で例外が出たときに元の内容へ戻ります。

  ```python
  with Transaction() as tx:
      ShortcutWriter.write_settings(tx, filename, self.data)
      game = self.data.game_info(self.dgp_config)
      ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=[filename])
  ```

- **関連する処理はクラスにまとめる。** モジュール直下に関数を並べると、どれが仲間なのかが伝わらず、名前も衝突しやすくなります。データを持つならメソッド、持たないなら static メソッド、生成は classmethod（`GameInfo.from_response` など）にします。
- **処理を差し込むための継承はしない。** 基底クラスのメソッドを `super()` で呼んで前後に処理を足す形や、揃えるためだけの抽象メソッドは避けます。似ている処理でも、違う処理は違うコードとして書きます（作成タブと編集タブのコールバックは別々に書いてあります）。
- **翻訳を足したら 4 言語すべてに足す。** `assets/i18n/` の値に `: ` を含めるとき、または `%` で始めるときは、値をクォートします。
