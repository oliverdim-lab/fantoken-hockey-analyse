import json
import firebase_admin
from firebase_admin import credentials, db
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import io
from PIL import Image
from streamlit_image_coordinates import streamlit_image_coordinates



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
nur_lesen = st.query_params.get("mode", "").lower() == "view"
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
    f"<h1 style='color:{primaerfarbe};'>Spielanalyse: {team_name}</h1>",
    unsafe_allow_html=True,
)



with st.sidebar:
  st.caption(f"Aktiver Verein: **{team_name}**")
  if st.button("Verein wechseln"):
    st.session_state.fantoken = ""
    st.query_params.clear()
    st.rerun()

  # Nur im Trainer-Modus: Link für Spieler/Fans zum Kopieren anzeigen
  if not nur_lesen:
    st.divider()
    st.caption("📲 **Link für Spieler & Fans (Nur Lesen):**")
    spieler_link = (
        f"https://fantoken-hockey-analyse.streamlit.app/?token={token}&mode=view"
    )
    st.code(spieler_link, language=None)
    st.link_button(
         "📤 Per WhatsApp teilen", f"https://wa.me/?text={spieler_link.replace('&', '%26')}",
     )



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
tore_heim = spiel.get("toreHeim", spiel.get("ergebnis_heim", "-"))
tore_gast = spiel.get("toreGast", spiel.get("ergebnis_gast", "-"))
datum = spiel.get("spielzeit", "")[:10]

st.subheader(f"{heim}  {tore_heim} : {tore_gast}  {gast}")
st.caption(
    f"Spiel-ID: `{gewaehlte_id}` | Datum: {datum} | Status:"
    f" {spiel.get('status', '')}"
)

# 9. INTERAKTIVES EINGABEFORMULAR (nur im Trainer-Modus sichtbar!)
if nur_lesen:
  st.info(
      "👀 **Nur-Lese-Ansicht (Spieler- & Fan-Modus):** Du kannst alle"
      " Schusskarten filtern und als Instagram-Grafik herunterladen."
  )
else:
  st.subheader("🎯 Neuen Schuss direkt auf dem Eis anklicken")

  if "klick_x" not in st.session_state:
    st.session_state.klick_x = 82
  if "klick_y" not in st.session_state:
    st.session_state.klick_y = 50

  col_eis, col_form = st.columns([1.1, 1])

  with col_eis:
    st.caption(
        "👇 Tippe mit Maus oder Finger auf die Position, von wo geschossen"
        " wurde:"
    )
    auswahl_fig, ax_sel = plt.subplots(figsize=(3.5, 5), dpi=100)
    ax_sel.set_xlim(50, 100)
    ax_sel.set_ylim(0, 100)
    ax_sel.set_facecolor("#f0f8ff")
    ax_sel.set_aspect("equal")

    ax_sel.axvline(92, color="red", linewidth=2)
    ax_sel.add_patch(
        patches.Wedge((92, 50), 6, 90, 270, color="#87cefa", alpha=0.5)
    )
    ax_sel.add_patch(
        patches.Circle((78, 25), 10, fill=False, color="red", linewidth=1.5)
    )
    ax_sel.add_patch(
        patches.Circle((78, 75), 10, fill=False, color="red", linewidth=1.5)
    )

    ax_sel.scatter(
        [st.session_state.klick_x],
        [st.session_state.klick_y],
        c="#2563eb",
        s=220,
        marker="X",
        edgecolors="white",
        linewidths=1.5,
        zorder=10,
    )
    ax_sel.set_xticks([])
    ax_sel.set_yticks([])

    buf_sel = io.BytesIO()
    auswahl_fig.savefig(
        buf_sel, format="png", bbox_inches="tight", pad_inches=0
    )
    plt.close(auswahl_fig)
    buf_sel.seek(0)
    eis_bild = Image.open(buf_sel)

    klick = streamlit_image_coordinates(eis_bild, key="eis_klicker")
    if klick is not None:
      breite, hoehe = eis_bild.size
      neue_x = round(50 + (klick["x"] / breite) * 50)
      neue_y = round(100 - (klick["y"] / hoehe) * 100)
      if (
          neue_x != st.session_state.klick_x
          or neue_y != st.session_state.klick_y
      ):
        st.session_state.klick_x = max(51, min(99, neue_x))
        st.session_state.klick_y = max(1, min(99, neue_y))
        st.rerun()

  with col_form:
    with st.form("schuss_formular", clear_on_submit=True):
      st.markdown(
          f"**Gewählte Position:** `X = {st.session_state.klick_x}` | `Y ="
          f" {st.session_state.klick_y}`"
      )
      team_wahl = st.selectbox("Team:", [heim, gast])
      c1, c2 = st.columns(2)
      drittel_neu = c1.selectbox("Drittel:", [1, 2, 3])
      ergebnis_neu = c2.selectbox("Ergebnis:", ["Tor", "Gehalten", "Vorbei"])
      spieler_neu = st.text_input(
          "Spieler (z. B. #19 Müller):", placeholder="#19 Müller"
      )

      gesendet = st.form_submit_button(
          "💾 Schuss an dieser Position speichern", type="primary"
      )

      if gesendet:
        neuer_eintrag = {
            "team": team_wahl,
            "drittel": drittel_neu,
            "ergebnis": ergebnis_neu,
            "spieler": spieler_neu if spieler_neu.strip() else "Unbekannt",
            "x": st.session_state.klick_x,
            "y": st.session_state.klick_y,
        }
        db.reference(f"vereine/{token}/spielanalyse/{gewaehlte_id}").push(
            neuer_eintrag
        )
        st.success("Schuss gespeichert!")
        st.rerun()

