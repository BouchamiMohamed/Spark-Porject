# SmartCity Spark

**Analyse des réclamations urbaines et prédiction des délais de résolution avec Apache Spark.**

A student big data project that analyzes NYC 311 service requests, maps complaint hotspots, and predicts administrative closure duration. Includes resumable public-data ingestion, Spark SQL analytics, partitioned Parquet storage, MLlib training and batch scoring, format benchmarks, and a Streamlit dashboard.

**This workspace is already set up:** demo and 50,000-row real-data runs are completed. Start the dashboard with `./run.ps1 dashboard`. See [initial measured results](docs/INITIAL_RESULTS.md) for model performance and limitations. The real-data sample is a validation run; extend the date coverage and size for the final big data experiment.

## Quick start

Use Python 3.11 or 3.12 and Java 17. Set `JAVA_HOME` to your JDK directory and put its `bin` folder on `PATH`. Spark itself is installed through pip; no separate Spark download is needed. The project pins Spark 4.0.3, which includes the [Windows/Python worker fix](https://issues.apache.org/jira/browse/SPARK-53759).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m smartcity.data demo
python -m smartcity.pipeline
python -m streamlit run app.py
```

Visit http://localhost:8501. Demo data is seeded, synthetic, and labeled in the dashboard. It demonstrates the software; it does not establish findings about New York. All paths below are relative to the project root. Windows users can also use `./run.ps1 demo`, `./run.ps1 dashboard`, or `./run.ps1 test` after setup.

`requirements-lock.txt` records exact package versions from the validated Windows/Python 3.12 environment. Use `python -m pip install -r requirements-lock.txt` to reproduce those package versions; Linux/Docker can use the portable version ranges in `requirements.txt`.

For native Windows, run `./setup-windows.ps1` first (or pass `-PythonPath C:\path\to\python.exe`). It creates the virtual environment, installs dependencies, and downloads portable Java 17 and the [GlobalMentor Java filesystem adapter](https://github.com/globalmentor/hadoop-bare-naked-local-fs) into `.tools/`. The runtime automatically uses that adapter in local Windows mode, allowing file operations without native Hadoop libraries. The adapter does not support symbolic links or Unix sticky-bit semantics; use it for this local project only. Docker and Linux use Spark's normal filesystem implementation. You may still see harmless missing-winutils startup warnings.

## Docker / Linux route

Install Docker with Linux containers, then:

```sh
docker compose build
docker compose run --rm smartcity python -m smartcity.data demo
docker compose run --rm smartcity python -m smartcity.pipeline
docker compose up
```

The dashboard is available at http://localhost:8501. `data/` and `outputs/` persist in local mounted folders. Use `docker compose run --rm smartcity python -m pytest -q` to run tests. A Docker build needs internet access to fetch dependencies.

## Real NYC data

Source: [NYC Open Data: 311 Service Requests from 2020 to Present](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9). The API retains the field name `complaint_type` although the portal now calls it “Problem”. No street addresses, names, or free text are downloaded.

```sh
python -m smartcity.data download --start 2024-01-01 --end 2025-01-01 --limit 3000000
```

The downloader prints its input directory, such as `data/raw/nyc-<hash>`. Substitute that directory below:

```sh
python -m smartcity.pipeline --input data/raw/nyc-<hash> --output outputs/nyc --cutoff 2024-10-01 --as-of 2025-01-01
```

The default downloader cap is only 100,000 rows, which may all fall before the training cutoff. Raise the cap enough to cover both periods or choose dates based on the downloaded range. The pipeline fails clearly if fewer than 50 training or 10 test examples remain. End dates are exclusive; closure timestamps at the as-of boundary are included. Request pages use stable `(created_date, unique_key)` ordering, retry transient failures, and resume saved pages. Optional `SOCRATA_APP_TOKEN` improves API rate limits. Each download has a source manifest. The API is live, so repeated fresh downloads can differ; keep the downloaded files for reproducibility. The manifest flags when the row cap was reached.

## Architecture

```mermaid
flowchart LR
  A[NYC API or seeded demo] --> B[CSV pages and manifest]
  B --> C[PySpark cleaning]
  C --> D[Parquet partitioned by year and month]
  C --> E[Spark SQL aggregates]
  C --> F[Chronological MLlib training]
  F --> G[Saved model and test predictions]
  E --> H[Streamlit dashboard]
  G --> H
```

Raw data stays in Spark. Only bounded aggregates and up to 1,000 prediction examples are collected for the dashboard; complete cleaned data and predictions remain in Parquet. The default uses two local Spark threads and four shuffle/output partitions. Scale with `--master` and `--partitions`; cluster deployments also need shared storage paths and worker dependencies. Local execution demonstrates Spark APIs but is not evidence of distributed cluster performance.

## Data quality and modeling

- Explicit input schema; timestamp parsing; deterministic deduplication by request key; missing categorical values become `UNKNOWN`.
- Missing keys and invalid creation dates are excluded. Negative durations remain visible as a quality issue but are excluded from modeling. Invalid or missing map coordinates do not remove a request from the other analyses.
- Requests created after the snapshot are excluded. Closures after the snapshot are hidden. No status or closure field is used as a predictor.
- Features: complaint type, agency, borough, creation hour, weekday, and month. Training-only string indexing and one-hot encoding handle unseen categories.
- Random forest predicts `log1p(hours)`; predictions are converted back to hours. There is no claim that this transformation is optimal.
- Training examples must be created **and closed** before the cutoff. Test examples must be created at or after the cutoff and closed by the as-of date. This avoids using future labels during training.
- Report MAE and RMSE in hours against a constant training-median baseline. The median is an MAE-oriented baseline. Hyperparameters are fixed; the test period is not used for tuning.
- Unresolved requests are censored. Metrics apply only to observed closed requests and may underrepresent long-running cases. Closure timestamps reflect agency administration, not proof of resolution or service quality. A future extension could model time-to-event with censoring.

## Commands

```sh
# Rerun explicitly (replaces generated output in that run directory)
python -m smartcity.pipeline --overwrite

# Batch scoring, using the same CSV columns as ingestion; closed_date may be empty
python -m smartcity.predict --input data/raw/demo --model outputs/demo/model --output outputs/scored

# Compare equivalent CSV/Parquet grouped scans
python -m smartcity.benchmark --input data/raw/demo

# Tests
python -m pytest -q
```

The benchmark records repeated timings after warm-up, alternates format order, checks matching aggregates, and clears Spark caches. OS disk caches remain warm; Parquet conversion time is excluded. Repeat on 100k, 1m, and larger real datasets under the same hardware settings. Report measured results; small inputs may favor CSV and no speedup is assumed.

## Output files

`outputs/<run>/` contains `cleaned.parquet/`, `model/`, `predictions.parquet/`, `metrics.json`, `summary.json`, chart JSON files, and `run.json`. The completion marker is written last; only complete runs appear in the dashboard. Use separate output directories for demo and real runs. Generated data, environments, and models are ignored by Git.

## Academic deliverables

See [docs/REPORT.md](docs/REPORT.md) for the report structure and [docs/PRESENTATION.md](docs/PRESENTATION.md) for a slide outline. Populate findings from your real run and benchmark artifacts. Do not present synthetic demo metrics as experimental results on NYC data.
