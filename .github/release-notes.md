## Windows

`DMMGamePlayerFastLauncher-Setup.exe` をダウンロードして実行します。

## Docker

ブラウザーから操作できるデスクトップで、DMM GAMES のゲームを Wine で動かします。次の内容を `docker-compose.yml` として保存し、`docker compose up -d` で起動します。

```yaml
name: dmm-game-docker

services:
  dgpfl:
    image: ghcr.io/fa0311/dmmgameplayerfastlauncher:{{TAG}}
    container_name: dgpfl
    ports:
      - "6951:6901"
    environment:
      - VNC_PW=password # user: kasm_user
    shm_size: "2gb"
    volumes:
      - games:/home/kasm-user/games
      - wine:/home/kasm-user/.wine
      - data:/home/kasm-user/.dmmgameplayerfastlauncher

volumes:
  games:
  wine:
  data:
```

`https://localhost:6951` を開き、ユーザー `kasm_user`、パスワード `password` でログインします。使い方は [Docker で使う](https://github.com/fa0311/DMMGamePlayerFastLauncher/blob/{{TAG}}/docs/DOCKER.md) を見てください。

