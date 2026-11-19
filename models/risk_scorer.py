"""
Risk scorer para releases usando Regressão Logística.

A Regressão Logística é adequada para risk scoring porque:
- Produz probabilidades calibradas (não apenas 0 ou 1)
- É interpretável: os coeficientes mostram o impacto de cada feature
- Funciona bem com features de escalas diferentes após normalização
- Rápida para treinar e inferir em produção

A ideia é calcular, antes de cada release, qual é a probabilidade
de que ela cause incidentes em produção com base no histórico de builds,
taxa de cobertura, bugs abertos e resultados de testes.

Uso típico:
    scorer = RiskScorer()
    scorer.treinar(dataframe_releases_historicas)
    score = scorer.calcular_score(nova_release)
"""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, classification_report
from typing import Optional


class RiskScorer:
    """
    Calcula o risk score de uma release usando Regressão Logística.

    Features para o risk scoring:
    - test_pass_rate: taxa de aprovação dos testes (0-100)
    - coverage_percent: cobertura de código (0-100)
    - open_bugs_count: total de bugs abertos
    - critical_bugs_count: bugs críticos abertos
    - failed_builds_last_7d: builds com falha nos últimos 7 dias
    - avg_build_duration_delta: variação na duração do build (desvio do histórico)
    - dias_desde_ultimo_incidente: dias desde o último incidente em produção
    """

    MODEL_VERSION = "1.0.0"

    FEATURES = [
        "test_pass_rate",
        "coverage_percent",
        "open_bugs_count",
        "critical_bugs_count",
        "failed_builds_last_7d",
        "avg_build_duration_delta",
        "dias_desde_ultimo_incidente",
    ]

    def __init__(self, semente_aleatoria: int = 42):
        self.semente_aleatoria = semente_aleatoria

        # Regressão Logística com regularização L2 para evitar overfitting
        self.modelo = LogisticRegression(
            C=1.0,                    # Inverso da força de regularização
            max_iter=1000,            # Iterações máximas para convergência
            class_weight="balanced",  # Compensa desbalanceamento de classes
            random_state=semente_aleatoria,
        )

        self.scaler = StandardScaler()
        self._treinado = False

    def _preparar_features(self, df: pd.DataFrame) -> np.ndarray:
        """
        Prepara as features para o modelo, preenchendo valores ausentes.

        Valores padrão conservadores para features ausentes:
        - test_pass_rate: 100 (assume que todos passaram se não informado)
        - coverage_percent: 0 (conservador: assume cobertura zero)
        - counts: 0 (sem bugs/builds conhecidos)
        - dias_desde_ultimo_incidente: 30 (neutro)
        """
        df = df.copy()

        valores_padrao = {
            "test_pass_rate": 100.0,
            "coverage_percent": 0.0,
            "open_bugs_count": 0,
            "critical_bugs_count": 0,
            "failed_builds_last_7d": 0,
            "avg_build_duration_delta": 0.0,
            "dias_desde_ultimo_incidente": 30,
        }

        for feature, padrao in valores_padrao.items():
            if feature not in df.columns:
                df[feature] = padrao
            else:
                df[feature] = df[feature].fillna(padrao)

        return df[self.FEATURES].values

    def treinar(self, df: pd.DataFrame, imprimir_relatorio: bool = True) -> "RiskScorer":
        """
        Treina o modelo de risk scoring com histórico de releases.

        Args:
            df: DataFrame com features + coluna 'teve_incidente' (bool/int):
                1 se a release causou incidente em produção, 0 caso contrário.
            imprimir_relatorio: Se True, imprime AUC-ROC e relatório de classificação.

        Returns:
            self
        """
        if "teve_incidente" not in df.columns:
            raise ValueError("DataFrame deve conter a coluna 'teve_incidente' (0 ou 1).")

        y = df["teve_incidente"].astype(int)
        X_raw = self._preparar_features(df)
        X = self.scaler.fit_transform(X_raw)

        X_treino, X_val, y_treino, y_val = train_test_split(
            X, y, test_size=0.2, random_state=self.semente_aleatoria, stratify=y
        )

        self.modelo.fit(X_treino, y_treino)
        self._treinado = True

        if imprimir_relatorio:
            y_prob = self.modelo.predict_proba(X_val)[:, 1]
            y_pred = self.modelo.predict(X_val)
            auc = roc_auc_score(y_val, y_prob)
            print(f"[RiskScorer] AUC-ROC: {auc:.3f}")
            print("[RiskScorer] Relatório de classificação (validação):")
            print(classification_report(
                y_val, y_pred,
                target_names=["sem incidente", "com incidente"],
                labels=[0, 1],
                zero_division=0,
            ))

        return self

    def calcular_score(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcula o risk score para uma ou mais releases.

        Args:
            df: DataFrame com as features da(s) release(s) a avaliar.

        Returns:
            DataFrame original com colunas adicionadas:
            - risk_score (float): Probabilidade de incidente (0.0 a 1.0)
            - risk_label (str): Classificação: low/medium/high/critical
        """
        if not self._treinado:
            raise RuntimeError("Modelo não treinado. Execute treinar() primeiro.")

        X_raw = self._preparar_features(df)
        X = self.scaler.transform(X_raw)

        # Probabilidade da classe positiva (incidente em produção)
        scores = self.modelo.predict_proba(X)[:, 1]

        resultado = df.copy()
        resultado["risk_score"] = scores
        resultado["risk_label"] = pd.cut(
            scores,
            bins=[0, 0.3, 0.6, 0.85, 1.0],
            labels=["low", "medium", "high", "critical"],
        )

        return resultado

    def coeficientes(self) -> pd.Series:
        """
        Retorna os coeficientes do modelo ordenados por impacto absoluto.

        Coeficientes positivos aumentam o risk score;
        coeficientes negativos reduzem o risk score.

        Returns:
            Series com o nome de cada feature e seu coeficiente absoluto, ordenada decrescente.
        """
        if not self._treinado:
            raise RuntimeError("Modelo não treinado.")

        coefs = pd.Series(self.modelo.coef_[0], index=self.FEATURES)
        return coefs.abs().sort_values(ascending=False)

    def salvar(self, caminho: Optional[str] = None) -> str:
        """Persiste o modelo treinado em disco."""
        if not self._treinado:
            raise RuntimeError("Modelo não treinado.")

        if caminho is None:
            os.makedirs("models/saved", exist_ok=True)
            caminho = "models/saved/risk_scorer.joblib"

        joblib.dump({
            "modelo": self.modelo,
            "scaler": self.scaler,
            "version": self.MODEL_VERSION,
        }, caminho)
        print(f"[RiskScorer] Modelo salvo em: {caminho}")
        return caminho

    @classmethod
    def carregar(cls, caminho: str = "models/saved/risk_scorer.joblib") -> "RiskScorer":
        """Carrega um modelo previamente salvo do disco."""
        dados = joblib.load(caminho)
        instancia = cls()
        instancia.modelo = dados["modelo"]
        instancia.scaler = dados["scaler"]
        instancia._treinado = True
        print(f"[RiskScorer] Modelo carregado de: {caminho}")
        return instancia
