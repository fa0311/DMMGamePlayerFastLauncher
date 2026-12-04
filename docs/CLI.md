# CLI（Linux 向け）

`DMMGamePlayerFastLauncher/cli.py` は、Linux で DMM GAMES のゲームをインストール・更新し、Wine で起動するための CLI です。DMM GAMES PLAYER は要りません。[dmm-game-docker](https://github.com/fa0311/dmm-game-docker) がこれを使っています。

```sh
pip install -r requirements.cli.txt
python DMMGamePlayerFastLauncher/cli.py --help
```

## ゲームを宣言する

インストールしておきたいゲームを YAML に書きます。

```yaml
directory: ~/games          # この中に、ゲームごとのフォルダーが作られます
games:
  - product_id: mementomori
  - product_id: shinonex
    agree_to_terms: true    # 利用規約を読み、同意していることの宣言
  - product_id: some_adult_game
    game_type: ACL          # 省略すると GCL。成人向けは ACL
```

`apply` が、この内容どおりの状態にします。何度実行しても同じ結果になります。

```sh
python DMMGamePlayerFastLauncher/cli.py apply games.yml
```

ゲームごとに、次のうち必要なことだけを行います。

1. マイゲームに無ければ追加する。
2. 利用規約に未同意なら、規約を表示して同意するか尋ねる。`agree_to_terms: true` と書いてあれば尋ねずに同意する。同意しなければそこで止まる。
3. インストールされていなければインストールする。ゲームが外部モジュールや専用インストーラー（多くは VC++ のランタイム）を持っていれば、Wine で実行する。
4. インストール済みで最新版でなければ更新する。

YAML から消したゲームのアンインストールは行いません。

## 起動する

```sh
python DMMGamePlayerFastLauncher/cli.py launch mementomori
```

最新版でなければ更新してから、Wine で起動します。`list` はインストール済みの product_id を表示します。

## 保存されるもの

`--data-dir`（既定は `~/.dmmgameplayerfastlauncher`）に次のものを置きます。

| ファイル | 内容 |
|---|---|
| `token.json` | DMM のアクセストークン。本人だけが読める権限で保存します。有効なうちはブラウザーを開きません |
| `browser/` | ログインに使うブラウザーのプロファイル |
| `dmmgame.cnf` | インストール済みのゲームの一覧。DMM GAMES PLAYER と同じ形式です |

最初の実行と、トークンの期限が切れたときは、ブラウザーが開くので DMM にログインしてください。
