# soccer_dashboard.py

import os
import requests
import pandas as pd
import streamlit as st
from datetime import datetime, timezone
from dateutil import parser

# -----------------------
# Configuration
# -----------------------
API_BASE = "https://api.football-data.org/v4/competitions/"
LEAGUES = {
    "Premier League": "PL",
    "LaLiga": "PD",
    "Serie A": "SA",
    "Ligue 1": "FL1",
    "Bundesliga": "BL1",
}

# -----------------------
# Helper Functions
# -----------------------
def fetch_matches_for_competition(code: str, token: str):
    """Fetch matches for a given competition code."""
    headers = {"X-Auth-Token": token}
    url = f"{API_BASE}{code}/matches"
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.json().get("matches", [])

def matches_to_df(matches):
    """Convert API response to a clean DataFrame."""
    rows = []
    for m in matches:
        utc_date = m.get("utcDate")
        try:
            dt = parser.isoparse(utc_date)
        except Exception:
            dt = None
        home = m.get("homeTeam", {}).get("name", "")
        away = m.get("awayTeam", {}).get("name", "")
        rows.append({
            "datetime": dt,
            "Match": f"{home} vs {away}",
            "Home": home,
            "Away": away,
            "Matchday": m.get("matchday"),
            "Status": m.get("status"),
            "Competition": m.get("competition", {}).get("name", "")
        })
    return pd.DataFrame(rows)

def filter_remaining(df):
    """Keep only future matches."""
    now = datetime.now(timezone.utc)
    if "datetime" in df.columns:
        return df[df["datetime"] >= now].copy()
    return df

def label_rounds(df):
    """Label matches by round, sorted in ascending order."""
    df = df.copy()
    # Ensure numeric ordering for matchdays
    if "Matchday" in df.columns:
        df["MatchdayNum"] = pd.to_numeric(df["Matchday"], errors="coerce")
        df["Round"] = df["MatchdayNum"].apply(lambda x: f"Round {int(x)}" if pd.notna(x) else "Round ?")
        df = df.sort_values(["MatchdayNum", "datetime"], na_position="last")
    else:
        df = df.sort_values(["datetime"])
        df["Round"] = (df.groupby("Competition").cumcount() + 1).apply(lambda x: f"Round {x}")
    return df.reset_index(drop=True)

# -----------------------
# Streamlit App
# -----------------------
st.set_page_config(page_title="Soccer Group Dashboard", layout="wide")
st.title("⚽ Soccer Group Dashboard")

# Sidebar: API Key
st.sidebar.header("API Key & Friends")
api_key = os.getenv("FOOTBALL_DATA_API_KEY", "")
api_key_input = st.sidebar.text_input(
    "football-data.org API key",
    api_key,
    type="password",
    help="You can get a free key from https://www.football-data.org/"
)
if not api_key_input:
    st.sidebar.warning("⚠️ Please enter your API key to fetch match data.")
token = api_key_input.strip()

# -----------------------
# Sidebar: Friends Manager
# -----------------------
if "friends" not in st.session_state:
    st.session_state.friends = ["Nka", "Ncala", "Mesuli", "Tso", "Vuyo"]

st.sidebar.subheader("👥 Manage Players / Friends")

# Editable list of friends
edited_friends = st.sidebar.data_editor(
    pd.DataFrame({"Name": st.session_state.friends}),
    num_rows="dynamic",
    key="friends_editor",
    use_container_width=True,
)
st.session_state.friends = edited_friends["Name"].dropna().tolist()

# -----------------------
# Function to Show Each League Tab
# -----------------------
def show_league_tab(tab_obj, league_name, league_code):
    with tab_obj:
        st.header(f"🏆 {league_name}")
        if not token:
            st.error("Please provide your API key in the sidebar to load fixtures.")
            return

        try:
            matches = fetch_matches_for_competition(league_code, token)
        except Exception as e:
            st.error(f"Error fetching {league_name} ({league_code}): {e}")
            return

        if not matches:
            st.info("No matches found for this competition.")
            return

        df = matches_to_df(matches)
        df = filter_remaining(df)
        df = label_rounds(df)

        # Build editable table
        table = df[["Round", "Match", "datetime", "Status"]].copy()
        table["datetime"] = table["datetime"].dt.tz_convert(None).dt.strftime("%Y-%m-%d %H:%M")

        for f in st.session_state.friends:
            table[f] = ""

        table["Final Outcome"] = ""

        st.write(f"Enter your group predictions for **{league_name}** fixtures:")
        edited = st.data_editor(table, num_rows="fixed", use_container_width=True, key=f"editor_{league_code}")

        # Allow CSV download
        csv = edited.to_csv(index=False)
        st.download_button(
            f"⬇️ Download {league_name} Predictions",
            data=csv,
            file_name=f"{league_name.replace(' ','_')}_predictions.csv",
            mime="text/csv"
        )

# -----------------------
# Tabs for Each League
# -----------------------
tabs = st.tabs(list(LEAGUES.keys()))
for i, (name, code) in enumerate(LEAGUES.items()):
    show_league_tab(tabs[i], name, code)

# -----------------------
# Sidebar Notes
# -----------------------
st.sidebar.markdown("---")
st.sidebar.caption("This app uses the [football-data.org](https://www.football-data.org/) API.")
st.sidebar.caption("Each friend gets their own prediction column. You can rename or add more friends anytime.")
st.sidebar.caption("Rounds are sorted in ascending order automatically.")
