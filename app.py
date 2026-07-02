import sqlite3
import os
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, g
import random
import requests
from datetime import datetime
import time

app = Flask(__name__)
app.secret_key = 'squad_builder_secret_key'
DATABASE = 'squad_builder_final.db'

# --- CONFIGURARE API ---
API_KEY = "40cb8ca26b7341f397b44d877336fc28" 

# --- CONFIGURARE BAZĂ DE DATE ---
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                position TEXT NOT NULL,
                age INTEGER,
                team TEXT,
                image TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                league TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS lineups (
                coach_name TEXT,
                player_id INTEGER,
                position_slot TEXT,
                PRIMARY KEY (coach_name, position_slot)
            )
        ''')
        db.commit()

# --- HELPERE ---
def calculate_age(dob_str):
    if not dob_str: return 25 
    try:
        dob = datetime.strptime(dob_str, "%Y-%m-%d")
        today = datetime.today()
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    except:
        return 25

def map_position(api_pos):
    api_pos = str(api_pos).lower()
    if "goalkeeper" in api_pos: return "GK"
    if "defence" in api_pos or "back" in api_pos:
        if "centre" in api_pos: return "CB"
        if "left" in api_pos: return "LB"
        if "right" in api_pos: return "RB"
        return "CB"
    if "midfield" in api_pos:
        if "defensive" in api_pos: return "CDM"
        if "attacking" in api_pos: return "CAM"
        if "left" in api_pos: return "LM"
        if "right" in api_pos: return "RM"
        return "CM"
    if "offence" in api_pos or "forward" in api_pos or "winger" in api_pos:
        if "centre" in api_pos: return "ST"
        if "left" in api_pos: return "LW"
        if "right" in api_pos: return "RW"
        return "ST"
    return "CM"

# --- RUTA DE ACTUALIZARE ---
@app.route('/update_db_api')
def update_db_api():
    if API_KEY == "your_api_key_here":
        return "<h1>Eroare: Cheie API invalidă.</h1>"

    headers = {'X-Auth-Token': API_KEY}
    BASE_URL = "https://api.football-data.org/v4"
    
    leagues = {
        'PL': 'Premier League',
        'PD': 'La Liga',
        'SA': 'Serie A',
        'BL1': 'Bundesliga',
        'FL1': 'Ligue 1'
    }
    
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("DELETE FROM players")
    cursor.execute("DELETE FROM teams")
    cursor.execute("DELETE FROM sqlite_sequence WHERE name='players'")
    cursor.execute("DELETE FROM sqlite_sequence WHERE name='teams'")
    
    total_players = 0
    
    for league_code, league_name in leagues.items():
        print(f"Procesare {league_name}...")
        try:
            teams_response = requests.get(f"{BASE_URL}/competitions/{league_code}/teams", headers=headers)
            data = teams_response.json()
            
            if 'teams' not in data: continue
                
            teams = data['teams']
            for team in teams:
                team_name = team['name']
                cursor.execute("INSERT INTO teams (name, league) VALUES (?, ?)", (team_name, league_name))
                
                squad = team.get('squad', [])
                team_crest = team.get('crest') or ""
                
                for player in squad:
                    if player.get('role', 'PLAYER') == 'PLAYER':
                        p_name = player['name']
                        p_pos = map_position(player.get('position', 'Necunoscută'))
                        p_age = calculate_age(player.get('dateOfBirth'))
                        
                        cursor.execute('''
                            INSERT INTO players (name, position, age, team, image) 
                            VALUES (?, ?, ?, ?, ?)
                        ''', (p_name, p_pos, p_age, team_name, team_crest))
                        total_players += 1
            time.sleep(1)
        except Exception as e:
            print(f"Eroare la {league_name}: {e}")

    db.commit()
    return f"""
    <div style="font-family: sans-serif; text-align: center; padding: 50px;">
        <h1 style="color: #27ae60;">Baza de date a fost regenerată COMPLET!</h1>
        <p>Au fost importați <strong>{total_players}</strong> jucători.</p>
        <a href='/' style="display: inline-block; padding: 10px 20px; background: #0071e3; color: white; text-decoration: none; border-radius: 8px;">Înapoi la Aplicație</a>
    </div>
    """

# --- RUTE APLICAȚIE ---

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/', methods=['GET', 'POST'])
def index():
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute('SELECT count(*) FROM players')
        count = cursor.fetchone()[0]
    except:
        count = 0
    
    if request.method == 'POST':
        session['coach_name'] = request.form.get('nickname')
        session['team_name'] = request.form.get('team_name')
        return redirect(url_for('create_team'))
        
    return render_template('index.html', db_empty=(count == 0))

@app.route('/create-team')
def create_team():
    if 'coach_name' not in session: return redirect(url_for('index'))
    
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("""
        SELECT l.position_slot, p.id, p.name, p.image, p.position 
        FROM lineups l 
        JOIN players p ON l.player_id = p.id 
        WHERE l.coach_name = ?
    """, (session['coach_name'],))
    saved_lineup = {row['position_slot']: dict(row) for row in cursor.fetchall()}
    
    cursor.execute("SELECT DISTINCT league FROM teams ORDER BY league")
    leagues = [row['league'] for row in cursor.fetchall()]
    
    cursor.execute("SELECT name, league FROM teams ORDER BY name")
    teams_raw = cursor.fetchall()
    teams_by_league = {}
    for row in teams_raw:
        if row['league'] not in teams_by_league:
            teams_by_league[row['league']] = []
        teams_by_league[row['league']].append(row['name'])
    
    return render_template('create_team.html', 
                           coach=session['coach_name'], 
                           team_name=session['team_name'], 
                           saved_lineup=saved_lineup,
                           leagues=leagues,
                           teams_by_league=teams_by_league)

@app.route('/save_lineup', methods=['POST'])
def save_lineup():
    if 'coach_name' not in session: return jsonify({"status": "error"}), 403
    data = request.json
    db = get_db()
    cursor = db.cursor()
    
    if data['player_id'] == -1:
        cursor.execute("DELETE FROM lineups WHERE coach_name = ? AND position_slot = ?", 
                       (session['coach_name'], data['slot']))
    else:
        cursor.execute("REPLACE INTO lineups (coach_name, player_id, position_slot) VALUES (?, ?, ?)",
                       (session['coach_name'], data['player_id'], data['slot']))
    
    db.commit()
    return jsonify({"status": "success"})

@app.route('/search_player')
def search_player():
    query = request.args.get('q', '').lower()
    position_filter = request.args.get('pos', '').upper()
    league_filter = request.args.get('league', '')
    team_filter = request.args.get('team', '')
    
    db = get_db()
    cursor = db.cursor()
    
    sql = "SELECT p.* FROM players p JOIN teams t ON p.team = t.name WHERE lower(p.name) LIKE ?"
    params = [f'%{query}%']
    
    if position_filter and position_filter != 'ALL':
        if position_filter == "DEF": sql += " AND p.position IN ('CB', 'LB', 'RB', 'LWB', 'RWB')"
        elif position_filter == "MID": sql += " AND p.position IN ('CM', 'CDM', 'CAM', 'LM', 'RM')"
        elif position_filter == "FWD": sql += " AND p.position IN ('ST', 'CF', 'LW', 'RW')"
        else: 
            sql += " AND p.position = ?"
            params.append(position_filter)
            
    if league_filter and league_filter != 'ALL':
        sql += " AND t.league = ?"
        params.append(league_filter)
        
    if team_filter and team_filter != 'ALL':
        sql += " AND p.team = ?"
        params.append(team_filter)
        
    sql += " LIMIT 50"
    
    cursor.execute(sql, params)
    results = [dict(row) for row in cursor.fetchall()]
    return jsonify(results)

# --- LOGICĂ TURNEU ---

def get_scorers_from_squad(team_name, goals, all_squads):
    scorers = []
    squad = all_squads.get(team_name, [])
    if not squad:
        for _ in range(goals):
            scorers.append(f"Jucător {team_name} ({random.randint(1, 90)}')")
    else:
        for _ in range(goals):
            player_name = random.choice(squad)
            scorers.append(f"{player_name} ({random.randint(1, 90)}')")
    return scorers

def generate_match_stats(team_a, team_b, score_a, score_b, all_squads):
    if score_a > score_b: pos_a = random.randint(45, 65)
    elif score_b > score_a: pos_a = random.randint(35, 55)
    else: pos_a = 50
    pos_b = 100 - pos_a
    shots_a = score_a + random.randint(2, 8)
    shots_b = score_b + random.randint(2, 8)
    
    scorers = []
    scorers.extend(get_scorers_from_squad(team_a, score_a, all_squads))
    scorers.extend(get_scorers_from_squad(team_b, score_b, all_squads))
    
    return {"possession": [pos_a, pos_b], "shots": [shots_a, shots_b], "scorers": scorers}

def simulate_bracket(teams, my_team, all_squads):
    rounds = []
    current_round_teams = teams
    round_names = ["Optimi", "Sferturi", "Semifinale", "Finala"]
    
    if len(teams) == 32: round_names = ["16-imi", "Optimi", "Sferturi", "Semifinale", "Finala"]
    if len(teams) == 16: round_names = ["Optimi", "Sferturi", "Semifinale", "Finala"]
    if len(teams) == 8: round_names = ["Sferturi", "Semifinale", "Finala"]
    if len(teams) == 4: round_names = ["Semifinale", "Finala"]
    
    round_idx = 0
    while len(current_round_teams) > 1:
        matches = []
        next_round_teams = []
        for i in range(0, len(current_round_teams), 2):
            team_a = current_round_teams[i]
            if i + 1 >= len(current_round_teams):
                next_round_teams.append(team_a)
                continue
            team_b = current_round_teams[i+1]
            
            score_a = random.randint(0, 4)
            score_b = random.randint(0, 4)
            if team_a == my_team:
                if random.random() < 0.75: score_a = max(score_a, score_b) + random.randint(1, 2)
            elif team_b == my_team:
                if random.random() < 0.75: score_b = max(score_a, score_b) + random.randint(1, 2)
            while score_a == score_b:
                if random.random() > 0.5: score_a += 1
                else: score_b += 1
            
            winner = team_a if score_a > score_b else team_b
            next_round_teams.append(winner)
            matches.append({
                "team_a": team_a, "team_b": team_b, "score_a": score_a, "score_b": score_b,
                "winner": winner, "stats": generate_match_stats(team_a, team_b, score_a, score_b, all_squads)
            })
        rounds.append({"name": round_names[round_idx] if round_idx < len(round_names) else f"Runda {round_idx+1}", "matches": matches})
        current_round_teams = next_round_teams
        round_idx += 1
    return rounds, current_round_teams[0]

@app.route('/tournament', methods=['GET', 'POST'])
def tournament():
    if 'coach_name' not in session: return redirect(url_for('index'))
    
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT count(*) FROM lineups WHERE coach_name = ?", (session['coach_name'],))
    player_count = cursor.fetchone()[0]
    
    if player_count < 11:
        return redirect(url_for('create_team', error="incomplete_squad"))

    my_team = session.get('team_name', 'Echipa Mea')
    
    if request.method == 'POST':
        selected_teams = request.form.getlist('teams')
        tournament_name = request.form.get('tournament_name', 'Turneu Personalizat')
        tournament_size = int(request.form.get('tournament_size', 8))
        
        if my_team not in selected_teams: selected_teams.append(my_team)
        
        cursor.execute("SELECT name FROM teams")
        all_db_teams = [row['name'] for row in cursor.fetchall()]
        
        while len(selected_teams) < tournament_size:
            remaining = [t for t in all_db_teams if t not in selected_teams]
            if not remaining: break
            selected_teams.append(random.choice(remaining))
            
        if len(selected_teams) > tournament_size:
            others = [t for t in selected_teams if t != my_team]
            random.shuffle(others)
            selected_teams = [my_team] + others[:tournament_size-1]
            
        random.shuffle(selected_teams)
        
        all_squads = {}
        cursor.execute("""
            SELECT p.name FROM lineups l 
            JOIN players p ON l.player_id = p.id 
            WHERE l.coach_name = ?
        """, (session['coach_name'],))
        all_squads[my_team] = [row['name'] for row in cursor.fetchall()]
        
        placeholders = ','.join('?' for _ in selected_teams)
        cursor.execute(f"SELECT name, team FROM players WHERE team IN ({placeholders})", selected_teams)
        for row in cursor.fetchall():
            t_name = row['team']
            if t_name not in all_squads: all_squads[t_name] = []
            all_squads[t_name].append(row['name'])
            
        rounds, champion = simulate_bracket(selected_teams, my_team, all_squads)
        return render_template('tournament.html', rounds=rounds, champion=champion, my_team=my_team, mode="results", tournament_name=tournament_name)

    cursor.execute("SELECT name, league FROM teams ORDER BY league, name")
    teams_by_league = {}
    for row in cursor.fetchall():
        if row['league'] not in teams_by_league: teams_by_league[row['league']] = []
        teams_by_league[row['league']].append(row['name'])

    return render_template('tournament.html', teams_by_league=teams_by_league, my_team=my_team, mode="setup")

if __name__ == '__main__':
    if not os.path.exists(DATABASE): init_db()
    else: init_db()
    # Rulăm pe portul 5002 pentru a evita conflictele
    app.run(port=5002, debug=True)
