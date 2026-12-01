# Plataforma de preparación, limpieza y EDA

Aplicación Streamlit diseñada tomando como referencia el archivo `experto.csv`.

## Estructura de referencia
El archivo de referencia contiene 200 registros y 12 columnas:
- `id_estudiante`
- `facultad`
- `horario_estudio`
- `participacion_clase`
- `asistencia_pct`
- `horas_biblioteca_virtual`
- `clics_material_extra`
- `uso_tutorias`
- `nota_corte1`
- `nota_corte2`
- `nota_final`
- `comentario_retro`

La app admite CSV, XLSX y XLS. Si el archivo tiene columnas distintas o adicionales, permite configurar tipos y excluir columnas.

## Funcionalidades
- Carga mediante botón o arrastrar y soltar.
- EDA inicial: dimensiones, tipos, faltantes, duplicados, estadística descriptiva e histogramas.
- Renombrar columnas y cambiar tipos desde menús desplegables.
- Conversión de columnas numéricas almacenadas como texto (incluida `nota_corte1`).
- Imputación numérica: mediana, media, cero, constante o eliminación de filas.
- Imputación categórica/texto: moda, etiqueta constante o eliminación de filas.
- Imputación o eliminación de faltantes en fechas.
- Tratamiento de atípicos con IQR o percentiles; winsorización o eliminación de filas.
- Reglas opcionales para notas (0–5) y asistencia (0–100).
- Comparación antes/después, auditoría y descarga CSV/Excel.

## Instalación local
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Despliegue en Streamlit Community Cloud
Sube `app.py` y `requirements.txt` a la raíz del repositorio GitHub y selecciona `app.py` como archivo principal.

## Consideración sobre tendencias
El archivo `experto.csv` no contiene una columna de fecha. Por ello no se presenta una serie temporal ficticia. La aplicación permite analizar distribuciones, comparaciones y relaciones entre variables. Si se carga una fecha real y se configura como tipo Fecha, se puede ampliar el análisis con tendencias temporales.
