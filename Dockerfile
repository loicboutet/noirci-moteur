# syntax=docker/dockerfile:1
# check=error=true

# Image de production de Noirci.
#
# Le contexte de construction est la RACINE du depot, pas web/. C'est
# volontaire : l'application Rails a besoin de choses qui vivent a cote
# d'elle et que Docker ne pourrait pas copier depuis un contexte plus
# etroit, le moteur Ruby (engine/ruby), le repertoire des communes
# (data/gazetteer_communes.txt) et le modele ONNX.
#
# Deux choses ne sont pas dans git et sont donc fabriquees ici :
#   - le MODELE (180 Mo), telecharge depuis Hugging Face ou il est publie
#   - le BINAIRE Rust et les archives de telechargement, compiles a partir
#     des sources du depot
#
# Cela evite d'entasser 400 Mo de binaires dans l'historique git tout en
# livrant un site complet.

ARG RUBY_VERSION=3.3.3

# --------------------------------------------------------------- modele
# Deux provenances. Le deploiement depose le modele dans modele-ci/ (joint a
# une release du depot) : une nouvelle version part en ligne sans attendre sa
# publication sur Hugging Face. Sans ce dossier, on prend la version publique.
# L'empreinte est verifiee dans les deux cas : un modele n'est pas une
# dependance qu'on laisse changer sous nos pieds.
FROM docker.io/library/debian:bookworm-slim AS modele
RUN apt-get update -qq && apt-get install -y --no-install-recommends curl ca-certificates && \
    rm -rf /var/lib/apt/lists/*
COPY LICENSE modele.sha256 modele-ci* /local/
WORKDIR /modele
ARG HF=https://huggingface.co/5000dev/noirci/resolve/main
RUN set -e; for f in model_int8.onnx tokenizer.json config.json; do \
      if [ -s "/local/$f" ]; then cp "/local/$f" "$f"; \
      else curl -fsSL -o "$f" "$HF/onnx/$f"; fi; \
    done; sha256sum -c /local/modele.sha256

# --------------------------------------------------------------- binaire
# La version doit correspondre a celle qui a produit Cargo.lock : une
# dependance exige l'edition 2024, refusee par tout Rust anterieur a 1.85.
FROM docker.io/library/rust:1.97-slim-bookworm AS binaire
# g++ est indispensable : esaxx-rs, dependance du tokenizer, compile du C++
# par cc-rs. L'image rust slim n'embarque pas de compilateur C++.
RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends pkg-config libssl-dev ca-certificates g++ curl && \
    rm -rf /var/lib/apt/lists/*
# La bibliotheque ONNX Runtime OFFICIELLE, livree a cote du binaire. Celle que
# la crate ort lie en statique ne rend pas les memes etiquettes que la
# reference (19 documents sur 592) et exige une glibc plus recente.
RUN curl -fsSL -o /tmp/ort.tgz https://github.com/microsoft/onnxruntime/releases/download/v1.28.0/onnxruntime-linux-x64-1.28.0.tgz && \
    echo "a3e1b79d7bb1bf09696ce675f49e4064e6c81f6202b8225624fff0e93f8d6407  /tmp/ort.tgz" | sha256sum -c - && \
    tar -xzf /tmp/ort.tgz -C /opt
ENV ORT_LIB_PATH=/opt/onnxruntime-linux-x64-1.28.0/lib \
    ORT_PREFER_DYNAMIC_LINK=1 \
    RUSTFLAGS="-C link-arg=-Wl,-rpath,\$ORIGIN"
WORKDIR /src
COPY cli/Cargo.toml cli/Cargo.lock ./
COPY cli/src ./src
RUN cargo build --release --locked && strip target/release/noirci && \
    cp -L "$ORT_LIB_PATH/libonnxruntime.so.1" /src/

# --------------------------------------------------------------- extension
# Les paquets Chrome et Firefox, avec onnxruntime-web embarque : le navigateur
# interdit a une extension de charger du code distant.
FROM docker.io/library/node:22-bookworm-slim AS extension
RUN apt-get update -qq && apt-get install -y --no-install-recommends python3 && \
    rm -rf /var/lib/apt/lists/*
WORKDIR /depot
COPY LICENSE ./
COPY data/gazetteer_communes.txt data/tools_grand_public.txt data/
COPY extension/ extension/
RUN cd extension && npm ci --ignore-scripts && node preparer.js && node test.js && ./empaqueter.sh

# --------------------------------------------------------------- base
FROM docker.io/library/ruby:$RUBY_VERSION-slim AS base
WORKDIR /rails
RUN apt-get update -qq && \
    apt-get install --no-install-recommends -y curl libjemalloc2 sqlite3 && \
    rm -rf /var/lib/apt/lists /var/cache/apt/archives
ENV RAILS_ENV="production" \
    BUNDLE_DEPLOYMENT="1" \
    BUNDLE_PATH="/usr/local/bundle" \
    BUNDLE_WITHOUT="development"

# --------------------------------------------------------------- build
FROM base AS build
RUN apt-get update -qq && \
    apt-get install --no-install-recommends -y build-essential git pkg-config && \
    rm -rf /var/lib/apt/lists /var/cache/apt/archives

COPY web/Gemfile web/Gemfile.lock ./
RUN bundle install && \
    rm -rf ~/.bundle/ "${BUNDLE_PATH}"/ruby/*/cache "${BUNDLE_PATH}"/ruby/*/bundler/gems/*/.git && \
    bundle exec bootsnap precompile --gemfile

