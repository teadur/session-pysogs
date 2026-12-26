# Running this community server

One container with PySOGS from this checkout. Everything it keeps is in `deploy/data`:

- `key_x25519`: the community's identity. Its public half is in every link, so without this file all
  links and all members' IDs in the community are lost. Never replace it, and keep a backup.
- `sogs.db` and `uploads/`: rooms, members, messages and files. Uploads expire after 15 days.
- `sogs.ini`: settings. `base_url` can change later; the identity stays the same, but links that
  people already use keep the old address.

## A new server

    cd deploy
    cp .env.example .env
    mkdir -m 700 data && cp sogs.ini.sample data/sogs.ini    # then set base_url
    docker compose build
    SOGS_NEW_KEY=yes docker compose up -d                    # makes the key, only this once
    docker compose up -d                                     # without it from now on

Without a key and without `SOGS_NEW_KEY=yes` the server refuses to start, so that a lost data folder
is noticed and not silently replaced by a new identity.

## Rooms and moderators

    alias sogs='docker compose exec sogs python3 -m sogs'
    sogs --add-room TOKEN --name "NAME"
    sogs --rooms + --add-moderators SESSION_ID --admin --visible   # admin of all rooms
    sogs --rooms TOKEN --remove-perms w                            # only moderators write
    sogs -L -v                                                     # rooms, links and moderators

More in `administration.md`.

## In front of it

The server speaks plain HTTP on `SOGS_BIND`. A web server with a certificate passes requests to it
and has to allow bodies of 11 MB. Session apps come in through Session nodes, so the addresses it sees
are not the members'. Accounts are limited to 5 messages in 16 seconds per room.

## Taking in upstream updates

    git fetch upstream && git merge upstream/dev
    docker run --rm -v "$PWD":/src:ro -w /src IMAGE python3 -m pytest -q -p no:cacheprovider
    cd deploy && docker compose build && docker compose up -d

IMAGE needs the packages of `deploy/Dockerfile` plus python3-pytest, python3-pycryptodome and
python3-requests. Back up `data` first: an update can change the database.
