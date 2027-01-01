# Hosting the public service

## First launch on GitHub

1. In the repository, open **Settings → Pages** and set **Source** to **GitHub Actions**.
2. Open **Actions → Publish** and choose **Run workflow**.

The page appears at `https://makasz.github.io/plot-scout/`. After that it updates every Monday.

## Upkeep

- **Failed runs.** GitHub e-mails the owner. The page keeps its last good data, and says so once that is more than two weeks old.
- **Quiet repositories.** GitHub [turns off schedules](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) in public repositories after 60 days without activity. Turn it back on under **Actions → Publish**.
- **The source may move.** Poland's geodesy office calls its national register service [temporary](https://www.geoportal.gov.pl/pl/dane/rejestr-cen-nieruchomosci-rcn/), until the counties publish their own. A change would stop the runs, not corrupt the data.
- **Limits.** Pages allows a 1 GB site and about 100 GB of traffic a month, and [isn't meant](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) for running a commercial service.

## Terms of the data

Register data has been [free of charge](https://www.geoportal.gov.pl/pl/dane/rejestr-cen-nieruchomosci-rcn/) since February 2026, and the service itself declares no fees and no access constraints. No named licence was found. The page credits the source and says when it was read.

## Moving to a cloud provider

The [Dockerfile](../Dockerfile) runs the same refresh and writes the same files to `/site`:

```bash
docker build -t plot-scout .
docker run --rm -v "$PWD/site:/site" plot-scout
```

| On GitHub | Google Cloud | AWS | Azure |
|---|---|---|---|
| Actions schedule | Cloud Scheduler and a Cloud Run job | EventBridge and an ECS task | Container Apps job |
| Pages | Cloud Storage with a load balancer | S3 with CloudFront | Blob Storage static website |
| Release files | Versioned bucket | Versioned bucket | Blob versioning |

Keep `/site` between runs, because each run compares its result with what is already there. To put the valuation behind an API, wrap `estimate` from `valuation.py`. It has no dependencies.
