# The same job as .github/workflows/publish.yml, for any cloud that can run a container on a
# schedule. Mount the folder or bucket that your static host serves at /site.
FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src src
RUN pip install --no-cache-dir .
ENV PLOT_SCOUT_DB=/tmp/plot-scout.sqlite
CMD ["sh", "-c", "plot-scout refresh && plot-scout publish /site"]
