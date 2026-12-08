# Linux デスクトップで使う

設定画面（GUI）は Linux のデスクトップでも動きます。ゲームは Windows のプログラムなので、Wine などを通して起動します。配布しているのは Windows 用のインストーラーだけなので、Linux ではソースから実行します。

画面を使わずにコマンドだけで操作したい場合は [CLI](CLI.md) を使ってください。

## 必要なもの

- [uv](https://docs.astral.sh/uv/)
- システムの Python 3.12 以降と Tk（Debian / Ubuntu では `python3-tk`）
- Wine
- ログインに使うブラウザ（Chrome・Edge・Firefox のいずれか）

## 起動

```sh
git clone https://github.com/fa0311/DMMGamePlayerFastLauncher.git
cd DMMGamePlayerFastLauncher
uv sync --python /usr/bin/python3
uv run python tools/licenses.py LICENSE assets/license/LICENSE
uv run python DMMGamePlayerFastLauncher/DMMGamePlayerFastLauncher.py
```

Python はシステムのものを指定します。uv が用意する Python の Tk はフォントを滑らかに描けず、日本語が読みにくくなるためです。

設定は、起動したときのフォルダーの `data/` に保存されます。

## Windows との違い

| 項目 | Linux での動き |
|---|---|
| ゲームの起動 | 設定の「起動コマンドの前置き」（既定は `wine`）を先頭に付けて起動する。`gamemoderun wine` のように複数の語を書ける。設定の「Proton のフォルダー」を指定すると、前置きの代わりに [Proton](PROTON.md) で起動する |
| ゲームの外部モジュール・インストーラー・アンインストーラー | ゲームと同じ方法で実行する |
| ゲームのインストール先の既定 | `~/games`（[CLI](CLI.md) と同じ）。Windows では `C:\Users\<ユーザー>\Games` |
| インストール済みのゲームの一覧 | `~/.dmmgameplayerfastlauncher/dmmgame.cnf`。[CLI](CLI.md) と共通で、どちらで入れたゲームももう一方から見える |
| ショートカット | デスクトップに `.desktop` ファイルを作る。アイコンはランチャーのものになる |
| 管理者権限（UAC） | Wine には無いので、UAC に関するショートカットのボタンは出ない。管理者権限を求めるゲームも普通に起動する |
| アクセストークン | 暗号化せず、本人だけが読める権限（600）のファイルに保存する。Windows では DPAPI で暗号化する |
| DRM のトークン | Wine のプレフィックス（`$WINEPREFIX`、無ければ `~/.wine`）の `users/<ユーザー名>/.DMMGamePlayer` に置く。[Proton](PROTON.md) で起動するときは、Proton の環境の `users/steamuser/.DMMGamePlayer` に置く |

Wine で起動しないゲームは、[Proton で起動する](PROTON.md)を試してください。

Wine のプレフィックスを変えるときは、`WINEPREFIX` を設定してからランチャーを起動してください。ショートカットから起動するときも同じ環境変数が要るので、前置きを `env WINEPREFIX=/path/to/prefix wine` のように書くと確実です。
