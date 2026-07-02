# Squad Builder & Tournament Simulator ⚽🏆

O aplicație web interactivă și dinamică dezvoltată în **Python (Flask)** și **SQLite3** care permite utilizatorilor să își creeze propria echipă ideală de fotbal utilizând jucători reali dintr-un API extern, iar ulterior să simuleze turnee eliminatorii complexe cu statistici detaliate generate în timp real.

---

### 🧠 Arhitectură și Funcționalități Complexe

* **Integrare dynamică cu API extern:** Aplicația consumă date în timp real de la `api.football-data.org` pentru a popula baza de date locală cu mii de jucători și echipe reale din top 5 ligi europene (Premier League, La Liga, Serie A, Bundesliga, Ligue 1).
* **Persistența Datelor (SQLite3):** Management riguros al datelor utilizând o bază de date relațională cu tabele indexate pentru jucători, echipe și formațiile salvate per utilizator (folosind constrângeri de tip `PRIMARY KEY` compus și `REPLACE INTO`).
* **Filtrare și Căutare Asincronă:** Sistem avansat de căutare a jucătorilor în baza de date cu suport pentru filtre multiple (nume, poziție generică/specifică, ligă, club) integrat prin endpoint-uri REST API (`/search_player`).
* **Algoritmi de Simulare și Matematică Stochastică:** 
  * Algoritm personalizat pentru simularea structurilor de tip bracket (`Optimi`, `Sferturi`, `Semifinale`, `Finală`).
  * Generare dinamică bazată pe probabilități pentru statistici de meci (posesie, șuturi pe poartă) și determinarea marcatorilor reali extrași din loturile echipelor.
* **Management-ul Sesiunilor:** Utilizarea mecanismului de `session` din Flask pentru a stoca starea antrenorului și numele echipei pe parcursul configurării rețelei de joc.

---

### 📂 Structura Fișierelor Recomandată

* `main.py` - Logica centrală a serverului Flask, definirea rutelor, configurarea API-ului, interogările SQL și motorul de simulare a turneelor[cite: 10].
* `squad_builder_final.db` - Baza de date SQLite3 generată automat la prima rulare[cite: 10].
* `templates/` - Folderul ce conține fișierele HTML (`index.html`, `create_team.html`, `tournament.html`) randate dinamic prin motorul Jinja2[cite: 10].

---

### ⚙️ Ghid de Instalare și Utilizare

#### 1. Instalarea Dependențelor
Asigură-te că ai instalat pachetul Flask și librăria de cereri HTTP:
```bash
pip install Flask requests
