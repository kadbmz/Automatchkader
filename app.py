from __future__ import annotations

import io
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from utils import (
    apply_normalizations,
    compute_diffs,
    list_excel_sheets,
    load_table,
    reconcile,
    to_excel_bytes,
)

st.set_page_config(page_title="Rapprochement de fichiers", layout="wide")

# Animated typewriter credit banner (loops)
components.html(
    """
    <div class=\"credit-wrap\"><span id=\"typed\" class=\"credit-title\"></span></div>
    <style>
      .credit-wrap { text-align:center; margin: 0.5rem 0 0.75rem 0; }
      .credit-title {
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        font-weight: 900;
        font-size: 2.2rem; /* enlarged size */
        letter-spacing: 3px;
        text-transform: uppercase;
        background: linear-gradient(90deg,#00f260,#0575E6,#ff0080,#00f260);
        background-size: 300% 300%;
        -webkit-background-clip: text;
        background-clip: text;
        color: transparent;
        animation: gradientMove 6s ease infinite;
        display: inline-block;
      }
      .credit-title::after {
        content: '▌';
        margin-left: 6px;
        animation: blink 1s steps(1) infinite;
      }
      @keyframes gradientMove { 0% {background-position: 0% 50%} 50% {background-position: 100% 50%} 100% {background-position: 0% 50%} }
      @keyframes blink { 0%, 50% {opacity: 1} 50.01%, 100% {opacity: 0} }
    </style>
    <script>
      // Type once, no loop/erase
      const text = "Developed by BOUMAZZA KADER";
      const typeSpeed = 80; // ms per char typing
      let j = 0;
      function tick(){
        const el = document.getElementById('typed');
        if(!el) { setTimeout(tick, 200); return; }
        el.textContent = text.slice(0, j + 1);
        j++;
        if (j < text.length) {
          setTimeout(tick, typeSpeed);
        }
      }
      tick();
    </script>
    """,
    height=110,
)

st.title("Rapprochement de fichiers – clés personnalisées")
st.caption("Importez deux fichiers (CSV/XLSX), définissez vos clés et options, et obtenez un rapport d'appariement.")

with st.sidebar:
    st.header("1) Import des fichiers")
    file_a = st.file_uploader("Fichier A (CSV/XLSX)", type=["csv", "xlsx", "xls"], key="file_a")
    file_b = st.file_uploader("Fichier B (CSV/XLSX)", type=["csv", "xlsx", "xls"], key="file_b")

    sheet_a: Optional[str] = None
    sheet_b: Optional[str] = None

    if file_a is not None and file_a.name.lower().endswith((".xlsx", ".xls")):
        try:
            sheets = list_excel_sheets(file_a.getvalue())
            sheet_a = st.selectbox("Feuille Excel pour A", sheets, index=0)
        except Exception as e:
            st.error(f"Lecture des feuilles Excel de A échouée: {e}")

    if file_b is not None and file_b.name.lower().endswith((".xlsx", ".xls")):
        try:
            sheets = list_excel_sheets(file_b.getvalue())
            sheet_b = st.selectbox("Feuille Excel pour B", sheets, index=0)
        except Exception as e:
            st.error(f"Lecture des feuilles Excel de B échouée: {e}")

    st.header("2) Clés de rapprochement")
    st.caption("Sélectionnez plusieurs colonnes pour A et pour B. L'ordre des sélections définit le mapping A→B (1er avec 1er, etc.).")

# Charger les données
@st.cache_data(show_spinner=False)
def _load_df(file_bytes: bytes, filename: str, sheet: Optional[str]) -> pd.DataFrame:
    return load_table(file_bytes, filename, sheet)

