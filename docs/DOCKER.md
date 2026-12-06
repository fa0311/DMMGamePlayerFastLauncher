# Docker で使う

DMM GAMES のゲームを、DMM GAMES PLAYER なしで Docker の中の Wine で動かします。
ブラウザーから操作できるデスクトップ（[Kasm](https://github.com/kasmtech/workspaces-images)）に、[CLI](CLI.md) と設定画面を入れたイメージです。Dockerfile などは [`docker/`](../docker) にあります。

## 使い方

イメージは `ghcr.io/fa0311/dmmgameplayerfastlauncher` で配っています。タグはリリースと同じ名前（`v6.5.0` など）で、`latest` は最新の正式リリースです。[Releases](https://github.com/fa0311/DMMGamePlayerFastLauncher/releases) の各リリースに、そのバージョンの `docker-compose.yml` の例があります。

リポジトリの [`docker/docker-compose.yml`](../docker/docker-compose.yml) を使う場合は次のとおりです。

```sh
git clone https://github.com/fa0311/DMMGamePlayerFastLauncher
cd DMMGamePlayerFastLauncher
docker compose -f docker/docker-compose.yml up -d
```

配っているイメージではなく手元のソースからビルドするときは、`--build` を付けます。

1. `https://localhost:6951` を開き、ユーザー `kasm_user`、パスワード `password`（`docker/docker-compose.yml` の `VNC_PW`）でログインします。
2. デスクトップの **Install DMM game** を実行し、ゲームの product_id（例：`mementomori`）を入力します。初回はブラウザーが開くので、DMM にログインしてください。
3. ゲームがマイゲームに追加されてインストールされ、そのゲームのランチャーがデスクトップにできます。利用規約に未同意のゲームは、規約が表示されて同意するか尋ねられます。
4. ランチャーを実行すると、最新版に更新してから Wine で起動します。

## CLI

コンテナーの中では、[CLI](CLI.md) を `dgp` として使えます。product_id を調べるときや、成人向けのゲームを入れるときはこちらを使ってください。

```sh
dgp search メメントモリ
dgp add mementomori
dgp install mementomori
dgp update mementomori
dgp launch mementomori
dgp list
dgp uninstall mementomori
dgp remove mementomori
```

`uninstall` はゲームのファイルを消し、`remove` はマイゲームから外します。Wine の代わりに別のコマンドを通して起動するときは、`dgp --launch-prefix "gamemoderun wine" launch mementomori` のように指定します（環境変数 `DGP_LAUNCH_PREFIX` でも指定できます）。Wine で起動しないゲームは、[Proton で起動する](PROTON.md)を試してください。

起動が `result_code: 307` で失敗するゲームは、デバイスの認証が要ります。`dgp device-auth` を実行し、メールで届いた認証コードを入力してください。設定画面から起動する場合は、設定画面の「アカウント」→「デバイスの登録」で認証します（CLI と設定画面は別のデバイスとして扱われます）。

## Wine

イメージの `wine` は、日本語のロケール（`ja_JP.UTF-8`）で本物の Wine を起動するスクリプトです。DMM のゲームは日本語のロケールでないと文字化けするものがあるためです。Windows の日本語フォント（MS UI Gothic など）を Noto CJK に置き換える設定も、Wine の環境ごとに初回だけ登録します。これがないと、ダイアログの日本語が □ で表示されます。

## 設定画面

デスクトップの **DMMGamePlayerFastLauncher** で、Windows 版と同じ設定画面が開きます（[Linux デスクトップで使う](LINUX.md) と同じ動きです）。アカウントの登録、ゲームのインストール・アンインストール、ショートカットの作成ができます。

- インストール済みのゲームの一覧は CLI と共通です。どちらで入れたゲームも、もう一方から見えます。
- ログインは CLI とは別に持ちます。設定画面で使うアカウントは、設定画面の「アカウント」で登録してください。
- 設定は `data` ボリュームの `gui/` に保存されます。
- 作ったショートカットはデスクトップに置かれます。デスクトップはボリュームではないので、コンテナーを作り直すと消えます。設定は残るので、ショートカットの編集から作り直せます。

## 保存されるもの

| ボリューム | 内容 |
|---|---|
| `games` | ゲームのファイル（`/home/kasm-user/games`）。設定画面でも CLI でも、インストール先の既定はここです。ほかのフォルダーに入れたゲームは、コンテナーを作り直すと消えます |
| `wine` | Wine の環境 |
| `data` | DMM のログイン（アクセストークンとブラウザーのプロファイル）、インストール済みのゲームの一覧 |

`data` には DMM のアクセストークンが入っています。他人に渡さないでください。

## dmm-game-docker から移る

このイメージは、以前は [dmm-game-docker](https://github.com/fa0311/dmm-game-docker) で配っていました。Compose のプロジェクト名を同じ `dmm-game-docker` にしてあるので、同じマシンで起動すれば以前のボリューム（ゲーム・Wine の環境・ログイン）をそのまま使います。
