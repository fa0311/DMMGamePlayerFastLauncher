# Built from the root of the repository: docker compose -f docker/docker-compose.yml build
ARG BASE_TAG="develop"
ARG BASE_IMAGE="core-ubuntu-noble"
FROM kasmweb/$BASE_IMAGE:$BASE_TAG

LABEL org.opencontainers.image.source="https://github.com/fa0311/DMMGamePlayerFastLauncher"

USER root

ENV HOME /home/kasm-default-profile
ENV STARTUPDIR /dockerstartup
WORKDIR $HOME

### Envrionment config
ENV DEBIAN_FRONTEND noninteractive
ENV KASM_RX_HOME $STARTUPDIR/kasmrx
ENV INST_SCRIPTS $STARTUPDIR/install

### Install scripts of the Kasm workspace images, at a fixed commit
ADD https://github.com/kasmtech/workspaces-images.git#c60bf19830e1976007e6a471abb6fccc26b07fd4 /opt/workspaces-images
RUN mkdir -p $INST_SCRIPTS

### Install Tools
RUN cp -r /opt/workspaces-images/src/ubuntu/install/tools $INST_SCRIPTS/tools && bash $INST_SCRIPTS/tools/install_tools_deluxe.sh  && rm -rf $INST_SCRIPTS/tools/

# Install Utilities
RUN cp -r /opt/workspaces-images/src/ubuntu/install/misc $INST_SCRIPTS/misc && bash $INST_SCRIPTS/misc/install_tools.sh && rm -rf $INST_SCRIPTS/misc/

# Install Google Chrome
RUN cp -r /opt/workspaces-images/src/ubuntu/install/chrome $INST_SCRIPTS/chrome && bash $INST_SCRIPTS/chrome/install_chrome.sh  && rm -rf $INST_SCRIPTS/chrome/

### Install Sublime Text
RUN cp -r /opt/workspaces-images/src/ubuntu/install/sublime_text $INST_SCRIPTS/sublime_text && bash $INST_SCRIPTS/sublime_text/install_sublime_text.sh  && rm -rf $INST_SCRIPTS/sublime_text/

### Install WINE
RUN cp -r /opt/workspaces-images/src/ubuntu/install/wine $INST_SCRIPTS/wine && bash $INST_SCRIPTS/wine/install_wine.sh  && rm -rf $INST_SCRIPTS/wine/

RUN rm -rf /opt/workspaces-images

### Install DMMGamePlayerFastLauncher: the CLI and the settings window
RUN apt-get update \
  && apt-get install -y --no-install-recommends python3 python3-tk fonts-noto-cjk locales \
  && locale-gen ja_JP.UTF-8 \
  && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
# The dependencies, at the versions of uv.lock, in /opt/dgpfl-deps/.venv
COPY ./pyproject.toml ./uv.lock /opt/dgpfl-deps/
RUN uv sync --directory /opt/dgpfl-deps --locked --no-install-project --no-group build --no-group dev --no-cache --python /usr/bin/python3
COPY ./DMMGamePlayerFastLauncher /opt/dgpfl
# The package of the project is not installed: it is found next to the programs that import it
COPY ./dmmgameplayer /opt/dgpfl/dmmgameplayer
COPY ./assets /opt/dgpfl-assets
# The licenses the help tab shows
COPY ./LICENSE ./tools/licenses.py /opt/dgpfl-deps/
RUN /opt/dgpfl-deps/.venv/bin/python /opt/dgpfl-deps/licenses.py /opt/dgpfl-deps/LICENSE /opt/dgpfl-assets/license/LICENSE

# bin/wine comes before the real wine in PATH and starts it with a Japanese locale and Japanese fonts
COPY ./docker/wine/ /opt/dgpfl-wine/
COPY ./docker/bin/ /usr/local/bin/
RUN chmod +x /usr/local/bin/dgp /usr/local/bin/dgp-gui /usr/local/bin/wine

### dgp-proton starts a program with a Proton the user brings (DGP_PROTON)
COPY ./docker/proton/ /opt/dgpfl-proton/
RUN chmod +x /opt/dgpfl-proton/dgp-proton && ln -s /opt/dgpfl-proton/dgp-proton /usr/local/bin/dgp-proton

### Desktop launcher (copied to the home directory on startup by kasm profile sync)
COPY ./docker/launch/ $HOME/Desktop/
RUN chmod +x $HOME/Desktop/*.sh $HOME/Desktop/*.desktop

#ADD ./src/common/scripts $STARTUPDIR
RUN $STARTUPDIR/set_user_permission.sh $HOME

RUN chown 1000:0 $HOME

ENV HOME /home/kasm-user
WORKDIR $HOME
RUN mkdir -p $HOME/games $HOME/.wine $HOME/.dmmgameplayerfastlauncher && chown -R 1000:0 $HOME

USER 1000

CMD ["--tail-log"]