if file_a is not None and file_b is not None:
    try:
        df_a = _load_df(file_a.getvalue(), file_a.name, sheet_a)
        df_b = _load_df(file_b.getvalue(), file_b.name, sheet_b)
    except Exception as e:
        st.error(f"Erreur de chargement: {e}")
        st.stop()

    st.subheader("Aperçu des données")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Fichier A**")
        st.dataframe(df_a.head(200), use_container_width=True)
    with c2:
        st.markdown("**Fichier B**")
        st.dataframe(df_b.head(200), use_container_width=True)

    st.divider()
    st.subheader("Définition des clés et normalisation")

    cols_a = list(map(str, df_a.columns))
    cols_b = list(map(str, df_b.columns))

    kc1, kc2 = st.columns(2)
    with kc1:
        left_on: List[str] = st.multiselect("Colonnes de clé (A)", options=cols_a, default=[])
    with kc2:
        right_on: List[str] = st.multiselect("Colonnes de clé (B)", options=cols_b, default=[])

    if len(left_on) != len(right_on) or len(left_on) == 0:
        st.warning("Sélectionnez le même nombre de colonnes pour A et B (au moins une). L'ordre définit le mapping A→B.")

    st.markdown("**Normalisation des colonnes de clé** (appliquée avant rapprochement)")
    nc1, nc2 = st.columns(2)
    with nc1:
        st.caption("Fichier A – types de colonnes de la clé")
        key_a_numeric = st.multiselect("Colonnes numériques (A)", options=left_on, default=[])
        key_a_date = st.multiselect("Colonnes de date (A)", options=[c for c in left_on if c not in key_a_numeric], default=[])
        text_case_a = st.selectbox("Casse texte (A)", options=["inchangé", "lower", "upper"], index=0)
    with nc2:
        st.caption("Fichier B – types de colonnes de la clé")
        key_b_numeric = st.multiselect("Colonnes numériques (B)", options=right_on, default=[])
        key_b_date = st.multiselect("Colonnes de date (B)", options=[c for c in right_on if c not in key_b_numeric], default=[])
        text_case_b = st.selectbox("Casse texte (B)", options=["inchangé", "lower", "upper"], index=0)

    common_opts = dict(trim=True, remove_accents=True, collapse_spaces=True)
    text_opts_a = dict(common_opts, case=None if text_case_a == "inchangé" else text_case_a)
    text_opts_b = dict(common_opts, case=None if text_case_b == "inchangé" else text_case_b)

    st.markdown("**Tolérances optionnelles** (pour l'analyse des écarts)")
    t1, t2 = st.columns(2)
    with t1:
        amount_tol = st.number_input("Tolérance sur montant (absolue)", value=0.0, min_value=0.0, step=0.1)
        amount_col_a = st.selectbox("Colonne montant (A)", options=["(aucune)"] + cols_a)
        amount_col_b = st.selectbox("Colonne montant (B)", options=["(aucune)"] + cols_b)
        amount_cols: Optional[Tuple[str, str]] = None
        if amount_col_a != "(aucune)" and amount_col_b != "(aucune)":
            amount_cols = (amount_col_a, amount_col_b)
    with t2:
        date_tol_days = st.number_input("Tolérance sur date (± jours)", value=0, min_value=0, step=1)
        date_col_a = st.selectbox("Colonne date (A)", options=["(aucune)"] + cols_a)
        date_col_b = st.selectbox("Colonne date (B)", options=["(aucune)"] + cols_b)
        date_cols: Optional[Tuple[str, str]] = None
        if date_col_a != "(aucune)" and date_col_b != "(aucune)":
            date_cols = (date_col_a, date_col_b)

    join_type = st.selectbox("Type de rapprochement", options=["inner", "left", "right", "outer"], index=3)

    run = st.button("Lancer le rapprochement", type="primary", disabled=not (left_on and right_on))

    if run:
        with st.spinner("Traitement en cours..."):
            # Appliquer normalisations uniquement aux colonnes de clé
            a_norm = apply_normalizations(
                df_a,
                left_on,
                text_opts=text_opts_a,
                numeric_cols=key_a_numeric,
                date_cols=key_a_date,
            )
            b_norm = apply_normalizations(
                df_b,
                right_on,
                text_opts=text_opts_b,
                numeric_cols=key_b_numeric,
                date_cols=key_b_date,
            )

            merged = reconcile(a_norm, b_norm, left_on=left_on, right_on=right_on, how=join_type)
            merged = compute_diffs(
                merged,
                amount_cols=amount_cols,
                amount_tolerance=float(amount_tol) if amount_cols else None,
                date_cols=date_cols,
                date_tolerance_days=int(date_tol_days) if date_cols else None,
            )

            # Séparation des catégories
            matched = merged[merged["_merge"] == "both"].copy()
            only_a = merged[merged["_merge"] == "left_only"].copy()
            only_b = merged[merged["_merge"] == "right_only"].copy()

            st.success("Rapprochement terminé.")

            tabs = st.tabs(["Appariés", "Non appariés A", "Non appariés B", "Complet"]) 
            with tabs[0]:
                st.dataframe(matched, use_container_width=True)
            with tabs[1]:
                st.dataframe(only_a, use_container_width=True)
            with tabs[2]:
                st.dataframe(only_b, use_container_width=True)
            with tabs[3]:
                st.dataframe(merged, use_container_width=True)

            st.subheader("Exports")
            cexp1, cexp2, cexp3 = st.columns(3)
            with cexp1:
                csv_bytes = merged.to_csv(index=False).encode("utf-8")
                st.download_button("Télécharger CSV (complet)", data=csv_bytes, file_name="rapprochement_complet.csv", mime="text/csv")
            with cexp2:
                xlsx_bytes = to_excel_bytes({
                    "Complet": merged,
                    "Apparies": matched,
                    "Non_apparies_A": only_a,
                    "Non_apparies_B": only_b,
                })
                st.download_button("Télécharger Excel (4 onglets)", data=xlsx_bytes, file_name="rapprochement.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            with cexp3:
                if amount_cols or date_cols:
                    # Export dédié aux écarts si colonnes de diff calculées existent
                    diff_cols = [c for c in ["amount_diff", "amount_within_tol", "date_diff_days", "date_within_tol"] if c in merged.columns]
                    if diff_cols:
                        diffs = matched.copy()
                        diffs = diffs[[*left_on, *right_on, *diff_cols]].copy()
                        db = diffs.to_csv(index=False).encode("utf-8")
                        st.download_button("Exporter écarts (CSV)", data=db, file_name="ecarts.csv", mime="text/csv")
                
else:
    st.info("Chargez deux fichiers pour commencer.")
