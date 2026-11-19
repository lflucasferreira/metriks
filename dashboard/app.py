"""
Dashboard Streamlit — QA Metrics Intelligence.

Consome a API FastAPI para exibir métricas, predições de ML e releases.
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from api_client import (
    API_URL,
    APIError,
    builds_list,
    builds_summary,
    executions_list,
    executions_summary,
    health,
    modelos_status,
    predictions_list,
    releases_list,
)

st.set_page_config(
    page_title="QA Metrics Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

RISCO_CORES = {
    "low": "#22c55e",
    "medium": "#eab308",
    "high": "#f97316",
    "critical": "#ef4444",
    "baixo": "#22c55e",
    "médio": "#eab308",
    "medio": "#eab308",
    "alto": "#f97316",
    "crítico": "#ef4444",
    "critico": "#ef4444",
}


def _badge(label: str | None) -> str:
    if not label:
        return "—"
    cor = RISCO_CORES.get(label.lower(), "#64748b")
    return f'<span style="background:{cor};color:white;padding:2px 10px;border-radius:12px;font-size:0.85em;">{label}</span>'


@st.cache_data(ttl=30)
def carregar_visao_geral():
    return {
        "health": health(),
        "exec_summary": executions_summary(),
        "build_summary": builds_summary(),
        "modelos": modelos_status(),
    }


@st.cache_data(ttl=30)
def carregar_execucoes(limite: int):
    return executions_list(limite=limite)


@st.cache_data(ttl=30)
def carregar_builds(limite: int):
    return builds_list(limite=limite)


@st.cache_data(ttl=30)
def carregar_releases(limite: int):
    return releases_list(limite=limite)


@st.cache_data(ttl=30)
def carregar_predicoes(limite: int, prediction_type: str | None):
    params = {"limite": limite}
    if prediction_type and prediction_type != "todos":
        params["prediction_type"] = prediction_type
    return predictions_list(**params)


def render_visao_geral(dados: dict):
    exec_s = dados["exec_summary"]
    build_s = dados["build_summary"]
    modelos = dados["modelos"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Execuções", exec_s["total_executions"])
    c2.metric("Taxa de aprovação", f"{exec_s['avg_pass_rate']:.1f}%")
    c3.metric("Builds CI", build_s["total_builds"])
    c4.metric("Sucesso CI", f"{build_s['success_rate']:.1f}%")

    st.divider()

    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Resultado das execuções")
        if exec_s["total_executions"] > 0:
            fig = px.pie(
                names=["Passed", "Failed", "Flaky"],
                values=[exec_s["passed"], exec_s["failed"], exec_s["flaky"]],
                color_discrete_sequence=["#22c55e", "#ef4444", "#eab308"],
                hole=0.45,
            )
            fig.update_layout(margin=dict(t=20, b=20, l=20, r=20), height=320)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nenhuma execução ingerida ainda. Use `POST /ingest/cypress` ou `/ingest/metrics`.")

    with col_b:
        st.subheader("Status dos builds CI")
        if build_s["total_builds"] > 0:
            fig = px.bar(
                x=["Success", "Failed", "Canceled"],
                y=[build_s["success"], build_s["failed"], build_s["canceled"]],
                color=["Success", "Failed", "Canceled"],
                color_discrete_map={
                    "Success": "#22c55e",
                    "Failed": "#ef4444",
                    "Canceled": "#94a3b8",
                },
            )
            fig.update_layout(showlegend=False, margin=dict(t=20, b=20, l=20, r=20), height=320)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nenhum build CI ingerido. Configure o webhook GitLab em `POST /ingest/gitlab`.")

    st.subheader("Modelos de ML")
    cols = st.columns(3)
    for col, (nome, info) in zip(cols, modelos.items()):
        with col:
            disponivel = info["disponivel"]
            em_cache = info["em_cache"]
            st.markdown(f"**{nome.replace('_', ' ').title()}**")
            st.markdown("🟢 Disponível" if disponivel else "🔴 Não treinado")
            st.caption(f"Cache: {'ativo' if em_cache else 'inativo'}")

    try:
        preds = carregar_predicoes(limite=5, prediction_type="todos")
        if preds:
            st.subheader("Predições recentes")
            st.caption(f"{len(preds)} últimas em ml_predictions")
            for p in preds[:5]:
                res = p.get("result_payload") or {}
                st.markdown(
                    f"- **#{p['id']}** `{p['prediction_type']}` — "
                    f"{res.get('interpretacao', '—')[:120]}"
                )
    except APIError:
        pass


def render_execucoes(limite: int):
    dados = carregar_execucoes(limite)
    if not dados:
        st.info("Sem execuções no banco.")
        return

    df = pd.DataFrame(dados)
    df["executed_at"] = pd.to_datetime(df["executed_at"])

    c1, c2 = st.columns([2, 1])
    with c1:
        por_dia = (
            df.groupby(df["executed_at"].dt.date)
            .agg(execucoes=("id", "count"), pass_rate=("passed_tests", "sum"), total=("total_tests", "sum"))
            .reset_index()
        )
        por_dia["taxa"] = (por_dia["pass_rate"] / por_dia["total"].replace(0, 1) * 100).round(1)
        fig = px.line(por_dia, x="executed_at", y="taxa", markers=True, title="Taxa de aprovação por dia")
        fig.update_layout(yaxis_title="% aprovação", xaxis_title="Data", height=340)
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        por_tool = df["tool"].value_counts().reset_index()
        por_tool.columns = ["tool", "count"]
        fig = px.bar(por_tool, x="tool", y="count", title="Execuções por ferramenta", color="tool")
        fig.update_layout(showlegend=False, height=340)
        st.plotly_chart(fig, use_container_width=True)

    cols_show = [
        "id", "suite_name", "tool", "result", "total_tests", "failed_tests",
        "duration_seconds", "environment", "anomalia", "prob_falha", "risco_falha", "executed_at",
    ]
    cols_show = [c for c in cols_show if c in df.columns]
    st.dataframe(df[cols_show].sort_values("executed_at", ascending=False), use_container_width=True, hide_index=True)


def render_builds(limite: int):
    summary = builds_summary()
    dados = carregar_builds(limite)
    if not dados:
        st.info("Sem builds CI no banco.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Total", summary["total_builds"])
    c2.metric("Cobertura média", f"{summary['avg_coverage_percent'] or 0:.1f}%")
    c3.metric("Duração média (s)", f"{summary['avg_duration_seconds'] or 0:.0f}")

    df = pd.DataFrame(dados)
    if "coverage_percent" in df.columns and df["coverage_percent"].notna().any():
        fig = px.scatter(
            df, x="project_name", y="coverage_percent", color="status",
            size="duration_seconds", hover_data=["branch", "pipeline_id"],
            title="Cobertura por projeto",
            color_discrete_map={"success": "#22c55e", "failed": "#ef4444", "canceled": "#94a3b8"},
        )
        fig.update_layout(height=360)
        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(df.sort_values("created_at", ascending=False), use_container_width=True, hide_index=True)


def _normalizar_valor_risco(row: pd.Series) -> float | None:
    """Converte cada tipo de predição para escala 0–1 (quanto maior, pior)."""
    if pd.notna(row.get("risk_score")):
        return float(row["risk_score"])
    if pd.notna(row.get("prob_falha")):
        return float(row["prob_falha"])
    if pd.notna(row.get("anomalia_score")):
        # Score de anomalia: mais negativo = mais anômalo → invertemos para índice de risco
        return float(min(1.0, max(0.0, -row["anomalia_score"])))
    return None


def _grafico_evolucao_risco(df: pd.DataFrame):
    plot = df.sort_values("created_at").copy()
    plot["valor_risco"] = plot.apply(_normalizar_valor_risco, axis=1)
    plot = plot.dropna(subset=["valor_risco"])
    if plot.empty:
        return None

    fig = px.line(
        plot,
        x="created_at",
        y="valor_risco",
        color="tipo",
        markers=True,
        custom_data=["id", "risco", "interpretacao"],
        title="Evolução do índice de risco",
        labels={"valor_risco": "Índice de risco", "created_at": "Data", "tipo": "Tipo"},
        color_discrete_map={"anomaly": "#8b5cf6", "failure": "#f97316", "risk": "#ef4444"},
    )
    fig.update_traces(
        hovertemplate=(
            "Predição #%{customdata[0]}<br>"
            "Risco: %{y:.1%}<br>"
            "Classe: %{customdata[1]}<br>"
            "%{customdata[2]}<extra></extra>"
        )
    )
    for y0, y1, cor in [(0, 0.3, "green"), (0.3, 0.6, "gold"), (0.6, 0.85, "orange"), (0.85, 1.01, "red")]:
        fig.add_hrect(y0=y0, y1=y1, fillcolor=cor, opacity=0.07, line_width=0)
    fig.update_layout(yaxis_tickformat=".0%", yaxis_range=[0, 1], height=380, hovermode="x unified")
    return fig


def _grafico_ultimas_por_tipo(df: pd.DataFrame, tipo: str, col_valor: str, titulo: str, formato: str):
    subset = df[df["tipo"] == tipo].dropna(subset=[col_valor]).sort_values("created_at")
    if subset.empty:
        return None
    subset = subset.copy()
    subset["rotulo"] = subset.apply(lambda r: f"#{r['id']}", axis=1)
    fig = px.bar(
        subset,
        x="rotulo",
        y=col_valor,
        color="risco",
        title=titulo,
        labels={col_valor: "Valor", "rotulo": "Predição"},
        color_discrete_map=RISCO_CORES,
    )
    fig.update_layout(yaxis_tickformat=formato, height=320, showlegend=True)
    return fig


def render_predicoes(limite: int, tipo: str):
    dados = carregar_predicoes(limite, tipo)
    if not dados:
        st.info("Nenhuma predição persistida. Execute os endpoints `/predictions/*` ou o notebook de treino.")
        return

    linhas = []
    for item in dados:
        resultado = item.get("result_payload") or {}
        entrada = item.get("input_payload") or {}
        linhas.append({
            "id": item["id"],
            "tipo": item["prediction_type"],
            "modelo": item["model_name"],
            "versao": item.get("model_version"),
            "execution_id": item.get("execution_id"),
            "release_id": item.get("release_id"),
            "anomalia": resultado.get("anomalia"),
            "anomalia_score": resultado.get("anomalia_score"),
            "prob_falha": resultado.get("prob_falha"),
            "risco": resultado.get("risco") or resultado.get("risk_label"),
            "risk_score": resultado.get("risk_score"),
            "interpretacao": resultado.get("interpretacao"),
            "entrada": entrada,
            "created_at": item["created_at"],
        })

    df = pd.DataFrame(linhas)
    df["created_at"] = pd.to_datetime(df["created_at"])
    df["valor_risco"] = df.apply(_normalizar_valor_risco, axis=1)

    ultimo = df.sort_values("created_at").iloc[-1] if len(df) else None
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Predições", len(df))
    if ultimo is not None and pd.notna(ultimo.get("valor_risco")):
        c2.metric("Último índice de risco", f"{ultimo['valor_risco']:.1%}")
        c3.metric("Última classe", str(ultimo.get("risco") or "—"))
        c4.metric("Último tipo", ultimo["tipo"])
    else:
        c2.metric("Último índice de risco", "—")

    fig_evolucao = _grafico_evolucao_risco(df)
    if fig_evolucao:
        st.plotly_chart(fig_evolucao, use_container_width=True)
    else:
        st.info("Sem valores de risco calculados nos registros.")

    col_falha, col_risk, col_anom = st.columns(3)
    with col_falha:
        fig = _grafico_ultimas_por_tipo(df, "failure", "prob_falha", "Probabilidade de falha", ".0%")
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    with col_risk:
        fig = _grafico_ultimas_por_tipo(df, "risk", "risk_score", "Risk score de release", ".0%")
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    with col_anom:
        anom = df[df["tipo"] == "anomaly"].dropna(subset=["anomalia_score"]).copy()
        if not anom.empty:
            anom["rotulo"] = anom.apply(lambda r: f"#{r['id']}", axis=1)
            anom["indice"] = anom["anomalia_score"].apply(lambda s: min(1.0, max(0.0, -s)))
            fig = px.bar(
                anom.sort_values("created_at"),
                x="rotulo",
                y="indice",
                color="anomalia",
                title="Índice de anomalia",
                labels={"indice": "Índice (0=normal, 1=anômalo)", "rotulo": "Predição"},
                color_discrete_map={True: "#ef4444", False: "#22c55e"},
            )
            fig.update_layout(yaxis_tickformat=".0%", height=320)
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Detalhes")
    for _, row in df.sort_values("created_at", ascending=False).iterrows():
        titulo = f"#{row['id']} · {row['tipo']} · {row['created_at'].strftime('%d/%m/%Y %H:%M')}"
        with st.expander(titulo, expanded=len(df) <= 5):
            c1, c2, c3 = st.columns(3)
            if pd.notna(row.get("anomalia_score")):
                c1.metric("Score anomalia", f"{row['anomalia_score']:.3f}")
            if pd.notna(row.get("prob_falha")):
                c2.metric("Prob. falha", f"{row['prob_falha']:.1%}")
            if pd.notna(row.get("risk_score")):
                c3.metric("Risk score", f"{row['risk_score']:.1%}")
            if row.get("interpretacao"):
                st.markdown(row["interpretacao"])
            st.json({"entrada": row["entrada"], "resultado": {
                k: v for k, v in {
                    "anomalia": row.get("anomalia"),
                    "anomalia_score": row.get("anomalia_score"),
                    "prob_falha": row.get("prob_falha"),
                    "risco": row.get("risco"),
                    "risk_score": row.get("risk_score"),
                }.items() if pd.notna(v) and v is not None
            }})

    cols_tabela = [
        "id", "tipo", "modelo", "risco", "anomalia_score", "prob_falha",
        "risk_score", "execution_id", "release_id", "created_at",
    ]
    st.dataframe(
        df[cols_tabela].sort_values("created_at", ascending=False),
        use_container_width=True,
        hide_index=True,
    )


def render_releases(limite: int):
    dados = carregar_releases(limite)
    if not dados:
        st.info("Nenhuma release com risk score. Chame `POST /predictions/risk` com `version` e `project_name`.")
        return

    df = pd.DataFrame(dados)
    df = df.sort_values("risk_score", ascending=False, na_position="last")

    for _, row in df.head(5).iterrows():
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            st.markdown(f"**{row['project_name']}** — `{row['version']}`")
        with col2:
            score = row.get("risk_score")
            st.metric("Risk score", f"{score:.1%}" if pd.notna(score) else "—")
        with col3:
            st.markdown(_badge(row.get("risk_label")), unsafe_allow_html=True)

    if df["risk_score"].notna().any():
        fig = px.bar(
            df, x="version", y="risk_score", color="risk_label",
            title="Risk score por release",
            color_discrete_map={k: v for k, v in RISCO_CORES.items() if k in ("low", "medium", "high", "critical")},
        )
        fig.update_layout(yaxis_tickformat=".0%", height=360)
        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(df, use_container_width=True, hide_index=True)


# ------------------------------------------------------------------
# Layout principal
# ------------------------------------------------------------------

st.title("📊 QA Metrics Intelligence")
st.caption(f"API: `{API_URL}` · dados atualizados a cada 30s")

with st.sidebar:
    st.header("Filtros")
    limite = st.slider("Registros por tabela", 10, 200, 50, step=10)
    tipo_predicao = st.selectbox(
        "Tipo de predição",
        ["todos", "anomaly", "failure", "risk"],
        format_func=lambda x: {"todos": "Todos", "anomaly": "Anomalia", "failure": "Falha", "risk": "Risco"}.get(x, x),
    )
    if st.button("Atualizar dados"):
        st.cache_data.clear()
        st.rerun()
    st.divider()
    st.markdown("**Links**")
    st.markdown("[Swagger API](http://localhost:8000/docs)")
    st.markdown("[Jupyter Lab](http://localhost:8888)")

try:
    aba_overview, aba_exec, aba_builds, aba_pred, aba_rel = st.tabs([
        "Visão geral",
        "Execuções",
        "Builds CI",
        "Predições ML",
        "Releases",
    ])

    with aba_overview:
        render_visao_geral(carregar_visao_geral())

    with aba_exec:
        render_execucoes(limite)

    with aba_builds:
        render_builds(limite)

    with aba_pred:
        render_predicoes(limite, tipo_predicao)

    with aba_rel:
        render_releases(limite)

except APIError as exc:
    st.error(str(exc))
    st.warning("Verifique se a API está rodando: `docker compose up -d api`")
