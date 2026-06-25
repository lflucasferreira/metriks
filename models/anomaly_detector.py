"""
Detector de anomalias em métricas de execução de testes usando Isolation Forest.

O Isolation Forest é ideal para este caso porque:
- Funciona bem com dados de alta dimensionalidade (múltiplas métricas)
- Não requer dados rotulados (aprendizado não supervisionado)
- É eficiente computacionalmente para dados em streaming
- Detecta anomalias multivariadas (ex: duração alta + taxa de falha alta ao mesmo tempo)

Uso típico:
    detector = AnomalyDetector()
    detector.treinar(dataframe_com_historico)
    resultado = detector.detectar(novas_metricas)
"""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from typing import Optional


class AnomalyDetector:
    """
    Detecta anomalias em métricas de execução de testes usando Isolation Forest.

    Features analisadas:
    - total_tests: total de testes na execução
    - failed_tests: quantidade de testes que falharam
    - duration_seconds: duração total da execução
    - failure_rate: percentual de falha calculado
    - duration_per_test: duração média por teste
    """

    # Versão do modelo para controle de compatibilidade
    MODEL_VERSION = "1.0.0"

    # Features utilizadas no treino e inferência
    FEATURES = [
        "total_tests",
        "failed_tests",
        "duration_seconds",
        "failure_rate",
        "duration_per_test",
    ]

    def __init__(self, contaminacao: float = 0.05, semente_aleatoria: int = 42):
        """
        Inicializa o detector de anomalias.

        Args:
            contaminacao: Proporção esperada de anomalias nos dados (padrão 5%).
                          Ajuste com base no histórico real de anomalias.
            semente_aleatoria: Semente para reprodutibilidade dos resultados.
        """
        self.contaminacao = contaminacao
        self.semente_aleatoria = semente_aleatoria

        # Modelo Isolation Forest — isola anomalias por particionamento aleatório
        self.modelo = IsolationForest(
            contamination=contaminacao,
            random_state=semente_aleatoria,
            n_estimators=100,    # Número de árvores de isolamento
            max_samples="auto",  # Subamostras por árvore
        )

        # Normalizador para equalizar a escala das features
        self.scaler = StandardScaler()

        # Flag de controle: modelo só pode fazer previsões após treino
        self._treinado = False

    def _engenharia_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Cria features derivadas a partir dos dados brutos.

        Args:
            df: DataFrame com colunas brutas do banco de dados.

        Returns:
            DataFrame com features calculadas prontas para o modelo.
        """
        df = df.copy()

        # Taxa de falha: percentual de testes que falharam
        df["failure_rate"] = df["failed_tests"] / df["total_tests"].replace(0, 1)

        # Duração média por teste: detecta lentidão individual
        df["duration_per_test"] = df["duration_seconds"] / df["total_tests"].replace(0, 1)

        # Preenche valores ausentes com 0 (dados incompletos não devem travar o modelo)
        df[self.FEATURES] = df[self.FEATURES].fillna(0)

        return df[self.FEATURES]

    def treinar(self, df: pd.DataFrame) -> "AnomalyDetector":
        """
        Treina o Isolation Forest com o histórico de execuções.

        Args:
            df: DataFrame com pelo menos as colunas:
                total_tests, failed_tests, duration_seconds

        Returns:
            self (para encadeamento de métodos)
        """
        if len(df) < 50:
            print(f"[AnomalyDetector] Aviso: apenas {len(df)} amostras. "
                  "Recomendado no mínimo 50 para resultados confiáveis.")

        # Extrai e transforma as features
        X = self._engenharia_features(df)

        # Normaliza os dados (Isolation Forest é sensível à escala)
        X_normalizado = self.scaler.fit_transform(X)

        # Treina o modelo
        self.modelo.fit(X_normalizado)
        self._treinado = True

        print(f"[AnomalyDetector] Modelo treinado com {len(df)} amostras.")
        return self

    def detectar(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detecta anomalias em novas métricas de execução.

        Args:
            df: DataFrame com as mesmas colunas usadas no treino.

        Returns:
            DataFrame original com colunas adicionadas:
            - anomalia (bool): True se a execução é anômala
            - anomalia_score (float): Score de anomalia (-1 = muito anômalo, 1 = normal)
        """
        if not self._treinado:
            raise RuntimeError("Modelo não treinado. Execute treinar() primeiro.")

        X = self._engenharia_features(df)
        X_normalizado = self.scaler.transform(X)

        # predict retorna: 1 (normal) ou -1 (anomalia)
        predicoes = self.modelo.predict(X_normalizado)

        # score_samples retorna scores: quanto mais negativo, mais anômalo
        scores = self.modelo.score_samples(X_normalizado)

        resultado = df.copy()
        resultado["anomalia"] = predicoes == -1
        resultado["anomalia_score"] = scores

        return resultado

    def salvar(self, caminho: Optional[str] = None) -> str:
        """
        Persiste o modelo treinado em disco para reutilização.

        Args:
            caminho: Caminho do arquivo. Padrão: models/saved/anomaly_detector.joblib

        Returns:
            Caminho onde o modelo foi salvo.
        """
        if not self._treinado:
            raise RuntimeError("Modelo não treinado. Não há nada para salvar.")

        if caminho is None:
            os.makedirs("models/saved", exist_ok=True)
            caminho = "models/saved/anomaly_detector.joblib"

        joblib.dump(
            {"modelo": self.modelo, "scaler": self.scaler, "version": self.MODEL_VERSION},
            caminho,
        )
        print(f"[AnomalyDetector] Modelo salvo em: {caminho}")
        return caminho

    @classmethod
    def carregar(cls, caminho: str = "models/saved/anomaly_detector.joblib") -> "AnomalyDetector":
        """
        Carrega um modelo previamente salvo do disco.

        Args:
            caminho: Caminho do arquivo .joblib salvo.

        Returns:
            Instância de AnomalyDetector com o modelo carregado.
        """
        dados = joblib.load(caminho)
        instancia = cls()
        instancia.modelo = dados["modelo"]
        instancia.scaler = dados["scaler"]
        instancia._treinado = True
        print(f"[AnomalyDetector] Modelo carregado de: {caminho} (versão {dados.get('version')})")
        return instancia
