# Credit Decisioning System

A production-style credit decisioning app. A customer applies for a cash loan, a LightGBM model estimates the probability of default (PD), and the application is approved, rejected or sent to an analyst queue. Every decision comes with its reasons.

**Stack:** Django · FastAPI · LightGBM · PostgreSQL · Docker Compose

## What it does

- **Customers** sign up, apply for a loan and see their applications. A rejected applicant sees the main factors behind the decision.
- **The decision funnel** runs a knock-out rule, scores the application with the model and maps the PD to one of three bands: auto approve, manual review, auto reject.
- **Analysts** work a review queue: take an application (one at a time, locked against double-taking), approve or reject it with a reason, or release it back to the queue.
- **Explanations:** every scored application stores its top SHAP factors, shown to the analyst in both directions and to the customer after a rejection.



## Architecture

```mermaid
flowchart LR
    U[Browser] --> W["web<br/>Django + gunicorn"]
    W -->|POST /score| M["model_service<br/>FastAPI"]
    W --> DB[(PostgreSQL)]
    T["ml/<br/>offline training"] -->|joblib artifact| M
```

- **`web`** is the business app: accounts, applications, statuses, analyst queue.
- **`model_service`** only scores: it takes an application, returns PD, model version and SHAP reasons.
- **`ml/`** prepares data, trains and evaluates the model offline. Training and serving share one feature module (`ml/features.py`), so features are computed identically in both places.

## The model

- **Data:** [Home Credit Default Risk](https://www.kaggle.com/c/home-credit-default-risk), main application table, cash loans only (278k applications, 8% defaults).
- **Features:** 13 form fields (income, loan amount, term, age, employment, three external credit scores and others) plus 5 derived ratios such as installment to income. Gender and marital status were excluded on purpose. Feature selection is documented in `notebooks/`.
- **Model:** LightGBM in a scikit-learn pipeline (features + model in one artifact), 60/20/20 stratified split, early stopping on the validation set.

| Metric (test set) | Value |
|---|---|
| AUC | 0.759 |
| Gini | 0.518 |
| KS | 0.387 |
| Mean PD vs observed default rate | 8.33% vs 8.35% |

The calibration curve sits on the diagonal, so the PD is used as a probability without recalibration.

![Calibration curve](docs/calibration_v2.png)

## Decision thresholds come from money, not from AUC

A loan pays off when the expected profit beats the expected loss:

```
break-even PD = profit / (profit + LGD × EAD)
```

With an assumed 8% net margin, LGD of 70% and EAD equal to the loan amount, the break-even PD is **10.3%**. The profit curve on real test outcomes peaks at a threshold of **0.10**, which confirms both the formula and the calibration.

The manual review band is centred on the break-even PD and sized by analyst capacity: it holds the 10% of applications closest to it (PD 0.087–0.118).

| Band | Share of applications | Observed default rate |
|---|---|---|
| Auto approve (PD < 0.087) | 69% | 4.1% |
| Manual review | 10% | 10.4% |
| Auto reject (PD > 0.118) | 21% | 21.3% |

![Profit curve](docs/profit_curve_v2.png)

Before scoring, one knock-out rule applies: the loan must be repaid before the applicant turns 70. A rule-based rejection never reaches the model.

## Application statuses

```mermaid
stateDiagram-v2
    [*] --> NOT_SCORED
    NOT_SCORED --> AUTO_APPROVED
    NOT_SCORED --> AUTO_REJECTED
    NOT_SCORED --> MANUAL_REVIEW
    MANUAL_REVIEW --> IN_REVIEW: analyst takes
    IN_REVIEW --> MANUAL_REVIEW: analyst releases
    IN_REVIEW --> APPROVED
    IN_REVIEW --> REJECTED
```

Any other transition is blocked in the model (`transition_to`). An application stays `NOT_SCORED` when the model service is down, so nothing is lost.

## Design decisions

- **Business logic lives in a service layer** (`services.py`), not in views. Views only handle HTTP.
- **Taking an application locks its row** (`select_for_update` in a transaction), so two analysts cannot take the same one.
- **SHAP without the `shap` library:** LightGBM computes TreeSHAP itself (`pred_contrib=True`), so the service image stays light.
- **Reasons are stored with the application,** so an old decision keeps the explanation of the model that made it.
- **The scoring API returns raw reasons;** Django turns them into readable labels and decides who sees what. The three external credit scores collapse into one reason.
- **A customer opening someone else's application gets 404, not 403,** so the app does not reveal which applications exist.

## Limitations

- **Selection bias:** the data only contains applicants the lender approved in the past, so some segments look safer than they would in the full population.
- **External scores dominate:** the three bureau-style scores are the strongest signals and often the top reasons. Without credit bureau data the model would be noticeably weaker.
- **LGD and margin are assumptions,** not estimated from data. They are constants in `ml/thresholds.py` and easy to change.
- **Amounts have no currency;** the source data does not specify it.

## Run it

Requires Docker. The trained model is included in the repo, so no data download is needed.

```bash
cp .env.example .env          # then set your own DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

- App: http://localhost:8080
- Admin: http://localhost:8080/admin
- Scoring API docs: http://localhost:8000/docs

Create an admin account, then add analysts in the admin by putting users in the **Analysts** group (created by a migration). Customers sign up in the app.

```bash
docker compose exec web python manage.py createsuperuser
```

### Retrain the model (optional)

Download `application_train.csv` from Kaggle into `data/raw/`, then from the repo root:

```bash
python -m ml.prepare_data
python -m ml.train        # artifact + calibration plot
python -m ml.thresholds   # break-even PD, review band, profit curve
docker compose up --build # the model is copied into the image
```

## Project structure

```
credit-decisioning-system/
├── ml/               data preparation, features, training, evaluation, thresholds
├── model_service/    FastAPI scoring service with SHAP reasons
├── web/              Django project
│   ├── config/       settings and root URLs
│   └── applications/ applications, statuses, analyst queue, accounts
├── artifacts/        trained model
├── docs/             plots used in this README
├── notebooks/        exploratory data analysis and feature selection
└── docker-compose.yml
```

## Next steps

Audit log of every decision, automated tests, global feature importance, a REST API for external systems (DRF), a monitoring page for PD drift and rejection rates, more knock-out rules.
