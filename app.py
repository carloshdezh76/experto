import io
import re
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
import seaborn as sns

st.set_page_config(
    page_title="Preparación de datos y EDA",
    page_icon="🧹",
    layout="wide"
)

st.title("🧹 Preparación, limpieza y análisis exploratorio")
st.caption(
    "Aplicación configurable para reprocesar archivos con la estructura de experto.csv. "
    "El archivo original nunca se modifica."
)

# ---------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------
COLUMNAS_REFERENCIA = [
    "id_estudiante", "facultad", "horario_estudio",
    "participacion_clase", "asistencia_pct",
    "horas_biblioteca_virtual", "clics_material_extra",
    "uso_tutorias", "nota_corte1", "nota_corte2",
    "nota_final", "comentario_retro"
]

def leer_archivo(uploaded_file):
    nombre = uploaded_file.name.lower()
    contenido = uploaded_file.getvalue()
    if nombre.endswith(".csv"):
        ultimo_error = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                return pd.read_csv(
                    io.BytesIO(contenido),
                    sep=None,
                    engine="python",
                    encoding=encoding
                )
            except Exception as exc:
                ultimo_error = exc
        raise ValueError(f"No fue posible interpretar el CSV: {ultimo_error}")
    if nombre.endswith(".xlsx"):
        return pd.read_excel(io.BytesIO(contenido), engine="openpyxl")
    if nombre.endswith(".xls"):
        return pd.read_excel(io.BytesIO(contenido))
    raise ValueError("Formato no soportado. Usa CSV, XLSX o XLS.")

def normalizar_numero(serie):
    """Convierte texto numérico a número; soporta coma decimal."""
    if pd.api.types.is_numeric_dtype(serie):
        return pd.to_numeric(serie, errors="coerce")
    s = serie.astype("string").str.strip()
    # Elimina símbolos de moneda y espacios; no altera los valores numéricos simples.
    s = s.str.replace(r"[$€£%\s]", "", regex=True)
    # En este archivo, las notas guardadas como texto usan punto decimal.
    # Para textos con coma decimal, se convierte la coma en punto.
    tiene_coma = s.str.contains(",", na=False)
    s.loc[tiene_coma] = (
        s.loc[tiene_coma]
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
    )
    return pd.to_numeric(s, errors="coerce")

def inferir_tipo(columna, serie):
    nombre = str(columna).lower()
    if pd.api.types.is_datetime64_any_dtype(serie):
        return "Fecha"
    if pd.api.types.is_numeric_dtype(serie):
        return "Numérica"
    # En experto.csv nota_corte1 es object aunque contiene números.
    if serie.notna().any():
        convertida = normalizar_numero(serie)
        proporcion = convertida.notna().sum() / max(1, serie.notna().sum())
        if proporcion >= 0.85 and any(x in nombre for x in ["nota", "pct", "horas", "clic", "valor", "edad", "monto"]):
            return "Numérica"
    if any(x in nombre for x in ["fecha", "date", "periodo"]):
        parseada = pd.to_datetime(serie, errors="coerce", dayfirst=True)
        if parseada.notna().sum() / max(1, serie.notna().sum()) >= 0.75:
            return "Fecha"
    if serie.nunique(dropna=True) <= min(30, max(10, int(len(serie) * 0.15))):
        return "Categórica"
    return "Texto"

def unique_names(names):
    seen, result = {}, []
    for name in names:
        base_name = str(name).strip() or "columna"
        count = seen.get(base_name, 0) + 1
        seen[base_name] = count
        result.append(base_name if count == 1 else f"{base_name}_{count}")
    return result

def quality_table(df):
    return pd.DataFrame({
        "tipo de dato": df.dtypes.astype(str),
        "registros no nulos": df.notna().sum(),
        "valores faltantes": df.isna().sum(),
        "% faltantes": (df.isna().mean() * 100).round(2),
        "valores únicos": df.nunique(dropna=True)
    })

