# Deploying the wordbank

The download page is published by **`./deploy`** from this repo. That's the whole
procedure.

```sh
./deploy
```

It regenerates `site/`, sanity-gates it, and rsyncs to the server. Live at
**https://staghorn.ai/treasure/medical-wordbank-for-wispr/**.

## This project is independent

This repo owns the wordbank end to end: the data pipeline, the packs, the page,
the licence, the docs and the deploy. It is **not** part of the staghorn.ai repo
and none of its files live there.

The single point of contact with Staghorn is **the domain**. The page is served
by Staghorn's nginx container out of its docroot, so our deploy target is a path
underneath it:

```
root@31.97.13.197:/docker/staghorn/site/treasure/medical-wordbank-for-wispr/
```

That path is the entire coupling. We write only our own subdirectory; we never
touch Staghorn's homepage, POPper, or the nginx config.

## Why `--delete` is safe here but not there

`./deploy` rsyncs **with `--delete`**, scoped to our own subdirectory. That's
correct: we own it exclusively, and a stale pack from an older build (say
`cardiology-3-of-3.csv` after a rebuild produced only two parts) must not linger
and be offered as a download.

The inverse is a real hazard, and it belongs to the *other* repo: because
`site/treasure/` on the server is shared, anyone rsyncing **`treasure/` from
staghorn.ai with `--delete` would wipe this site off the live server**, since
that repo holds only POPper. It's documented in staghorn.ai's README and its
`deploy/docker-compose.yml`. Nothing here can prevent it.

## No nginx changes needed

The slug `medical-wordbank-for-wispr` is all-lowercase, so stock `location /`
plus nginx's `index` directive serve it. (POPper needs a case-insensitivity
block because of its mixed-case slug; we don't.)

Static content under the docroot is served live from a bind mount, so **no
container restart** is required after a deploy. `docker compose up -d
--force-recreate` is only ever needed when Staghorn's `default.conf` changes —
which is not something this project does.

## Verifying a deploy

```sh
curl -sI https://staghorn.ai/treasure/medical-wordbank-for-wispr/ | head -1
curl -s https://staghorn.ai/treasure/medical-wordbank-for-wispr/master/wordbank-complete.txt | wc -l
```

The second should match the term count `pipeline/build_master.py` printed. The
page's hero stats, specialty list and file counts are all injected from
`packs.json` at build time, so if the files are right the page is right.

## If you don't have server access

`./deploy` needs SSH to the host. Without it, build locally and hand the folder
to someone who does:

```sh
python3 pipeline/build_site.py     # writes site/
rsync -av --delete site/ root@31.97.13.197:/docker/staghorn/site/treasure/medical-wordbank-for-wispr/
```
