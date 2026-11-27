from datetime import datetime, timedelta, timezone
import json
import math
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import AuthContext
from app.models.intelligence import Prediction
from app.models.inventory import Product
from app.models.transactions import Sale, SaleDetail
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.intelligence import DailyForecastPoint, PredictionOut
from app.services.notification_service import NotificationService


class DemandForecasterService:
    """Motor de predicción de demanda con promedio móvil y Scikit-learn."""

    def __init__(self, db: Session):
        self.db = db
        self.inv_repo = InventoryRepository(db)
        self.notifications = NotificationService(db)
        self.settings = get_settings()

    def predict_for_product(
        self, auth: AuthContext, product_id: int, persist: bool = True
    ) -> PredictionOut:
        product = self.inv_repo.get_product(auth.business_id, product_id)
        if not product:
            raise NotFoundError("Producto no encontrado.")
        return self._run_product_forecast(auth.business_id, product, persist=persist)

    def predict_all_active(
        self, auth: AuthContext, persist: bool = True
    ) -> List[PredictionOut]:
        products = self.inv_repo.list_products(auth.business_id, include_inactive=False)
        results = [
            self._run_product_forecast(auth.business_id, p, persist=persist)
            for p in products
        ]
        # Priorizar productos con menor días hasta agotamiento o mayor reposición sugerida
        results.sort(
            key=lambda r: (
                0 if r.sufficient_data else 1,
                r.days_until_stockout if r.days_until_stockout is not None else 9999.0,
                -r.suggested_reorder_qty,
            )
        )
        return results

    def _fetch_daily_sales_series(
        self, business_id: int, product_id: int
    ) -> Tuple[pd.DataFrame, int, bool]:
        rows = list(
            self.db.execute(
                select(Sale.sale_date, SaleDetail.quantity, Sale.is_synthetic)
                .join(SaleDetail, Sale.id == SaleDetail.sale_id)
                .where(
                    Sale.business_id == business_id,
                    SaleDetail.product_id == product_id,
                )
                .order_by(Sale.sale_date.asc())
            )
        )
        if not rows:
            return pd.DataFrame(columns=["date", "qty"]), 0, False

        uses_synthetic = any(bool(is_syn) for _, _, is_syn in rows)
        records = []
        for sale_dt, qty, _ in rows:
            if sale_dt.tzinfo is None:
                sale_dt = sale_dt.replace(tzinfo=timezone.utc)
            records.append({"date": sale_dt.date(), "qty": int(qty)})

        raw_df = pd.DataFrame(records)
        daily = raw_df.groupby("date", as_index=False)["qty"].sum()
        min_date = daily["date"].min()
        max_date = max(daily["date"].max(), datetime.now(timezone.utc).date())
        full_dates = pd.date_range(start=min_date, end=max_date, freq="D").date
        full_df = pd.DataFrame({"date": full_dates}).merge(
            daily, on="date", how="left"
        )
        full_df["qty"] = full_df["qty"].fillna(0.0).astype(float)
        return full_df, len(rows), uses_synthetic

    def _run_product_forecast(
        self, business_id: int, product: Product, persist: bool = True
    ) -> PredictionOut:
        df, tx_count, uses_synthetic = self._fetch_daily_sales_series(
            business_id, product.id
        )
        min_days = self.settings.MIN_DAYS_FOR_ML_FORECAST
        now = datetime.now(timezone.utc)

        if len(df) < min_days or tx_count < 3:
            explanation = (
                f"Datos insuficientes para estimar la demanda de '{product.name}' "
                f"(se requieren al menos {min_days} días de historial y 3 ventas registradas; "
                f"actualmente hay {len(df)} día(s) y {tx_count} venta(s))."
            )
            out = PredictionOut(
                product_id=product.id,
                product_name=product.name,
                current_stock=product.stock_quantity,
                min_stock=product.min_stock,
                model_used="insufficient_data",
                predicted_demand_7d=0.0,
                days_until_stockout=None,
                suggested_reorder_qty=max(0, product.min_stock - product.stock_quantity),
                trend="stable",
                confidence_level="insufficient_data",
                explanation=explanation,
                daily_forecast=[],
                uses_synthetic_data=uses_synthetic,
                sufficient_data=False,
                generated_at=now,
            )
            if persist:
                self._save_prediction(business_id, out)
            return out

        series = df["qty"].to_numpy(dtype=float)
        dates = pd.to_datetime(df["date"])

        # 1) Baseline: Promedio móvil de 7 días
        baseline_preds_hist = self._moving_average_backtest(series, window=7)
        split_idx = max(7, int(len(series) * 0.75))
        y_val = series[split_idx:]
        base_val = baseline_preds_hist[split_idx:]
        baseline_mae = (
            float(mean_absolute_error(y_val, base_val)) if len(y_val) > 0 else 0.0
        )
        baseline_rmse = (
            float(root_mean_squared_error(y_val, base_val)) if len(y_val) > 0 else 0.0
        )

        # 2) Modelo Scikit-learn cuando hay >= 14 días de historial
        model_used = "moving_average_7d"
        model_mae = baseline_mae
        model_rmse = baseline_rmse
        future_daily = self._forecast_moving_average(series, horizon=7, window=7)

        if len(series) >= 14:
            ml_result = self._fit_and_eval_sklearn(series, dates, split_idx)
            if ml_result is not None:
                ml_name, ml_mae, ml_rmse, ml_future = ml_result
                # Usar modelo ML si mejora o iguala al baseline con margen razonable
                if ml_mae <= baseline_mae * 1.15:
                    model_used = ml_name
                    model_mae = ml_mae
                    model_rmse = ml_rmse
                    future_daily = ml_future

        future_daily = [max(0.0, round(float(v), 2)) for v in future_daily]
        predicted_7d = round(sum(future_daily), 2)
        avg_daily_pred = predicted_7d / 7.0 if predicted_7d > 0 else 0.0

        # Tendencia comparando últimos 7 días vs 7 días previos
        recent_mean = float(np.mean(series[-7:]))
        prev_slice = series[-14:-7] if len(series) >= 14 else series[:-7]
        prev_mean = float(np.mean(prev_slice)) if len(prev_slice) > 0 else recent_mean
        if prev_mean > 0:
            pct_change = (recent_mean - prev_mean) / prev_mean
        else:
            pct_change = 1.0 if recent_mean > 0 else 0.0

        if pct_change >= 0.12:
            trend = "up"
        elif pct_change <= -0.12:
            trend = "down"
        else:
            trend = "stable"

        days_until_stockout: Optional[float] = None
        if avg_daily_pred > 0.05:
            days_until_stockout = round(
                max(0.0, product.stock_quantity / avg_daily_pred), 1
            )

        # Sugerencia: cubrir demanda estimada de 7 días + stock mínimo de seguridad
        target_stock = math.ceil(predicted_7d + product.min_stock)
        suggested_reorder = max(0, target_stock - max(0, product.stock_quantity))

        # Nivel de confianza basado en cantidad de datos y error relativo
        mean_demand = max(0.5, float(np.mean(series)))
        rel_error = model_mae / mean_demand
        if len(series) >= 21 and rel_error <= 0.45:
            confidence = "high"
        elif len(series) >= 10 and rel_error <= 0.85:
            confidence = "medium"
        else:
            confidence = "low"

        trend_text = {
            "up": "en aumento",
            "down": "a la baja",
            "stable": "estable",
        }[trend]
        synthetic_note = (
            " (Nota: el cálculo incluye registros de demostración sintéticos)."
            if uses_synthetic
            else ""
        )
        if suggested_reorder > 0:
            stockout_msg = (
                f"El stock actual ({product.stock_quantity} u.) cubriría aproximadamente {days_until_stockout} días. "
                if days_until_stockout is not None
                else ""
            )
            explanation = (
                f"Se estima una demanda aproximada de {predicted_7d:.1f} {product.unit}(s) en los próximos 7 días "
                f"con tendencia {trend_text}. {stockout_msg}"
                f"Se sugiere reponer {suggested_reorder} {product.unit}(s) para cubrir los próximos 7 días más tu stock mínimo ({product.min_stock}). "
                f"Esta es una estimación estadística, no una certeza{synthetic_note}"
            )
        else:
            explanation = (
                f"Demanda estimada de {predicted_7d:.1f} {product.unit}(s) para los próximos 7 días (tendencia {trend_text}). "
                f"Tu stock actual ({product.stock_quantity} u.) es suficiente por ahora{synthetic_note}"
            )

        start_future = datetime.now(timezone.utc).date() + timedelta(days=1)
        daily_points = [
            DailyForecastPoint(
                date=(start_future + timedelta(days=i)).strftime("%Y-%m-%d"),
                predicted_quantity=val,
                is_estimate=True,
            )
            for i, val in enumerate(future_daily)
        ]

        out = PredictionOut(
            product_id=product.id,
            product_name=product.name,
            current_stock=product.stock_quantity,
            min_stock=product.min_stock,
            model_used=model_used,
            baseline_mae=round(baseline_mae, 3),
            baseline_rmse=round(baseline_rmse, 3),
            model_mae=round(model_mae, 3),
            model_rmse=round(model_rmse, 3),
            predicted_demand_7d=predicted_7d,
            days_until_stockout=days_until_stockout,
            suggested_reorder_qty=suggested_reorder,
            trend=trend,
            confidence_level=confidence,
            explanation=explanation,
            daily_forecast=daily_points,
            uses_synthetic_data=uses_synthetic,
            sufficient_data=True,
            generated_at=now,
        )

        if persist:
            self._save_prediction(business_id, out)
            if suggested_reorder > 0 and (
                days_until_stockout is not None and days_until_stockout <= 7.0
            ):
                self.notifications.create_reorder_alert(
                    business_id=business_id,
                    product=product,
                    suggested_qty=suggested_reorder,
                    days_until_stockout=days_until_stockout,
                )
            self.db.commit()

        return out

    def _save_prediction(self, business_id: int, out: PredictionOut) -> None:
        pred = Prediction(
            business_id=business_id,
            product_id=out.product_id,
            model_used=out.model_used,
            baseline_mae=out.baseline_mae,
            baseline_rmse=out.baseline_rmse,
            model_mae=out.model_mae,
            model_rmse=out.model_rmse,
            predicted_demand_7d=out.predicted_demand_7d,
            current_stock=out.current_stock,
            days_until_stockout=out.days_until_stockout,
            suggested_reorder_qty=out.suggested_reorder_qty,
            trend=out.trend,
            confidence_level=out.confidence_level,
            explanation=out.explanation,
            daily_forecast_json=json.dumps(
                [p.model_dump() for p in out.daily_forecast]
            ),
            uses_synthetic_data=out.uses_synthetic_data,
            generated_at=out.generated_at,
        )
        self.db.add(pred)
        self.db.flush()
        out.id = pred.id

    @staticmethod
    def _moving_average_backtest(series: np.ndarray, window: int = 7) -> np.ndarray:
        preds = np.zeros_like(series, dtype=float)
        for i in range(len(series)):
            start = max(0, i - window)
            if i == 0:
                preds[i] = series[0]
            else:
                preds[i] = float(np.mean(series[start:i]))
        return preds

    @staticmethod
    def _forecast_moving_average(
        series: np.ndarray, horizon: int = 7, window: int = 7
    ) -> List[float]:
        avg = float(np.mean(series[-window:]))
        return [avg for _ in range(horizon)]

    @staticmethod
    def _build_features_row(
        idx: int, dt: pd.Timestamp, history: List[float]
    ) -> List[float]:
        dow = dt.day_of_week
        lag1 = history[idx - 1] if idx >= 1 else 0.0
        lag7 = history[idx - 7] if idx >= 7 else lag1
        roll7 = float(np.mean(history[max(0, idx - 7) : idx])) if idx > 0 else 0.0
        return [
            float(idx),
            math.sin(2 * math.pi * dow / 7.0),
            math.cos(2 * math.pi * dow / 7.0),
            1.0 if dow >= 5 else 0.0,
            lag1,
            lag7,
            roll7,
        ]

    def _fit_and_eval_sklearn(
        self, series: np.ndarray, dates: pd.Series, split_idx: int
    ) -> Optional[Tuple[str, float, float, List[float]]]:
        start_idx = 7
        if split_idx <= start_idx + 2 or len(series) <= split_idx:
            return None

        history_list = series.tolist()
        X, y = [], []
        for i in range(start_idx, len(series)):
            X.append(self._build_features_row(i, dates.iloc[i], history_list))
            y.append(series[i])

        X_arr = np.array(X, dtype=float)
        y_arr = np.array(y, dtype=float)
        train_cutoff = split_idx - start_idx
        X_train, y_train = X_arr[:train_cutoff], y_arr[:train_cutoff]
        X_val, y_val = X_arr[train_cutoff:], y_arr[train_cutoff:]

        if len(X_train) < 3 or len(X_val) < 1:
            return None

        candidates = [
            ("sklearn_ridge", Ridge(alpha=1.0)),
            (
                "sklearn_gradient_boosting",
                GradientBoostingRegressor(
                    n_estimators=40, max_depth=2, random_state=42
                ),
            ),
        ]

        best_name = None
        best_model = None
        best_mae = float("inf")
        best_rmse = float("inf")

        for name, model in candidates:
            model.fit(X_train, y_train)
            preds = np.clip(model.predict(X_val), 0.0, None)
            mae = float(mean_absolute_error(y_val, preds))
            rmse = float(root_mean_squared_error(y_val, preds))
            if mae < best_mae:
                best_mae = mae
                best_rmse = rmse
                best_name = name
                best_model = model

        if best_model is None or best_name is None:
            return None

        # Reentrenar con toda la serie disponible para proyectar los próximos 7 días
        best_model.fit(X_arr, y_arr)
        extended = list(history_list)
        last_dt = dates.iloc[-1]
        future_preds: List[float] = []
        for step in range(1, 8):
            idx = len(extended)
            next_dt = last_dt + timedelta(days=step)
            feat = np.array(
                [self._build_features_row(idx, next_dt, extended)], dtype=float
            )
            pred_val = max(0.0, float(best_model.predict(feat)[0]))
            future_preds.append(pred_val)
            extended.append(pred_val)

        return best_name, best_mae, best_rmse, future_preds
