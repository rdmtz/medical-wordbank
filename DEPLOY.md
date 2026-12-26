# Deploying the wordbank

The download page is published by **`./deploy`** from this repo. That's the whole
procedure.

```sh
./deploy
```

It regenerates `site/`, sanity-gates it, and deploys it to the Cloudflare Worker
`staghorn-wordbank`. Live at
**https://staghorn.ai/treasure/medical-wordbank-for-wispr/**.

## This project is independent

This repo owns the wordbank end to end: the data pipeline, the packs, the page,
the licence, the docs and the deploy. It is **not** part of the staghorn.ai repo
and none of its files live there.

The single point of contact with Staghorn is **the domain**. A Worker route sends
`staghorn.ai/treasure/medical-wordbank-for-wispr*` to this project's own Worker;
everything else on the domain belongs to Staghorn. Neither can overwrite the other.

## Verifying a deploy

```sh
curl -sI https://staghorn.ai/treasure/medical-wordbank-for-wispr/ | head -1
curl -s https://staghorn.ai/treasure/medical-wordbank-for-wispr/master/wordbank-complete.txt | wc -l
```

The second should match the term count `pipeline/build_master.py` printed. The
page's hero stats, specialty list and file counts are all injected from
`packs.json` at build time, so if the files are right the page is right.

## If you don't have Cloudflare access

`./deploy` needs `npx wrangler login` with access to the Cloudflare account that
holds staghorn.ai. Without it, run `python3 pipeline/build_site.py` and hand the
repo to someone who does.
