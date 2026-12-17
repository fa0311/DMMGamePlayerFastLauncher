# dmmgameplayer

DMM GAMES のゲームを、DMM GAMES PLAYER なしでインストール・更新・起動するための Python パッケージです。[DMMGamePlayerFastLauncher](https://github.com/fa0311/DMMGamePlayerFastLauncher) が DMM とやり取りする部分を切り出したもので、ほかのランチャーに DMM のゲームを組み込むために使えます。

バージョンは `0.x` です。クラスや引数は、互換性を保たずに変えることがあります。

## インストール

```sh
pip install dmmgameplayer
```

PC のブラウザーでログインさせる `BrowserLogin` を使うときは、Selenium も入れます。

```sh
pip install "dmmgameplayer[browser]"
```

Python 3.12 以降が必要です。

## 使い方

```python
from pathlib import Path

from dmmgameplayer import DMMClient, PrefixProgramRunner
from dmmgameplayer.browser import Browser, BrowserLogin

data = Path.home().joinpath(".config", "my-launcher", "dmm")
login = BrowserLogin(Browser.CHROME, Browser.CHROME.profile_arguments(data.joinpath("browser")))
client = DMMClient.at(data, login, PrefixProgramRunner(["wine"]))

for game in client.library():
    print(game.product_id, game.game_type, game.title)

client.install("mementomori", "GCL", Path.home().joinpath("games"))
client.update("mementomori")

info = client.launch_info("mementomori")
print(info.command(["wine"]), info.directory)
```

`DMMClient.at(data_dir, login, runner)` は、アクセストークン（`token.json`）・DMM に伝えるデバイス（`device.json`）・インストール済みのゲームの一覧（`dmmgame.cnf`）を `data_dir` に置きます。置き場所を自分で決めるときは、`DMMClient(token_store, user_login, device, installed, runner)` を直接作ります。

| メソッド | 内容 |
|---|---|
| `login()` | 利用者にログインさせ、アクセストークンを保存する |
| `session(adult=False)` | ログイン済みの `DgpSession`。保存したトークンが使えなくなったときだけログインさせる |
| `search(keyword="", adult=False)` | ストアの無料ゲームを検索する |
| `library()` | マイゲームのゲーム（ブラウザーで遊ぶものを除く） |
| `add(product_id, game_type)` / `remove(product_id, game_type)` | マイゲームに追加する／マイゲームから外す |
| `installed_games()` / `installed_game(product_id)` | インストール済みのゲーム |
| `agreements(product_id, game_type)` / `agree(product_id, game_type)` | ゲームの利用規約と、それへの同意 |
| `install(product_id, game_type, directory, progress=None)` | マイゲームのゲームをインストールする。`directory` の中にゲームのフォルダーができる |
| `update(product_id, progress=None)` | 最新版に更新する |
| `uninstall(product_id)` | アンインストールする |
| `launch_info(product_id)` | 起動に必要な情報（`LaunchInfo`）。1 回の起動にだけ使える |
| `request_device_code()` / `authenticate_device(name, code)` | デバイスの認証 |

`game_type` は `library()` が返す `MyGame.game_type` です（一般向けは `GCL`、成人向けは `ACL` など）。

### ログイン

ログインの画面は呼び出し側で作れます。`Login` を継承して `code(url)` を実装してください。`url` のページを利用者に見せ、ログインが終わって移動した先のアドレスから `LoginRedirect.code()` でコードを取り出して返します。

```python
from dmmgameplayer import Login, LoginRedirect


class WebViewLogin(Login):
    def code(self, url: str) -> str:
        view = open_web_view(url)  # 自分のアプリのウィンドウ
        while True:
            code = LoginRedirect.code(view.current_url())
            if code is not None:
                view.close()
                return code
            view.wait()
```

アクセストークンの置き場所も差し替えられます。`TokenStore` を継承して `read()` と `write(token)` を実装し、`DMMClient` に渡します。`FileTokenStore` は、本人だけが読めるファイルに保存します。

### 利用規約

利用規約に同意していないゲームの `install()` は `DgpAgreementRequiredError` になります。`agreements()` で規約を表示し、`agree()` で同意してから、もう一度 `install()` を呼びます。

### 進捗

`install()` と `update()` に `UpdateProgress` を渡すと、進み具合が分かります。`read()` はその時点の状態（検査中かダウンロード中か、済んだバイト数、全体のバイト数）を返します。変わるたびに呼ばれる関数を渡すこともできます。この関数はダウンロードのスレッドから、複数同時に呼ばれます。

```python
from dmmgameplayer import UpdateProgress

progress = UpdateProgress(lambda phase, done, total: print(phase, done, total))
client.install("mementomori", "GCL", Path.home().joinpath("games"), progress)
```

### 起動

`launch_info()` はゲームを起動しません。返ってきた `LaunchInfo` を使って、呼び出し側で起動します。

| 属性・メソッド | 内容 |
|---|---|
| `program` | ゲームの実行ファイル |
| `arguments` | 実行ファイルに渡す引数。DMM が 1 回の起動ごとに発行する |
| `directory` | ゲームを起動するフォルダー |
| `command(prefix)` | 起動するコマンド。`prefix` は `["wine"]` など、Windows のプログラムを起動するためのコマンド |
| `drm_auth_token` | DRM で保護されたゲームが起動時に読むトークン。無いゲームは `None` |
| `write_drm_auth_token(user_profile)` | そのトークンを、ゲームが動く Windows の `%USERPROFILE%` に置く |

起動が `DgpDeviceCheckError`（result_code 307）になるゲームは、デバイスの認証が要ります。`request_device_code()` でメールに認証コードを送らせ、`authenticate_device(name, code)` で認証します。

### インストーラーの実行

ゲームによっては、インストールのときに Windows のプログラム（ランタイムや専用のインストーラー）を実行します。その方法は `ProgramRunner` で決めます。`PrefixProgramRunner(["wine"])` は、コマンドの先頭に `wine` を付けて実行します。

## 注意

DMM が公開している API ではありません。DMM GAMES PLAYER の通信に合わせて作っているので、DMM 側の変更で動かなくなることがあります。
