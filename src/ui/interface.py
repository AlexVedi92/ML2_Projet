import pandas as pd
import streamlit as st

#Configuration de la page
st.set_page_config(
    page_title="EVE",
    page_icon="🪐",
    layout="wide",
)

# Titre et description de l'application
st.title("🪐 Projet EVE - ExtraTerrestrial Vitality Evaluator")
st.caption("Votre exoplanète est-elle habitable ?")

# Sélection du mode d'entrée
mode = st.radio(
    "Mode d'entrée",
    ["Saisie manuelle", "Import de fichier"],
    horizontal=True,
)

st.divider()