def outlier_limits(series, method, iqr_factor, lower_pct, upper_pct):
    clean = series.dropna()
    if clean.empty:
        return None, None
    if method == "IQR":
        q1, q3 = clean.quantile([0.25, 0.75])
        spread = q3 - q1
        return q1 - iqr_factor * spread, q3 + iqr_factor * spread
    return clean.quantile(lower_pct / 100), clean.quantile(upper_pct / 100)

def make_download_excel(df, quality, audit, outlier_report):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Datos_preparados", index=False)
        quality.to_excel(writer, sheet_name="Calidad", index=True)
        pd.DataFrame({"acción": audit}).to_excel(writer, sheet_name="Auditoria", index=False)
        if not outlier_report.empty:
            outlier_report.to_excel(writer, sheet_name="Atipicos", index=False)
    output.seek(0)
    return output.getvalue()

def show_fig(fig):
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

# ---------------------------------------------------------------------
# Carga de archivo
# ---------------------------------------------------------------------
with st.sidebar:
    st.header("1. Cargar archivo")
    uploaded = st.file_uploader(
        "Selecciona o arrastra el archivo aquí",
        type=["csv", "xlsx", "xls"],
        help="Carga un archivo con la estructura de experto.csv."
    )

if uploaded is None:
    st.info("Carga el archivo experto.csv o un archivo con la misma estructura para comenzar.")
    st.markdown(
        "**Columnas de referencia:** " + ", ".join(COLUMNAS_REFERENCIA)
    )
    st.stop()

try:
    original = leer_archivo(uploaded)
except Exception as exc:
    st.error(str(exc))
    st.stop()

if original.empty:
    st.error("El archivo no contiene filas.")
    st.stop()

original.columns = unique_names(original.columns)
st.success(f"Archivo cargado: {uploaded.name} · {len(original):,} filas · {len(original.columns)} columnas")

columnas_faltantes = [c for c in COLUMNAS_REFERENCIA if c not in original.columns]
if columnas_faltantes:
    st.warning(
        "El archivo no coincide completamente con la estructura de referencia. "
        "La aplicación continuará con las columnas encontradas. "
        f"Columnas de referencia no encontradas: {', '.join(columnas_faltantes)}"
    )
else:
    st.info("Se reconoció la estructura de referencia de experto.csv (12 columnas).")

# ---------------------------------------------------------------------
# Navegación
# ---------------------------------------------------------------------
tab_eda, tab_config, tab_resultados = st.tabs([
    "📊 EDA inicial",
    "⚙️ Preparación y limpieza",
    "✅ Comparación y resultados"
])

