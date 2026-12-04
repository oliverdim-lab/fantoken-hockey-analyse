import json
import firebase_admin
from firebase_admin import credentials, db
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

# 1. Neutrale Seiten-Konfiguration (White-Label)
st.set_page_config(page_title="Eishockey Spielanalyse", layout="wide")


# 2. Firebase sicher initialisieren (lokal über Datei ODER auf Streamlit Cloud über Secrets)
@st.cache_resource
def init_firebase():
  if not firebase_admin._apps:
    try:
      # Für Streamlit Cloud Deployment
      key_dict = json.loads(st.secrets["FIREBASE_KEY"])
      cred = credentials.Certificate(key_dict)
    except Exception:
      # Für lokale Entwicklung auf deinem PC
      cred = credentials.Certificate("firebase-key.json")

    firebase_admin.initialize_app(
        cred,
        {
            "databaseURL": (
                "https://eishalle-treue-system-default-rtdb.europe-west1.firebasedatabase.app/"
            )
        },
    )

    


init_firebase()

# 3. Fantoken aus URL (?token=...) oder Session holen
url_token = st.query_params.get("token", "")
if "fantoken" not in st.session_state:
  st.session_state.fantoken = url_token.strip().upper()

# 4. Neutrale Startseite, falls noch kein Token eingegeben wurde
if not st.session_state.fantoken:
  st.title("Eishockey Spielanalyse")
  st.info(
      "Bitte gib deinen persönlichen **Vereins- / Fantoken** ein oder öffne"
      " deinen direkten Vereins-Link."
  )

  col1, col2 = st.columns([2, 1])
  with col1:
    eingegebener_token = st.text_input(
        "Fantoken", placeholder="z. B. DEMO-2026"
    )
    if st.button("Analyse starten", type="primary"):
      if eingegebener_token.strip():
        st.session_state.fantoken = eingegebener_token.strip().upper()
        st.query_params["token"] = st.session_state.fantoken
        st.rerun()
  st.stop()

# 5. Token in Firebase prüfen & individuelle Vereinsdaten laden
token = st.session_state.fantoken
verein_ref = db.reference(f"vereine/{token}")
verein_daten = verein_ref.get()

if not verein_daten:
  st.error(f"Der Fantoken **'{token}'** wurde nicht gefunden.")
  if st.button("Anderen Token eingeben"):
    st.session_state.fantoken = ""
    st.query_params.clear()
    st.rerun()
  st.stop()

# 6. White-Label-Branding anwenden
team_name = verein_daten.get("eigenerTeamName", "Mein Verein")
design = verein_daten.get("design", {})
primaerfarbe = design.get("primaerFarbe", "#0066CC")

st.markdown(
    f"<h1 style='color:{primaerfarbe};'>🏒 Spielanalyse: {team_name}</h1>",
    unsafe_allow_html=True,
)

with st.sidebar:
  st.caption(f"Aktiver Verein: **{team_name}**")
  if st.button("Verein wechseln"):
    st.session_state.fantoken = ""
    st.query_params.clear()
    st.rerun()

# 7. Spielplan des Vereins laden (fällt auf globalen Spielplan zurück, falls vereinsintern leer)
spielplan_roh = verein_daten.get("spielplan") or db.reference("spielplan").get()

if not spielplan_roh:
  st.error("Keine Spiele unter 'spielplan' in Firebase gefunden.")
  st.stop()

# Falls Firebase den Spielplan als Liste (0, 1, 2...) zurückgibt, in ein Dictionary umwandeln
if isinstance(spielplan_roh, list):
  spielplan = {
      f"spiel_{i}": eintrag
      for i, eintrag in enumerate(spielplan_roh)
      if eintrag is not None
  }
else:
  spielplan = spielplan_roh

  # Nur Spiele anzeigen, bei denen der eigene Verein (team_name) mitspielt
eigene_spiele = {
    m_id: s
    for m_id, s in spielplan.items()
    if team_name.lower() in s.get("heimTeam", "").lower()
    or team_name.lower() in s.get("gastTeam", "").lower()
}
if eigene_spiele:
  spielplan = eigene_spiele


# 8. Spiel im Seitenmenü auswählen
match_ids = list(spielplan.keys())
gewaehlte_id = st.sidebar.selectbox(
    "Spiel aus deinem Spielplan wählen:",
    options=match_ids,
    format_func=lambda m_id: (
        f"{spielplan[m_id].get('begegnung', m_id)}"
        f" ({spielplan[m_id].get('status', '')})"
    ),
)



spiel = spielplan[gewaehlte_id]
heim = spiel.get("heimTeam", "Heim")
gast = spiel.get("gastTeam", "Gast")
tore_heim = spiel.get("ergebnis_heim", "-")
tore_gast = spiel.get("ergebnis_gast", "-")
datum = spiel.get("spielzeit", "")[:10]