# 10. Echte Schüsse inklusive Firebase-ID laden
gespeicherte_daten = db.reference(
    f"vereine/{token}/spielanalyse/{gewaehlte_id}"
).get()

if gespeicherte_daten:
  eintraege_liste = []
  for fb_id, werte in gespeicherte_daten.items():
    zeile = dict(werte)
    zeile["fb_id"] = fb_id
    eintraege_liste.append(zeile)
  schuesse = pd.DataFrame(eintraege_liste)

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
else:
  gefiltert = pd.DataFrame(
      columns=["fb_id", "team", "drittel", "spieler", "ergebnis", "x", "y"]
  )

# 11. Kennzahlen anzeigen
st.divider()
tore = len(gefiltert[gefiltert["ergebnis"] == "Tor"])
gesamt = len(gefiltert)
quote = round((tore / gesamt * 100), 1) if gesamt > 0 else 0

col1, col2, col3 = st.columns(3)
col1.metric("Schüsse aufs Tor", gesamt)
col2.metric("Erzielte Tore", tore)
col3.metric("Schusseffizienz", f"{quote} %")

# 12. Fertige Schusskarte (Shot-Map)
st.subheader("🗺️ Auswertung: Schusskarte")
fig, ax = plt.subplots(figsize=(3.5, 5))
ax.set_xlim(50, 100)
ax.set_ylim(0, 100)
ax.set_facecolor("#f0f8ff")
ax.set_aspect("equal")

ax.axvline(92, color="red", linewidth=2)
ax.add_patch(patches.Wedge((92, 50), 6, 90, 270, color="#87cefa", alpha=0.5))
ax.add_patch(
    patches.Circle((78, 25), 10, fill=False, color="red", linewidth=1.5)
)
ax.add_patch(
    patches.Circle((78, 75), 10, fill=False, color="red", linewidth=1.5)
)

farben = {"Tor": "green", "Gehalten": "orange", "Vorbei": "gray"}
if not gefiltert.empty:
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
st.pyplot(fig, width="content")

# 13. Schuss-Protokoll (Lösch-Button nur im Trainer-Modus!)
st.subheader("📋 Gespeichertes Schuss-Protokoll")
if not gefiltert.empty:
  for _, row in gefiltert.iterrows():
    c_info, c_del = st.columns([5, 1])
    c_info.write(
        f"**Drittel {row['drittel']}** | {row['team']} | **{row['spieler']}**"
        f" → *{row['ergebnis']}* (Pos: {row['x']}/{row['y']})"
    )
    if not nur_lesen:
      if c_del.button("🗑️", key=f"del_{row['fb_id']}", help="Eintrag löschen"):
        db.reference(
            f"vereine/{token}/spielanalyse/{gewaehlte_id}/{row['fb_id']}"
        ).delete()
        st.rerun()