# ---------------------------------------------------------------------
# EDA inicial
# ---------------------------------------------------------------------
with tab_eda:
    st.subheader("Resumen del archivo original")
    a, b, c, d = st.columns(4)
    a.metric("Filas", f"{len(original):,}")
    b.metric("Columnas", f"{len(original.columns):,}")
    c.metric("Celdas faltantes", f"{int(original.isna().sum().sum()):,}")
    d.metric("Filas duplicadas", f"{int(original.duplicated().sum()):,}")

    st.markdown("#### Vista previa")
    st.dataframe(original.head(30), use_container_width=True)

    st.markdown("#### Perfil de calidad")
    st.dataframe(quality_table(original), use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Valores faltantes por columna")
        missing = original.isna().sum()
        missing = missing[missing > 0].sort_values(ascending=False)
        if missing.empty:
            st.success("No se encontraron valores faltantes.")
        else:
            fig, ax = plt.subplots(figsize=(8, 4))
            ax.bar(missing.index.astype(str), missing.values)
            ax.set_ylabel("Cantidad")
            ax.tick_params(axis="x", rotation=35)
            fig.tight_layout()
            show_fig(fig)
    with right:
        st.markdown("#### Distribución de tipos detectados")
        detected = pd.Series({c: inferir_tipo(c, original[c]) for c in original.columns})
        counts = detected.value_counts()
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(counts.index, counts.values)
        ax.set_ylabel("Número de columnas")
        ax.tick_params(axis="x", rotation=25)
        fig.tight_layout()
        show_fig(fig)

    numeric_auto = []
    for col in original.columns:
        if inferir_tipo(col, original[col]) == "Numérica":
            numeric_auto.append(col)
    if numeric_auto:
        st.markdown("#### Distribución numérica")
        selected_num = st.selectbox("Variable numérica", numeric_auto, key="initial_num")
        bins = st.slider("Intervalos del histograma", 5, 60, 20, key="initial_bins")
        values = normalizar_numero(original[selected_num]).dropna()
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.hist(values, bins=bins, edgecolor="black")
        ax.set_xlabel(selected_num)
        ax.set_ylabel("Frecuencia")
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        show_fig(fig)

    with st.expander("Estadística descriptiva del archivo original"):
        st.dataframe(original.describe(include="all").T, use_container_width=True)

# ---------------------------------------------------------------------
# Preparación configurable
# ---------------------------------------------------------------------
with tab_config:
    st.subheader("1. Cambiar nombres y tipos de columnas")
    st.caption("Puedes renombrar columnas y cambiar la interpretación de sus datos.")

    type_options = ["Automático", "Numérica", "Categórica", "Texto", "Fecha", "Excluir"]
    type_map, rename_map = {}, {}
    for idx, col in enumerate(original.columns):
        detected = inferir_tipo(col, original[col])
        row = st.columns([1.1, 1.5, 1.3])
        row[0].markdown(f"**{col}**")
        rename_map[col] = row[1].text_input(
            "Nombre nuevo",
            value=str(col),
            key=f"rename_{idx}"
        ).strip() or str(col)
        default_index = type_options.index(detected) if detected in type_options else 0
        type_map[col] = row[2].selectbox(
            "Tipo",
            type_options,
            index=default_index,
            key=f"dtype_{idx}"
        )

    final_types = {
        col: inferir_tipo(col, original[col]) if type_map[col] == "Automático" else type_map[col]
        for col in original.columns
    }
    numeric_cols = [c for c in original.columns if final_types[c] == "Numérica"]
    categorical_cols = [c for c in original.columns if final_types[c] == "Categórica"]
    text_cols = [c for c in original.columns if final_types[c] == "Texto"]
    date_cols = [c for c in original.columns if final_types[c] == "Fecha"]

    st.divider()
    st.subheader("2. Limpieza e imputación")
    x1, x2 = st.columns(2)
    with x1:
        remove_duplicates = st.checkbox("Eliminar filas duplicadas", value=True)
        trim_text = st.checkbox("Quitar espacios sobrantes en texto", value=True)
        numeric_imputation = st.selectbox(
            "Método para faltantes numéricos",
            ["Mediana", "Media", "Cero", "Valor constante", "Eliminar filas", "Conservar faltantes"]
        )
        numeric_constant = st.number_input("Valor constante numérico", value=0.0)
    with x2:
        categorical_imputation = st.selectbox(
            "Método para faltantes categóricos/texto",
            ["Moda", "Etiqueta constante", "Eliminar filas", "Conservar faltantes"]
        )
        categorical_constant = st.text_input("Etiqueta para faltantes", value="Sin dato")
        date_imputation = st.selectbox(
            "Método para faltantes en fechas",
            ["Conservar faltantes", "Fecha más frecuente", "Eliminar filas"]
        )

    st.divider()
    st.subheader("3. Ajuste de valores atípicos")
    outlier_method = st.selectbox(
        "Método de cálculo de umbrales",
        ["No ajustar", "Rango intercuartílico (IQR)", "Percentiles"]
    )
    outlier_action = st.selectbox(
        "Acción sobre valores atípicos",
        ["Limitar valores (winsorización)", "Eliminar filas"]
    )
    outlier_columns = st.multiselect(
        "Columnas numéricas para revisar",
        options=numeric_cols,
        default=numeric_cols
    )
    p1, p2 = st.columns(2)
    with p1:
        iqr_factor = st.slider("Factor IQR", 1.0, 4.0, 1.5, 0.1)
        lower_percentile = st.slider("Percentil inferior", 0, 20, 1)
    with p2:
        upper_percentile = st.slider("Percentil superior", 80, 100, 99)
        st.caption("Los umbrales se calculan individualmente para cada columna seleccionada.")

    st.divider()
    st.subheader("4. Reglas específicas para el archivo de estudiantes")
    apply_grade_range = st.checkbox(
        "Validar notas entre 0 y 5 (nota_corte1, nota_corte2 y nota_final si existen)",
        value=False
    )
    apply_attendance_range = st.checkbox(
        "Limitar asistencia_pct al rango 0–100 si existe",
        value=False
    )

    run = st.button("🚀 Ejecutar reprocesamiento y limpieza", type="primary", use_container_width=True)

    if run:
        df = original.copy()
        audit = []
        initial_rows = len(df)

        # Eliminar columnas indicadas por el usuario.
        excluded = [c for c in original.columns if final_types[c] == "Excluir"]
        if excluded:
            df = df.drop(columns=excluded)
            audit.append(f"Columnas excluidas: {', '.join(excluded)}.")

        # Renombrar manteniendo nombres únicos.
        renamed = [rename_map[c] for c in df.columns]
        df.columns = unique_names(renamed)
        original_to_new = {c: unique_names([rename_map[c] for c in original.columns])[i]
                           for i, c in enumerate(original.columns)}

        # Convertir tipos seleccionados.
        for old_col in original.columns:
            if old_col not in df.columns and old_col in excluded:
                continue
            new_col = original_to_new[old_col]
            if new_col not in df.columns:
                continue
            typ = final_types[old_col]
            if typ == "Numérica":
                before_missing = int(df[new_col].isna().sum())
                df[new_col] = normalizar_numero(df[new_col])
                audit.append(f"{new_col}: conversión a numérico; faltantes previos: {before_missing}, posteriores: {int(df[new_col].isna().sum())}.")
            elif typ == "Fecha":
                df[new_col] = pd.to_datetime(df[new_col], errors="coerce", dayfirst=True)
            elif typ in ("Texto", "Categórica"):
                df[new_col] = df[new_col].astype("string")
                if trim_text:
                    df[new_col] = df[new_col].str.strip()
                    df[new_col] = df[new_col].replace("", pd.NA)

        if remove_duplicates:
            before = len(df)
            df = df.drop_duplicates()
            audit.append(f"Filas duplicadas eliminadas: {before - len(df)}.")

        # Imputación de valores faltantes.
        for old_col in original.columns:
            if old_col in excluded:
                continue
            col = original_to_new[old_col]
            if col not in df.columns:
                continue
            missing_count = int(df[col].isna().sum())
            if missing_count == 0:
                continue
            typ = final_types[old_col]
            if typ == "Numérica":
                if numeric_imputation == "Mediana":
                    fill_value = df[col].median()
                    df[col] = df[col].fillna(fill_value)
                    audit.append(f"{col}: {missing_count} faltantes imputados con mediana ({fill_value}).")
                elif numeric_imputation == "Media":
                    fill_value = df[col].mean()
                    df[col] = df[col].fillna(fill_value)
                    audit.append(f"{col}: {missing_count} faltantes imputados con media ({fill_value}).")
                elif numeric_imputation == "Cero":
                    df[col] = df[col].fillna(0)
                    audit.append(f"{col}: {missing_count} faltantes imputados con cero.")
                elif numeric_imputation == "Valor constante":
                    df[col] = df[col].fillna(numeric_constant)
                    audit.append(f"{col}: {missing_count} faltantes imputados con constante {numeric_constant}.")
                elif numeric_imputation == "Eliminar filas":
                    before = len(df)
                    df = df.dropna(subset=[col])
                    audit.append(f"{col}: filas eliminadas por faltantes: {before - len(df)}.")
            elif typ in ("Categórica", "Texto"):
                if categorical_imputation == "Moda":
                    modes = df[col].mode(dropna=True)
                    fill_value = modes.iloc[0] if not modes.empty else categorical_constant
                    df[col] = df[col].fillna(fill_value)
                    audit.append(f"{col}: {missing_count} faltantes imputados con moda/valor '{fill_value}'.")
                elif categorical_imputation == "Etiqueta constante":
                    df[col] = df[col].fillna(categorical_constant)
                    audit.append(f"{col}: {missing_count} faltantes imputados con '{categorical_constant}'.")
                elif categorical_imputation == "Eliminar filas":
                    before = len(df)
                    df = df.dropna(subset=[col])
                    audit.append(f"{col}: filas eliminadas por faltantes: {before - len(df)}.")
            elif typ == "Fecha":
                if date_imputation == "Fecha más frecuente":
                    modes = df[col].mode(dropna=True)
                    if not modes.empty:
                        df[col] = df[col].fillna(modes.iloc[0])
                        audit.append(f"{col}: fechas faltantes imputadas con la fecha más frecuente.")
                elif date_imputation == "Eliminar filas":
                    before = len(df)
                    df = df.dropna(subset=[col])
                    audit.append(f"{col}: filas eliminadas por fechas faltantes: {before - len(df)}.")

        # Atípicos: nombres ya renombrados.
        outlier_rows = []
        rows_to_remove = pd.Series(False, index=df.index)
        for old_col in outlier_columns:
            if old_col in excluded:
                continue
            col = original_to_new[old_col]
            if col not in df.columns or not pd.api.types.is_numeric_dtype(df[col]):
                continue
            if outlier_method == "No ajustar":
                continue
            if outlier_method == "Rango intercuartílico (IQR)":
                lower, upper = outlier_limits(df[col], "IQR", iqr_factor, lower_percentile, upper_percentile)
            else:
                lower, upper = outlier_limits(df[col], "Percentiles", iqr_factor, lower_percentile, upper_percentile)
            if lower is None:
                continue
            mask = (df[col] < lower) | (df[col] > upper)
            count = int(mask.sum())
            outlier_rows.append({
                "columna": col,
                "umbral_inferior": lower,
                "umbral_superior": upper,
                "atipicos_detectados": count
            })
            if outlier_action == "Limitar valores (winsorización)":
                df[col] = df[col].clip(lower=lower, upper=upper)
            else:
                rows_to_remove = rows_to_remove | mask.fillna(False)
            audit.append(f"{col}: {count} valores atípicos detectados; umbrales [{lower}, {upper}].")

        if outlier_action == "Eliminar filas" and outlier_method != "No ajustar":
            before = len(df)
            df = df.loc[~rows_to_remove]
            audit.append(f"Filas eliminadas por valores atípicos: {before - len(df)}.")

        # Reglas opcionales del dominio académico.
        if apply_grade_range:
            for old_col in ["nota_corte1", "nota_corte2", "nota_final"]:
                if old_col in original_to_new and old_col not in excluded:
                    col = original_to_new[old_col]
                    if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
                        count = int(((df[col] < 0) | (df[col] > 5)).sum())
                        df[col] = df[col].clip(0, 5)
                        audit.append(f"{col}: {count} valores ajustados al rango 0–5.")
        if apply_attendance_range and "asistencia_pct" in original_to_new:
            col = original_to_new["asistencia_pct"]
            if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
                count = int(((df[col] < 0) | (df[col] > 100)).sum())
                df[col] = df[col].clip(0, 100)
                audit.append(f"{col}: {count} valores ajustados al rango 0–100.")

        st.session_state["prepared_df"] = df.reset_index(drop=True)
        st.session_state["audit"] = audit
        st.session_state["outlier_report"] = pd.DataFrame(outlier_rows)
        st.session_state["original_for_compare"] = original.copy()
        st.session_state["initial_rows"] = initial_rows
        st.session_state["process_signature"] = uploaded.name

# ---------------------------------------------------------------------
# Resultados y comparación
# ---------------------------------------------------------------------
with tab_resultados:
    if "prepared_df" not in st.session_state or st.session_state.get("process_signature") != uploaded.name:
        st.info("Configura los parámetros en la pestaña «Preparación y limpieza» y ejecuta el proceso.")
    else:
        prepared = st.session_state["prepared_df"]
        audit = st.session_state["audit"]
        outlier_report = st.session_state["outlier_report"]
        original_compare = st.session_state["original_for_compare"]

        st.subheader("Indicadores antes y después")
        original_missing = int(original_compare.isna().sum().sum())
        final_missing = int(prepared.isna().sum().sum())
        original_duplicates = int(original_compare.duplicated().sum())
        final_duplicates = int(prepared.duplicated().sum())
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Filas", f"{len(original_compare):,}", delta=f"{len(prepared)-len(original_compare):,} después")
        m2.metric("Faltantes", f"{original_missing:,}", delta=f"{final_missing-original_missing:,} después")
        m3.metric("Duplicados", f"{original_duplicates:,}", delta=f"{final_duplicates-original_duplicates:,} después")
        m4.metric("Columnas finales", f"{len(prepared.columns):,}")

        st.markdown("#### Datos preparados")
        st.dataframe(prepared.head(50), use_container_width=True)

        before_after = pd.DataFrame({
            "Indicador": ["Filas", "Valores faltantes", "Filas duplicadas"],
            "Original": [
                len(original_compare),
                original_missing,
                original_duplicates
            ],
            "Preparado": [
                len(prepared),
                final_missing,
                final_duplicates
            ]
        })
        st.markdown("#### Comparación de calidad")
        st.dataframe(before_after, use_container_width=True, hide_index=True)

        st.markdown("#### Comparación de distribuciones")
        common_numeric = []
        for col in prepared.columns:
            if pd.api.types.is_numeric_dtype(prepared[col]) and col in original_compare.columns:
                common_numeric.append(col)
        if common_numeric:
            chosen = st.selectbox("Variable numérica para comparar", common_numeric)
            before_values = normalizar_numero(original_compare[chosen]).dropna()
            after_values = prepared[chosen].dropna()
            fig, ax = plt.subplots(figsize=(9, 4))
            ax.hist(before_values, bins=20, alpha=0.5, label="Original")
            ax.hist(after_values, bins=20, alpha=0.5, label="Preparado")
            ax.set_title(f"Distribución antes y después: {chosen}")
            ax.set_xlabel(chosen)
            ax.set_ylabel("Frecuencia")
            ax.legend()
            fig.tight_layout()
            show_fig(fig)

        st.markdown("#### Auditoría de transformaciones")
        if audit:
            for item in audit:
                st.write("• " + item)
        else:
            st.write("No se registraron transformaciones.")

        if not outlier_report.empty:
            st.markdown("#### Umbrales de atípicos")
            st.dataframe(outlier_report, use_container_width=True, hide_index=True)

        st.markdown("#### Descargar resultados")
        csv_data = prepared.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "⬇️ Descargar datos preparados (CSV)",
            data=csv_data,
            file_name="datos_preparados.csv",
            mime="text/csv"
        )
        quality = quality_table(prepared)
        excel_data = make_download_excel(prepared, quality, audit, outlier_report)
        st.download_button(
            "⬇️ Descargar reporte de preparación (Excel)",
            data=excel_data,
            file_name="reporte_preparacion_eda.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

st.caption(
    "Nota metodológica: la imputación, winsorización y eliminación de registros "
    "cambian la información. Selecciona los métodos según el significado de cada variable "
    "y conserva siempre una copia del archivo original."
)