COPY web/ ./
# le moteur et ses donnees, references par Rails.root.join("..", ...)
COPY engine/ /engine/
COPY data/gazetteer_communes.txt data/tools_grand_public.txt /data/
COPY --from=modele /modele /models/noirci

RUN bundle exec bootsnap precompile app/ lib/

# La cle maitre n'existe pas au build : SECRET_KEY_BASE_DUMMY suffit a
# precompiler les assets sans acceder aux identifiants chiffres.
RUN SECRET_KEY_BASE_DUMMY=1 ./bin/rails assets:precompile

# Archives de telechargement, fabriquees a partir de ce qui est deja la.
COPY --from=binaire /src/target/release/noirci /tmp/noirci
COPY --from=binaire /src/libonnxruntime.so.1 /tmp/libonnxruntime.so.1
COPY --from=extension /depot/extension/dist /tmp/extension
COPY LICENSE MODELE cli/README.md /tmp/
COPY LICENSE binaires-ci* /tmp/systemes/
RUN set -e; \
    mkdir -p public/telechargements/binaire public/telechargements/modele public/telechargements/extension; \
    cp /tmp/extension/noirci-chrome.zip /tmp/extension/noirci-firefox.zip public/telechargements/extension/; \
    tar -C /models/noirci -czf public/telechargements/modele/noirci-modele.tar.gz \
        model_int8.onnx tokenizer.json config.json; \
    version="$(sed 's/^modele-//' /tmp/MODELE)"; mkdir -p "public/telechargements/modele/$version"; \
    cp /models/noirci/* "public/telechargements/modele/$version/"; \
    find /tmp/systemes -name 'noirci-*' -exec cp {} public/telechargements/binaire/ \;; \
    paquet=/tmp/paquet/noirci; mkdir -p "$paquet/modele"; \
    cp /tmp/noirci /tmp/libonnxruntime.so.1 "$paquet/"; \
    cp /models/noirci/* "$paquet/modele/"; \
    cp /tmp/README.md "$paquet/LISEZMOI.md"; cp /tmp/LICENSE "$paquet/"; \
    printf '#!/usr/bin/env bash\nset -e\nici="$(cd "$(dirname "$0")" && pwd)"\nmkdir -p "$HOME/.local/bin" "$HOME/.local/share/noirci"\ncp "$ici/noirci" "$ici/libonnxruntime.so.1" "$HOME/.local/bin/"\nchmod +x "$HOME/.local/bin/noirci"\ncp -r "$ici/modele" "$HOME/.local/share/noirci/"\necho "noirci installe dans ~/.local/bin"\n' > "$paquet/installer.sh"; \
    chmod +x "$paquet/installer.sh"; \
    tar -C /tmp/paquet -czf public/telechargements/binaire/noirci-complet-linux-x86_64.tar.gz noirci; \
    rm -rf /tmp/paquet /tmp/systemes /tmp/extension /tmp/noirci /tmp/libonnxruntime.so.1

# Manifeste des empreintes, lu par la page de telechargement. Distribuer un
# binaire sans empreinte verifiable demande une confiance aveugle.
RUN ruby -rjson -rdigest -e '\
    paquets = { "complet" => "binaire/noirci-complet-linux-x86_64.tar.gz", \
                "modele"  => "modele/noirci-modele.tar.gz", \
                "extension" => "extension/noirci-chrome.zip", \
                "extension_firefox" => "extension/noirci-firefox.zip" }; \
    { "macos_arm" => "aarch64-apple-darwin", "macos_intel" => "x86_64-apple-darwin", \
      "windows" => "x86_64-pc-windows-msvc", "linux_arm" => "aarch64-unknown-linux-gnu" }.each { |cle, cible| \
      f = Dir["public/telechargements/binaire/noirci-v*-#{cible}.*"].first; \
      paquets[cle] = f.delete_prefix("public/telechargements/") if f }; \
    m = paquets.transform_values { |r| p2 = "public/telechargements/#{r}"; \
        { "chemin" => "/telechargements/#{r}", "octets" => File.size(p2), \
          "sha256" => Digest::SHA256.file(p2).hexdigest } }; \
    File.write("config/telechargements.json", JSON.pretty_generate(m))'

# --------------------------------------------------------------- final
FROM base
COPY --from=build "${BUNDLE_PATH}" "${BUNDLE_PATH}"
COPY --from=build /rails /rails
COPY --from=build /engine /engine
COPY --from=build /data /data
COPY --from=build /models /models

# log/ et storage/ sont vides donc absents de git : on les cree avant de
# donner la main a l'utilisateur non privilegie, sinon chown echoue.
RUN groupadd --system --gid 1000 rails && \
    useradd rails --uid 1000 --gid 1000 --create-home --shell /bin/bash && \
    mkdir -p db log storage tmp && \
    chown -R rails:rails db log storage tmp
USER 1000:1000

ENTRYPOINT ["/rails/bin/docker-entrypoint"]
EXPOSE 80
CMD ["./bin/thrust", "./bin/rails", "server"]