st.subheader(f"{heim}  {tore_heim} : {tore_gast}  {gast}")
st.caption(
    f"Spiel-ID: `{gewaehlte_id}` | Datum: {datum} | Status:"
    f" {spiel.get('status', '')}"
)

# 9. EINGABEFORMULAR: Neuen Schuss direkt in Firebase speichern
with st.expander("➕ Neuen Schuss / Tor für dieses Spiel eintragen", expanded=True):
  with st.form("schuss_formular", clear_on_submit=True):
    c1, c2, c3, c4 = st.columns(4)
    team_wahl = c1.selectbox("Team:", [heim, gast])
    drittel_neu = c2.selectbox("Drittel:", [1, 2, 3])
    ergebnis_neu = c3.selectbox("Ergebnis:", ["Tor", "Gehalten", "Vorbei"])
    spieler_neu = c4.text_input(
        "Spieler (z. B. #19 Müller):", placeholder="#19 Müller"
    )

    p1, p2 = st.columns(2)
    position_x = p1.slider(
        "Entfernung zum Tor (55 = Blaue Linie, 90 = Direkt vorm Tor):",
        55,
        91,
        82,
    )
    position_y = p2.slider(
        "Seite auf dem Eis (15 = Links, 50 = Mitte, 85 = Rechts):", 15, 85, 50
    )

    gesendet = st.form_submit_button("💾 Schuss in Firebase speichern")

    if gesendet:
      neuer_eintrag = {
          "team": team_wahl,
          "drittel": drittel_neu,
          "ergebnis": ergebnis_neu,
          "spieler": spieler_neu if spieler_neu.strip() else "Unbekannt",
          "x": position_x,
          "y": position_y,
      }
      db.reference(f"vereine/{token}/spielanalyse/{gewaehlte_id}").push(
          neuer_eintrag
      )
      st.success("Schuss erfolgreich in Firebase gespeichert!")
      st.rerun()

# 10. Echte Schüsse für genau dieses Spiel aus Firebase laden
gespeicherte_daten = db.reference(
    f"vereine/{token}/spielanalyse/{gewaehlte_id}"
).get()

if gespeicherte_daten:
  schuesse = pd.DataFrame(list(gespeicherte_daten.values()))
else:
  st.info(
      "Für dieses Spiel sind noch keine Schüsse gespeichert. Trag oben gleich"
      " den ersten Schuss ein!"
  )
  st.stop()

# Filter im Seitenmenü
drittel_wahl = st.sidebar.multiselect(
    "Drittel filtern:", options=[1, 2, 3], default=[1, 2, 3]
)
team_filter = st.sidebar.multiselect(
    "Team filtern:", options=[heim, gast], default=[heim, gast]
)

gefiltert = schuesse[
    (schuesse["drittel"].isin(drittel_wahl))
    & (schuesse["team"].isin(team_filter))
]

# 11. Kennzahlen anzeigen
tore = len(gefiltert[gefiltert["ergebnis"] == "Tor"])
gesamt = len(gefiltert)
quote = round((tore / gesamt * 100), 1) if gesamt > 0 else 0

col1, col2, col3 = st.columns(3)
col1.metric("Schüsse aufs Tor", gesamt)
col2.metric("Erzielte Tore", tore)
col3.metric("Schusseffizienz", f"{quote} %")

# 12. Grafisches Eishockeyfeld (Angriffsdrittel)
st.subheader("🎯 Schusskarte (Shot-Map Angriffsdrittel)")
fig, ax = plt.subplots(figsize=(8, 4))
ax.set_xlim(50, 100)
ax.set_ylim(0, 100)
ax.set_facecolor("#f0f8ff")

ax.axvline(92, color="red", linewidth=2)
torraum = patches.Wedge((92, 50), 6, 90, 270, color="#87cefa", alpha=0.5)
ax.add_patch(torraum)
ax.add_patch(
    patches.Circle((78, 25), 10, fill=False, color="red", linewidth=1.5)
)
ax.add_patch(
    patches.Circle((78, 75), 10, fill=False, color="red", linewidth=1.5)
)

farben = {"Tor": "green", "Gehalten": "orange", "Vorbei": "gray"}
for typ, gruppe in gefiltert.groupby("ergebnis"):
  ax.scatter(
      gruppe["x"],
      gruppe["y"],
      c=farben.get(typ, "blue"),
      label=typ,
      s=140,
      edgecolors="black",
      zorder=5,
  )

ax.legend(loc="upper left")
ax.set_xticks([])
ax.set_yticks([])
st.pyplot(fig)

# 13. Tabelle der Ereignisse
st.subheader("📋 Gespeichertes Schuss-Protokoll")
st.dataframe(
    gefiltert[["team", "drittel", "spieler", "ergebnis", "x", "y"]],
    use_container_width=True,
)
