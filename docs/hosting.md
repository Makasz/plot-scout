# Hosting the public service

The page is at [makasz.github.io/plot-scout](https://makasz.github.io/plot-scout/). This is how it runs.

The work is split in two, because the price register doesn't answer GitHub's servers: the first run there timed out on every attempt. It answers a home connection in Poland. Whether it refuses foreign addresses or data centres isn't known.

| Part | Runs on | What it does |
|---|---|---|
| [`scripts/release.py`](../scripts/release.py) | A computer in Poland | Downloads, cleans and checks the sales, and stores them on the `data` release |
| [`publish.yml`](../.github/workflows/publish.yml) | GitHub Actions | Puts the page and the newest stored data on GitHub Pages |

## First launch

1. In the repository, open **Settings → Pages** and set **Source** to **GitHub Actions**.
2. Install the [GitHub CLI](https://cli.github.com) and run `gh auth login`.
3. In a clone of the repository, run `pip install -e .` and then `python scripts/release.py`.

The page appears at `https://makasz.github.io/plot-scout/`. To update it, run step 3's second command again.

## Upkeep

- **Missed or failed runs.** The page keeps its last good data, and says so once that is more than three months old.
- **Objections.** If someone asks to have a sale removed, add its parcel number to `excluded-parcels.txt` in the clone and run `release.py` again. Git ignores that file. Later runs leave the sale out too. The script warns when a number matches no sale.
- **The source may move.** Poland's geodesy office calls its national register service [temporary](https://www.geoportal.gov.pl/pl/dane/rejestr-cen-nieruchomosci-rcn/), until the counties publish their own. A change would stop the runs, not corrupt the data.
- **Limits.** Pages allows a 1 GB site and about 100 GB of traffic a month, and [isn't meant](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) for running a commercial service.

## Terms of the data

The register is free, no licence is issued for it, and anyone who publishes work based on it must name the source. [LEGAL.md](../LEGAL.md) has the provisions. The page credits the source and says when it was read.

## Moving to a cloud provider

The [Dockerfile](../Dockerfile) runs the same refresh and writes the same files to `/site`:

```bash
docker build -t plot-scout .
docker run --rm -v "$PWD/site:/site" plot-scout
```

| Now | Google Cloud | AWS | Azure |
|---|---|---|---|
| `release.py` on a schedule | Cloud Scheduler and a Cloud Run job | EventBridge and an ECS task | Container Apps job |
| Pages | Cloud Storage with a load balancer | S3 with CloudFront | Blob Storage static website |
| Release files | Versioned bucket | Versioned bucket | Blob versioning |

Pick a region in Poland, such as Google Cloud's `europe-central2` or Azure's Poland Central, and first check that the register answers there. Nobody has tried it yet.

Keep `/site` between runs, because each run compares its result with what is already there. To put the valuation behind an API, wrap `estimate` from `valuation.py`. It has no dependencies.
