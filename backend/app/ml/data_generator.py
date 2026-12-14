"""Deterministic synthetic manufacturing dataset generator for local ML training."""

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd


def generate_manufacturing_datasets(data_dir: str, seed: int = 42) -> Dict[str, Path]:
    """Generate and persist realistic manufacturing CSV datasets for all 6 ML pipelines."""
    out = Path(data_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    # 1. Machine Failure Dataset (1,500 samples)
    n = 1500
    temp = rng.normal(72.0, 9.5, n).clip(45, 115)
    vib = rng.gamma(2.8, 1.1, n).clip(0.4, 12.0)
    press = rng.normal(6.5, 1.3, n).clip(2.0, 12.5)
    rpm = rng.normal(1480, 180, n).clip(800, 2200)
    power = rng.normal(18.5, 4.0, n).clip(6.0, 38.0)
    op_hrs = rng.uniform(200, 9500, n)
    days_maint = rng.uniform(1, 140, n)

    failure_logit = (
        0.11 * (temp - 78.0)
        + 0.72 * (vib - 4.2)
        + 0.45 * np.abs(press - 6.5)
        + 0.00035 * (op_hrs - 4500)
        + 0.025 * (days_maint - 50)
        + rng.normal(0, 0.55, n)
    )
    failure_prob = 1.0 / (1.0 + np.exp(-failure_logit))
    failed = (failure_prob > 0.55).astype(int)

    df_failure = pd.DataFrame(
        {
            "temperature_c": np.round(temp, 2),
            "vibration_mm_s": np.round(vib, 2),
            "pressure_bar": np.round(press, 2),
            "rpm": np.round(rpm, 1),
            "power_kw": np.round(power, 2),
            "operating_hours": np.round(op_hrs, 1),
            "days_since_maintenance": np.round(days_maint, 1),
            "failure_label": failed,
        }
    )
    p_failure = out / "machine_failure_dataset.csv"
    df_failure.to_csv(p_failure, index=False)

    # 2. Production Demand Forecasting Dataset (1,200 samples)
    m = 1200
    month = rng.integers(1, 13, m)
    dow = rng.integers(0, 7, m)
    promo = rng.binomial(1, 0.25, m)
    price = rng.uniform(80, 220, m)
    lag_7d = rng.normal(420, 85, m).clip(120, 900)
    lag_30d = rng.normal(405, 65, m).clip(150, 800)
    backlog = rng.uniform(50, 450, m)

    seasonal = 55.0 * np.sin(2 * np.pi * month / 12.0)
    weekend_dip = np.where(dow >= 5, -45.0, 18.0)
    demand = (
        0.52 * lag_7d
        + 0.38 * lag_30d
        + 0.22 * backlog
        + 68.0 * promo
        - 0.42 * (price - 130.0)
        + seasonal
        + weekend_dip
        + rng.normal(0, 18.0, m)
    ).clip(80, 1400)

    df_demand = pd.DataFrame(
        {
            "month": month,
            "day_of_week": dow,
            "promo_active": promo,
            "unit_price": np.round(price, 2),
            "lag_7d_units": np.round(lag_7d, 1),
            "lag_30d_avg_units": np.round(lag_30d, 1),
            "backlog_units": np.round(backlog, 1),
            "demand_units": np.round(demand, 1),
        }
    )
    p_demand = out / "demand_forecast_dataset.csv"
    df_demand.to_csv(p_demand, index=False)

    # 3. Inventory Requirement Dataset (1,200 samples)
    inv_curr = rng.uniform(80, 2200, m)
    prod_rate = rng.uniform(120, 650, m)
    mat_per_unit = rng.uniform(0.5, 3.2, m)
    lead_days = rng.integers(2, 21, m)
    safety = rng.uniform(50, 350, m)
    rel = rng.uniform(75, 99.5, m)

    daily_consumption = prod_rate * mat_per_unit
    risk_buffer = (100.0 - rel) * 0.015 * daily_consumption * lead_days
    required_order = np.maximum(0.0, daily_consumption * lead_days + safety + risk_buffer - inv_curr + rng.normal(0, 22.0, m))

    df_inv = pd.DataFrame(
        {
            "current_stock": np.round(inv_curr, 1),
            "daily_production_rate": np.round(prod_rate, 1),
            "material_per_unit": np.round(mat_per_unit, 2),
            "lead_time_days": lead_days,
            "safety_stock": np.round(safety, 1),
            "supplier_reliability": np.round(rel, 1),
            "recommended_reorder_qty": np.round(required_order, 1),
        }
    )
    p_inv = out / "inventory_requirement_dataset.csv"
    df_inv.to_csv(p_inv, index=False)

    # 4. Product Defect Classification Dataset (1,500 samples)
    q_temp = rng.normal(73.0, 8.5, n).clip(50, 108)
    q_vib = rng.gamma(2.5, 1.0, n).clip(0.3, 11.0)
    cycle_s = rng.normal(140.0, 24.0, n).clip(70, 240)
    thick = rng.normal(4.2, 0.45, n).clip(2.8, 5.8)
    exp = rng.uniform(0.5, 15.0, n)
    speed = rng.uniform(65.0, 108.0, n)

    # Multi-class: none, dimensional, surface, structural
    defect_class = []
    for i in range(n):
        if q_vib[i] > 5.2 or abs(thick[i] - 4.2) > 0.72:
            defect_class.append("dimensional")
        elif q_temp[i] > 84.0 or speed[i] > 99.0:
            defect_class.append("surface")
        elif cycle_s[i] < 105.0 and exp[i] < 3.0:
            defect_class.append("structural")
        else:
            defect_class.append("none")

    df_defect = pd.DataFrame(
        {
            "temperature_c": np.round(q_temp, 2),
            "vibration_mm_s": np.round(q_vib, 2),
            "cycle_time_sec": np.round(cycle_s, 1),
            "material_thickness_mm": np.round(thick, 2),
            "operator_experience_yrs": np.round(exp, 1),
            "line_speed_pct": np.round(speed, 1),
            "defect_class": defect_class,
        }
    )
    p_defect = out / "defect_classification_dataset.csv"
    df_defect.to_csv(p_defect, index=False)

    # 5. Production Efficiency (OEE) Dataset (1,200 samples)
    planned_min = rng.choice([420.0, 480.0, 600.0, 720.0], size=m)
    down_min = rng.uniform(0.0, 110.0, m).clip(0, planned_min * 0.45)
    ideal_cycle = rng.uniform(30.0, 75.0, m)
    avail = (planned_min - down_min) / planned_min
    health = rng.uniform(55.0, 99.5, m)
    workers = rng.integers(5, 22, m)
    perf_factor = (0.72 + 0.0022 * health + 0.003 * workers + rng.normal(0, 0.03, m)).clip(0.55, 1.0)
    run_min = planned_min - down_min
    units_prod = np.maximum(1, np.round((run_min * 60.0 / ideal_cycle) * perf_factor)).astype(int)
    defect_rate = (0.08 - 0.0006 * health + rng.uniform(0.0, 0.02, m)).clip(0.002, 0.14)
    defective = np.round(units_prod * defect_rate).astype(int)
    qual = (units_prod - defective) / np.maximum(units_prod, 1)
    oee_pct = (avail * perf_factor * qual * 100.0).clip(35.0, 99.5)

    df_eff = pd.DataFrame(
        {
            "planned_runtime_min": planned_min,
            "downtime_min": np.round(down_min, 1),
            "ideal_cycle_sec": np.round(ideal_cycle, 1),
            "units_produced": units_prod,
            "defective_units": defective,
            "shift_workers": workers,
            "machine_health_score": np.round(health, 1),
            "oee_pct": np.round(oee_pct, 2),
        }
    )
    p_eff = out / "efficiency_oee_dataset.csv"
    df_eff.to_csv(p_eff, index=False)

    # 6. Machine Sensor Anomaly Dataset (1,400 normal + 100 anomalous)
    n_norm = 1400
    n_anom = 100
    norm_df = pd.DataFrame(
        {
            "temperature_c": np.round(rng.normal(70.0, 4.2, n_norm), 2),
            "vibration_mm_s": np.round(rng.normal(2.4, 0.55, n_norm).clip(0.3, 4.8), 2),
            "pressure_bar": np.round(rng.normal(6.3, 0.45, n_norm), 2),
            "rpm": np.round(rng.normal(1500, 65, n_norm), 1),
            "power_kw": np.round(rng.normal(17.5, 1.8, n_norm), 2),
            "is_injected_anomaly": 0,
        }
    )
    anom_df = pd.DataFrame(
        {
            "temperature_c": np.round(rng.uniform(93.0, 118.0, n_anom), 2),
            "vibration_mm_s": np.round(rng.uniform(6.8, 12.5, n_anom), 2),
            "pressure_bar": np.round(rng.choice([2.1, 11.4], n_anom) + rng.normal(0, 0.4, n_anom), 2),
            "rpm": np.round(rng.choice([750, 2250], n_anom) + rng.normal(0, 45, n_anom), 1),
            "power_kw": np.round(rng.uniform(29.0, 41.0, n_anom), 2),
            "is_injected_anomaly": 1,
        }
    )
    df_anom = pd.concat([norm_df, anom_df], ignore_index=True).sample(frac=1.0, random_state=seed)
    p_anom = out / "sensor_anomaly_dataset.csv"
    df_anom.to_csv(p_anom, index=False)

    return {
        "machine_failure": p_failure,
        "demand_forecast": p_demand,
        "inventory_requirement": p_inv,
        "defect_classification": p_defect,
        "efficiency_prediction": p_eff,
        "anomaly_detection": p_anom,
    }
