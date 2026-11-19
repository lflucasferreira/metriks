"""
Preditor de falhas em testes usando Random Forest.

O Random Forest é adequado para este caso porque:
- Lida bem com features mistas (numéricas e categóricas após encoding)
- Fornece importância das features para interpretabilidade
- Robusto contra overfitting com dados limitados
- Suporta predição de probabilidade (probabilidade de falha)

Uso típico:
    preditor = FailurePredictor()
    preditor.treinar(dataframe_historico)
    probabilidades = preditor.prever_probabilidade(novas_execucoes)
"""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from typing import Optional


class FailurePredictor:
    """
    Prediz a probabilidade de falha de uma execução de testes.

    Features usadas para predição:
    - tool: ferramenta (cypress, playwright, k6 — encodado)
    - environment: ambiente (staging, production — encodado)
    - total_tests: tamanho da suite
    - duration_seconds: duração esperada
    - hora_do_dia: hora em que a execução foi iniciada (padrão de horário)
    - dia_da_semana: dia da semana (0=segunda, 6=domingo)
    - falhas_ultimas_5: média de falhas nas últimas 5 execuções da mesma suite
    """

    MODEL_VERSION = "1.0.0"

    FEATURES_NUMERICAS = [
        "total_tests",
        "duration_seconds",
        "hora_do_dia",
        "dia_da_semana",
        "falhas_ultimas_5",
    ]

    FEATURES_CATEGORICAS = ["tool", "environment"]

    def __init__(self, semente_aleatoria: int = 42):
        self.semente_aleatoria = semente_aleatoria

        # Classificador Random Forest
        self.modelo = RandomForestClassifier(
            n_estimators=200,        # Número de árvores
            max_depth=10,            # Profundidade máxima para evitar overfitting
            min_samples_split=5,     # Mínimo de amostras para dividir um nó
            class_weight="balanced", # Compensa desbalanceamento (poucas falhas vs. muitos passes)
            random_state=semente_aleatoria,
        )

        self.scaler = StandardScaler()

        # Encoders para features categóricas
        self.encoders: dict[str, LabelEncoder] = {}

        self._treinado = False

    def _preparar_features(self, df: pd.DataFrame, treinando: bool = False) -> np.ndarray:
        """
        Prepara as features para o modelo: encoding categórico + normalização.

        Args:
            df: DataFrame com colunas brutas.
            treinando: Se True, ajusta os encoders; se False, apenas transforma.

        Returns:
            Array numpy com features prontas para o modelo.
        """
        df = df.copy()

        # Extrai features temporais da coluna de data (se disponível)
        if "executed_at" in df.columns:
            df["hora_do_dia"] = pd.to_datetime(df["executed_at"]).dt.hour
            df["dia_da_semana"] = pd.to_datetime(df["executed_at"]).dt.dayofweek
        else:
            df["hora_do_dia"] = 12  # Valor padrão se não houver data
            df["dia_da_semana"] = 0

        # Histórico de falhas (deve ser calculado antes de chamar este método)
        if "falhas_ultimas_5" not in df.columns:
            df["falhas_ultimas_5"] = 0.0

        # Encoding de features categóricas
        for feature in self.FEATURES_CATEGORICAS:
            if feature not in df.columns:
                df[feature] = "unknown"

            if treinando:
                # Cria e ajusta o encoder durante o treino
                encoder = LabelEncoder()
                df[feature] = encoder.fit_transform(df[feature].fillna("unknown"))
                self.encoders[feature] = encoder
            else:
                # Reutiliza encoder existente; mapeia valores desconhecidos para 0
                encoder = self.encoders.get(feature)
                if encoder:
                    df[feature] = df[feature].fillna("unknown").apply(
                        lambda x: encoder.transform([x])[0]
                        if x in encoder.classes_
                        else 0
                    )
                else:
                    df[feature] = 0

        # Preenche e normaliza features numéricas
        df[self.FEATURES_NUMERICAS] = df[self.FEATURES_NUMERICAS].fillna(0)

        todas_features = self.FEATURES_NUMERICAS + self.FEATURES_CATEGORICAS
        X = df[todas_features].values

        if treinando:
            return self.scaler.fit_transform(X)
        else:
            return self.scaler.transform(X)

    def treinar(self, df: pd.DataFrame, imprimir_relatorio: bool = True) -> "FailurePredictor":
        """
        Treina o Random Forest com o histórico de execuções rotuladas.

        Args:
            df: DataFrame com coluna 'result' como target (passed/failed/flaky).
                Mínimo recomendado: 100 amostras com pelo menos 20 falhas.
            imprimir_relatorio: Se True, imprime métricas de avaliação do treino.

        Returns:
            self (para encadeamento de métodos)
        """
        # Converte o resultado em binário: 1 = falha, 0 = passou
        y = (df["result"].isin(["failed", "flaky"])).astype(int)

        X = self._preparar_features(df, treinando=True)

        # Divide em treino e validação para avaliar o modelo
        X_treino, X_val, y_treino, y_val = train_test_split(
            X, y, test_size=0.2, random_state=self.semente_aleatoria, stratify=y
        )

        self.modelo.fit(X_treino, y_treino)
        self._treinado = True

        if imprimir_relatorio:
            y_pred = self.modelo.predict(X_val)
            print("[FailurePredictor] Relatório de classificação (validação):")
            print(classification_report(
                y_val, y_pred,
                target_names=["passou", "falhou"],
                labels=[0, 1],
                zero_division=0,
            ))

        return self

    def prever_probabilidade(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Prediz a probabilidade de falha para novas execuções.

        Args:
            df: DataFrame com as mesmas colunas do treino.

        Returns:
            DataFrame original com colunas adicionadas:
            - prob_falha (float): Probabilidade de falha (0.0 a 1.0)
            - risco (str): Categoria de risco: baixo/médio/alto/crítico
        """
        if not self._treinado:
            raise RuntimeError("Modelo não treinado. Execute treinar() primeiro.")

        X = self._preparar_features(df, treinando=False)

        # Probabilidade da classe positiva (falha)
        probabilidades = self.modelo.predict_proba(X)[:, 1]

        resultado = df.copy()
        resultado["prob_falha"] = probabilidades
        resultado["risco"] = pd.cut(
            probabilidades,
            bins=[0, 0.3, 0.6, 0.85, 1.0],
            labels=["baixo", "médio", "alto", "crítico"],
        )

        return resultado

    def importancia_features(self) -> pd.Series:
        """
        Retorna a importância de cada feature para as previsões do modelo.

        Returns:
            Series pandas com nome das features e suas importâncias, ordenada decrescente.
        """
        if not self._treinado:
            raise RuntimeError("Modelo não treinado.")

        features = self.FEATURES_NUMERICAS + self.FEATURES_CATEGORICAS
        importancias = pd.Series(self.modelo.feature_importances_, index=features)
        return importancias.sort_values(ascending=False)

    def salvar(self, caminho: Optional[str] = None) -> str:
        """Persiste o modelo treinado em disco."""
        if not self._treinado:
            raise RuntimeError("Modelo não treinado.")

        if caminho is None:
            os.makedirs("models/saved", exist_ok=True)
            caminho = "models/saved/failure_predictor.joblib"

        joblib.dump({
            "modelo": self.modelo,
            "scaler": self.scaler,
            "encoders": self.encoders,
            "version": self.MODEL_VERSION,
        }, caminho)
        print(f"[FailurePredictor] Modelo salvo em: {caminho}")
        return caminho

    @classmethod
    def carregar(cls, caminho: str = "models/saved/failure_predictor.joblib") -> "FailurePredictor":
        """Carrega um modelo previamente salvo do disco."""
        dados = joblib.load(caminho)
        instancia = cls()
        instancia.modelo = dados["modelo"]
        instancia.scaler = dados["scaler"]
        instancia.encoders = dados["encoders"]
        instancia._treinado = True
        print(f"[FailurePredictor] Modelo carregado de: {caminho}")
        return instancia
