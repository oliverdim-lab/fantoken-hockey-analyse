# Eishockey Spielanalyse-Tool (White-Label & Multi-Tenant)

Eine webbasierte, mandantenfähige Eishockey-Analyse-App auf Basis von **Python**, **Streamlit** und **Firebase Realtime Database**. Vereine können Schusspositionen, Tore und Schusseffizienz pro Spiel und Drittel erfassen und auf einer interaktiven Shot-Map auswerten.

---

## ✨ Kernfunktionen

- **White-Label & Mandantenfähigkeit (Multi-Tenancy):** Eine zentrale Codebasis bedient beliebig viele Vereine. Über einen individuellen **Fantoken** (entweder per Direkt-Link `?token=VEREIN-CODE` oder über die Startseite) lädt die App automatisch Vereinsname, Vereinsfarben, Spielplan und isolierte Analysedaten.
- **Strikte Datentrennung:** Alle Schuss- und Spieldaten werden in Firebase unter dem jeweiligen Mandantenpfad (`vereine/<TOKEN>/spielanalyse/`) gespeichert, sodass kein Verein die internen Daten eines anderen Vereins einsehen kann.
- **Automatischer Spielplan-Filter:** Das Tool erkennt anhand des Fantokens das eigene Team und filtert den Spielplan automatisch auf Partien mit eigener Beteiligung.
- **Interaktive Shot-Map & KPIs:** Echtzeit-Berechnung von Torschüssen, erzielten Toren und Schusseffizienz inklusive Filterung nach Drittel und Team.

---

## 🛠️ Tech-Stack

- **Frontend & App-Framework:** Python, Streamlit
- **Datenbank & Backend:** Google Firebase Realtime Database (`firebase-admin`)
- **Datenanalyse & Visualisierung:** Pandas, Matplotlib

---

## 🚀 Lokale Installation & Start

1. **Repository klonen:**
   ```bash
   git clone https://github.com/oliverdim-lab/fantoken-hockey-analyse.git
   
   cd fantoken-hockey-analyse
   ```

2. **Abhängigkeiten installieren:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Firebase-Zugangsdaten hinterlegen:**
   Lege deinen Firebase Service-Account-Schlüssel als `firebase-key.json` im Hauptverzeichnis ab *(wird durch `.gitignore` automatisch vom Git-Upload ausgeschlossen)*.

4. **App starten:**
   ```bash
   streamlit run hockey_analyse.py
   ```
   Zum Testen kann der Demo-Token `DEMO-2026` verwendet werden.

---

## 🔒 Sicherheitskonzept

- **Keine Secrets im Repository:** Zugangsdaten werden lokal über eine ignorierte `firebase-key.json` und im Cloud-Betrieb über `st.secrets` geladen.
- **Token-basierter Zugriff:** Vereine benötigen keine komplexe Passwortverwaltung, sondern greifen über ihren persönlichen Vereins-Link (`/?token=<FANT0KEN>`) direkt auf ihren geschützten Arbeitsbereich zu.
