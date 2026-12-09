# CLI（Linux 向け）

`DMMGamePlayerFastLauncher/cli.py` は、Linux で DMM GAMES のゲームをインストール・更新し、Wine で起動するための CLI です。DMM GAMES PLAYER は要りません。画面で操作したい場合は [Linux デスクトップで使う](LINUX.md) を見てください。[Docker のイメージ](DOCKER.md)がこれを使っています。

```sh
uv sync --no-default-groups --group cli
uv run --no-sync python DMMGamePlayerFastLauncher/cli.py --help
```

## コマンド

| コマンド | 内容 |
|---|---|
| `search [キーワード]` | ストアの無料ゲームを検索し、product_id とタイトルを表示する。キーワードを省くとすべて表示する。`--adult` で成人向けを検索する |
| `add <product_id>` | ゲームをマイゲームに追加する |
| `install <product_id>` | マイゲームのゲームをインストールする。`--directory`（既定は `~/games`）の中にゲームのフォルダーが作られる |
| `update <product_id>` | インストール済みのゲームを最新版にする |
| `uninstall <product_id>` | インストール済みのゲームをアンインストールする。ゲームのフォルダーを削除する。専用のアンインストーラーがあるゲームでは、それを Wine で実行する |
| `remove <product_id>` | ゲームをマイゲームから削除する。`add` でもう一度追加できる |
| `launch <product_id>` | 最新版でなければ更新してから、Wine で起動する。`--no-update` で更新しない |
| `list` | インストール済みのゲームの product_id を表示する |
| `device-auth` | このデバイスを DMM に認証する。認証コードがアカウントのメールアドレスに届くので、尋ねられたら入力する。`launch` が `result_code: 307` で失敗するゲームで、最初に 1 回だけ必要 |

```sh
python DMMGamePlayerFastLauncher/cli.py search メメントモリ
python DMMGamePlayerFastLauncher/cli.py add mementomori
python DMMGamePlayerFastLauncher/cli.py install mementomori
python DMMGamePlayerFastLauncher/cli.py launch mementomori
```

- 成人向けのゲームは、`add`・`install`・`remove` に `--game-type ACL` を付けます（既定は `GCL`）。
- 利用規約に未同意のゲームを `install` すると、規約を表示して同意するか尋ねます。`--agree` を付けると尋ねずに同意します。
- ゲームが外部モジュールや専用インストーラー（多くは VC++ のランタイム）を持っていれば、`install` がそれを Wine で実行します。
- Windows のプログラムは、すべて `--launch-prefix`（既定は `wine`、環境変数 `DGP_LAUNCH_PREFIX` でも指定できる）を先頭に付けて実行します。`python DMMGamePlayerFastLauncher/cli.py --launch-prefix "gamemoderun wine" launch mementomori` のように、コマンドの前に書きます。 Wine で起動しないゲームは、[Proton で起動する](PROTON.md)を試してください。
- `--proton <Proton のフォルダー>`（環境変数 `DGP_PROTON` でも指定できる）を付けると、`--launch-prefix` の代わりに [Proton](PROTON.md) で実行します。

## 保存されるもの

`--data-dir`（既定は `~/.dmmgameplayerfastlauncher`）に次のものを置きます。

| ファイル | 内容 |
|---|---|
| `token.json` | DMM のアクセストークン。本人だけが読める権限で保存します。有効なうちはブラウザーを開きません |
| `browser/` | ログインに使うブラウザーのプロファイル |
| `dmmgame.cnf` | インストール済みのゲームの一覧。DMM GAMES PLAYER と同じ形式です |
| `device.json` | DMM に伝えるデバイスの情報。最初の実行で作ります。消すと別のデバイスとして扱われ、`device-auth` のやり直しが要ります |

最初の実行と、トークンの期限が切れたときは、ブラウザーが開くので DMM にログインしてください。