else:
  st.caption("Noch keine Einträge für dieses Spiel gespeichert.")



# 14. 1-Klick Instagram-Bild-Export (1080x1080 px)
st.divider()
st.subheader("📸 Social-Media-Export (Instagram Post)")

# Quadratische Grafik im Instagram-Format erzeugen
insta_fig = plt.figure(figsize=(6, 6), dpi=180)  # 6 * 180 = 1080x1080 px
insta_fig.patch.set_facecolor("#0f172a")  # Moderner dunkler Hintergrund

# Kopfzeile mit Vereinsfarbe & Spielstand
insta_fig.text(
    0.5,
    0.93,
    team_name.upper(),
    color=primaerfarbe,
    fontsize=16,
    fontweight="bold",
    ha="center",
)
insta_fig.text(
    0.5,
    0.87,
    f"{heim}  {tore_heim} : {tore_gast}  {gast}",
    color="white",
    fontsize=14,
    fontweight="bold",
    ha="center",
)
insta_fig.text(
    0.5,
    0.83,
    f"Spieltag: {datum}  |  SHOT-MAP & STATISTIK",
    color="#94a3b8",
    fontsize=9,
    ha="center",
)

# Eisfläche in der Mitte zeichnen
ax_insta = insta_fig.add_axes([0.1, 0.25, 0.8, 0.52])
ax_insta.set_xlim(50, 100)
ax_insta.set_ylim(0, 100)
ax_insta.set_facecolor("#f0f8ff")
ax_insta.set_aspect("equal")  # Runde Bullykreise!

ax_insta.axvline(92, color="red", linewidth=2)
ax_insta.add_patch(
    patches.Wedge((92, 50), 6, 90, 270, color="#87cefa", alpha=0.5)
)
ax_insta.add_patch(
    patches.Circle((78, 25), 10, fill=False, color="red", linewidth=1.5)
)
ax_insta.add_patch(
    patches.Circle((78, 75), 10, fill=False, color="red", linewidth=1.5)
)

for typ, gruppe in gefiltert.groupby("ergebnis"):
  ax_insta.scatter(
      gruppe["x"],
      gruppe["y"],
      c=farben.get(typ, "blue"),
      label=typ,
      s=150,
      edgecolors="black",
      zorder=5,
  )

ax_insta.legend(loc="upper left", fontsize=8)
ax_insta.set_xticks([])
ax_insta.set_yticks([])

# KPI-Leiste unten (Schüsse, Tore, Quote)
insta_fig.text(
    0.22,
    0.14,
    f"{gesamt}",
    color="white",
    fontsize=18,
    fontweight="bold",
    ha="center",
)
insta_fig.text(0.22, 0.10, "SCHÜSSE", color="#94a3b8", fontsize=8, ha="center")

insta_fig.text(
    0.50,
    0.14,
    f"{tore}",
    color="#22c55e",
    fontsize=18,
    fontweight="bold",
    ha="center",
)
insta_fig.text(0.50, 0.10, "TORE", color="#94a3b8", fontsize=8, ha="center")

insta_fig.text(
    0.78,
    0.14,
    f"{quote} %",
    color="white",
    fontsize=18,
    fontweight="bold",
    ha="center",
)
insta_fig.text(0.78, 0.10, "EFFIZIENZ", color="#94a3b8", fontsize=8, ha="center")

# Dezent das eigene Branding unten einblenden
insta_fig.text(
    0.5,
    0.03,
    "Powered by FanToken Hockey Analytics",
    color="#64748b",
    fontsize=7,
    ha="center",
)

# Bild im Arbeitsspeicher als PNG speichern & Download-Button anbieten
buf = io.BytesIO()
insta_fig.savefig(buf, format="png", dpi=180)
plt.close(insta_fig)

st.download_button(
    label="⬇️ Instagram-Grafik (1080x1080 PNG) herunterladen",
    data=buf.getvalue(),
    file_name=f"shotmap_{token}_{gewaehlte_id}.png",
    mime="image/png",
    type="primary",
)

