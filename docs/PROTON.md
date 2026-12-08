# Proton で起動する

Linux と Docker では、ゲームを Wine の代わりに [Proton](https://github.com/ValveSoftware/Proton) で起動できます。Wine では起動しないゲームのためのものです。

## Wine と Proton のどちらを使うか

既定は Wine です。ディストリビューションのパッケージだけで動き、GPU が無くても起動します。まず Wine で試し、起動しないゲームだけ Proton にしてください。

| | Wine | Proton |
|---|---|---|
| 用意するもの | ディストリビューションの `wine` | Proton を自分で展開する（数百 MB） |
| 描画 | OpenGL。GPU が無くても動く | Vulkan（DXVK）。Vulkan が使える GPU が要る |
| ゲーム向けの修正 | 無い | Proton とその派生版が持つ修正が入る |
| Wine の環境 | `~/.wine` | `~/.dmmgameplayerfastlauncher/proton/pfx`（Wine とは別） |

確認できているのは次の組み合わせです。

| ゲーム | Wine 10.0 | DW-Proton 11.0-18 |
|---|---|---|
| 学園アイドルマスター（`gakumas`） | 起動しない（ウィンドウが出る前に異常終了する） | 起動する |

学園アイドルマスターは、[DW-Proton](https://github.com/dawn-winery/dwproton-mirror) と Vulkan が使える GPU の組み合わせで確認しました。ほかの Proton では確認していません。

## 使い方

1. Proton を展開します。`proton` というスクリプトが入っているフォルダーを、環境変数 `DGP_PROTON` に設定します。
2. 起動コマンドの前置きを、このリポジトリの [`docker/proton/dgp-proton`](../docker/proton/dgp-proton) にします。

[CLI](CLI.md) では次のようにします。

```sh
export DGP_PROTON=~/dwproton-11.0-18-x86_64
export DGP_LAUNCH_PREFIX=/path/to/DMMGamePlayerFastLauncher/docker/proton/dgp-proton
python DMMGamePlayerFastLauncher/cli.py install gakumas
python DMMGamePlayerFastLauncher/cli.py launch gakumas
```

インストールもこの前置きで行ってください。ゲームが持ってくるインストーラー（Visual C++ のランタイムなど）は、起動に使う Wine の環境に入れる必要があるためです。Wine でインストール済みのゲームは、`uninstall` してから入れ直します。

[設定画面](LINUX.md)では、`DGP_PROTON` を設定してからランチャーを起動し、設定の「起動コマンドの前置き」を `/path/to/docker/proton/dgp-proton` にします。ショートカットから起動するときも同じ環境変数が要るので、`~/.profile` などに書いて、デスクトップ全体に設定しておくと確実です。

[Docker のイメージ](DOCKER.md)には `dgp-proton` が入っています。Proton 自体は入っていないので、`data` ボリューム（`~/.dmmgameplayerfastlauncher`）などに展開してください。

```sh
export DGP_PROTON=~/.dmmgameplayerfastlauncher/dwproton-11.0-18-x86_64
dgp --launch-prefix dgp-proton install gakumas
dgp --launch-prefix dgp-proton launch gakumas
```

コンテナーから GPU を使えるようにしていない場合、Vulkan が使えないので Proton の描画は動きません。Docker の中での動作は確認していません。

## 環境変数

| 変数 | 内容 |
|---|---|
| `DGP_PROTON` | Proton のフォルダー。必須。ランチャーは、これが設定されていると Proton の環境を使う |
| `STEAM_COMPAT_DATA_PATH` | Proton が Wine の環境を置くフォルダー。既定は `~/.dmmgameplayerfastlauncher/proton` |

## 仕組み

`dgp-proton` は、プログラムを `proton run` で起動します。その際、[`launch.cmd`](../docker/proton/launch.cmd) を間に挟みます。

CrackProof で保護されたゲームは、起動時に自分のドライバー（`usrdrv*.sys`）を `system32` に書き出し、Windows に読み込ませようとします。Wine はこの方法ではドライバーを読み込まないので、ゲームはウィンドウを出さずに終了します。同じドライバーがサービスとしてすでに動いていれば、ゲームは起動します。

`launch.cmd` は次のことをします。

1. `C:\dgpfl-drivers` に取ってあるドライバーを、サービスとして開始する
2. プログラムを起動し、同じ名前のプロセスがなくなるまで待つ
3. プログラムが終わったあと、`system32` に新しい `usrdrv*.sys` があれば、`C:\dgpfl-drivers` に取っておき、サービスとして開始して、プログラムをもう一度起動する

そのため、こうしたゲームは最初の 1 回だけ、起動に少し余分に時間がかかります。ドライバーはゲーム自身が書き出したものをそのまま使い、外からは取得しません。

## 制限

- DRM のトークンは、ランチャーに `DGP_PROTON` が設定されていれば、Proton の環境（`$STEAM_COMPAT_DATA_PATH/pfx` の `users/steamuser/.DMMGamePlayer`）に置きます。前置きの中だけで `env DGP_PROTON=...` と設定すると、ランチャーからは Proton を使っていることが分からないので、トークンは Wine の環境に置かれます。DRM のトークンを読むゲームの起動は、Proton では確認していません。
- インストーラーの画面（Visual C++ のランタイムなど）は、Wine のときと同じく表示されます。画面の指示どおりに進めてください。インストーラーには 32 ビットのプログラムが多く、Proton がそれを描画するには 32 ビットのライブラリ（FreeType など）がホストに要ります。無いと画面の文字が表示されません。
