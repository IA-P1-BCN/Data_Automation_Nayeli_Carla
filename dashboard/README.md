# 📊 Dashboard Olist

Dashboard interactivo en [Streamlit](https://streamlit.io/) que lee los CSV
generados por el ETL en `output/`.

## 🚀 Ejecución

Desde la raíz del proyecto:

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

## 📂 Datos que consume

Los CSV deben estar en `output/`. Para generarlos:

```bash
python main.py
```

## ✅ Pendiente

- [ ] Cargar los CSV con `@st.cache_data`
- [ ] Mostrar al menos 4 KPIs con `st.metric`
- [ ] Añadir al menos 4 gráficos con Plotly
- [ ] Añadir al menos 2 filtros en la barra lateral
