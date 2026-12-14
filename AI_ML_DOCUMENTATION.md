# AI & Machine Learning Documentation — FactoryMind

FactoryMind implements **six locally trained Scikit-learn pipelines** with zero external API keys or cloud AI dependencies.

## Datasets & Training Lifecycle

1. **Dataset Preparation (`backend/app/ml/data_generator.py`)**: Generates deterministic, domain-grounded manufacturing CSV datasets under `backend/data/`:
   - `machine_failure_dataset.csv` (1,500 rows)
   - `demand_forecast_dataset.csv` (1,200 rows)
   - `inventory_requirement_dataset.csv` (1,200 rows)
   - `defect_classification_dataset.csv` (1,500 rows)
   - `efficiency_oee_dataset.csv` (1,200 rows)
   - `sensor_anomaly_dataset.csv` (1,500 rows)
2. **Preprocessing & Pipelines (`backend/app/ml/pipelines.py`)**: Every model uses an explicit `sklearn.pipeline.Pipeline` with `StandardScaler` and deterministic `random_state=42`.
3. **Evaluation**: Models are evaluated on an unseen **20% held-out test split** (`train_test_split(..., test_size=0.2)`). Exact metrics are stored in `ml_model_records.validation_metrics` and returned alongside every prediction.
4. **Persistence (`backend/app/ml/registry.py`)**: Trained pipelines are serialized with `joblib` into `ml_artifacts/*.joblib`.

## Implemented Models

| Model Key | Algorithm | Task Type | Key Features |
| :--- | :--- | :--- | :--- |
| `machine_failure` | `RandomForestClassifier` | Binary Classification | Temp, vibration, pressure, RPM, power, operating hours, days since maintenance |
| `demand_forecast` | `GradientBoostingRegressor` | Regression | Month, day of week, promo, unit price, 7d/30d lags, backlog |
| `inventory_requirement` | `RandomForestRegressor` | Regression | Stock, production rate, material/unit, lead time, safety stock, supplier reliability |
| `defect_classification` | `RandomForestClassifier` | Multi-class (`none`, `dimensional`, `surface`, `structural`) | Temp, vibration, cycle time, thickness, operator experience, line speed |
| `efficiency_prediction` | `GradientBoostingRegressor` | Regression (OEE %) | Runtime, downtime, ideal cycle, units produced, defects, workers, health score |
| `anomaly_detection` | `IsolationForest` | Unsupervised Anomaly Detection | Temperature, vibration, pressure, RPM, power |

## Separation of Metrics vs Live Predictions

Inference responses explicitly distinguish:
- `validated_test_metrics`: Metrics measured during the held-out 20% test evaluation at training time.
- `prediction`: The live inference output for the submitted input vector (`prediction_source: "local_sklearn_inference"`).
