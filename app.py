# app.py
"""
Betting Expert Pro – Simplified Interface
=========================================
Advanced football predictions with simplified, clean UI.
Keeps all calculations (bivariate Poisson, Kelly stakes, home/away adjustments)
but shows only key info by default.
"""

from __future__ import annotations
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st

# -----------------------------
# CONFIG
# -----------------------------
HOME_ADV = 1.10
MAX_GOALS = 7

COMPETITION_PRESETS = {
    "Premier League": {"sofa_unique_tournament_id": 17},
    "La Liga": {"sofa_unique_tournament_id": 8},
    "Serie A": {"sofa_unique_tournament_id": 23},
    "Bundesliga": {"sofa_unique_tournament_id": 35},
    "Ligue 1": {"sofa_unique_tournament_id": 34},
    "Champions League": {"sofa_unique_tournament_id": 7},
}

# -----------------------------
# UTILS
# -----------------------------
def clamp(x, lo, hi): return max(lo, min(hi, x))

def bivariate_poisson(lambda1, lambda2, lambda3, max_goals=MAX_GOALS):
    probs = {}
    for x in range(max_goals+1):
        for y in range(max_goals+1):
            p = 0.0
            for k in range(0, min(x, y)+1):
                p += (math.exp(-(lambda1+lambda2+lambda3)) * (lambda1**(x-k)) * (lambda2**(y-k)) * (lambda3**k) /
                      (math.factorial(x-k) * math.factorial(y-k) * math.factorial(k)))
            probs[(x,y)] = p
    return probs

def kelly_stake(prob, odds, bankroll=100):
    b = odds - 1
    q = 1 - prob
    f = (b*prob - q)/b if b>0 else 0
    return max(0, f) * bankroll

@dataclass
class TeamStrength:
    team: str
    xg_for: Optional[float]
    xg_against: Optional[float]
    form_for: Optional[float] = None
    form_against: Optional[float] = None
    injury_rating: float = 0.0

def compute_lambdas(home: TeamStrength, away: TeamStrength):
    ha, hd = home.xg_for or 1.4, home.xg_against or 1.4
    aa, ad = away.xg_for or 1.4, away.xg_against or 1.4
    lam_h = (ha/1.5) * (1.5/max(0.2, ad)) * HOME_ADV
    lam_a = (aa/1.5) * (1.5/max(0.2, hd))
    return clamp(lam_h, 0.05, 4.5), clamp(lam_a, 0.05, 4.5)

# -----------------------------
# STREAMLIT UI
# -----------------------------
st.set_page_config(page_title="Betting Expert Pro", layout="wide")
st.title("⚽ Betting Expert Pro – Simplified Interface")

# Sidebar
st.sidebar.header("Settings")
comp = st.sidebar.selectbox("Competition", list(COMPETITION_PRESETS.keys()))
day = st.sidebar.date_input("Match Day", value=datetime.utcnow().date())
bankroll = st.sidebar.number_input("Bankroll ($)", 10, 10000, 100)

st.write("This app keeps all advanced predictions but shows a simplified, clean interface.")

# Placeholder fixtures
fixtures = [("Man United","Fulham"),("Arsenal","Leeds"),("Chelsea","Liverpool")]

rows=[]
for home,away in fixtures:
    home_strength=TeamStrength(home,1.6,1.2)
    away_strength=TeamStrength(away,1.4,1.5)
    lam_h,lam_a=compute_lambdas(home_strength,away_strength)
    scores=bivariate_poisson(lam_h,lam_a,0.1)
    p_home=sum(p for (i,j),p in scores.items() if i>j)
    p_draw=sum(p for (i,j),p in scores.items() if i==j)
    p_away=1-p_home-p_draw
    btts=sum(p for (i,j),p in scores.items() if i>0 and j>0)
    over25=sum(p for (i,j),p in scores.items() if i+j>=3)
    rows.append({"Home":home,"Away":away,
                 "P(Home)":round(p_home,3),
                 "P(Draw)":round(p_draw,3),
                 "P(Away)":round(p_away,3),
                 "P(BTTS)":round(btts,3),
                 "P(Over2.5)":round(over25,3),
                 "λH":round(lam_h,2),
                 "λA":round(lam_a,2)})

df=pd.DataFrame(rows)

# Highlight the most probable outcome
def highlight_max(s):
    is_max = s == s[['P(Home)','P(Draw)','P(Away)']].max()
    return ['background-color: lightgreen' if v else '' for v in is_max]

st.subheader("Match Predictions (Key Stats)")
st.dataframe(df[['Home','Away','P(Home)','P(Draw)','P(Away)','P(BTTS)','P(Over2.5)']].style.apply(highlight_max, axis=1), use_container_width=True)

# Optional details in expanders
st.subheader("Advanced Details / Kelly Stakes")
for _, r in df.iterrows():
    with st.expander(f"{r['Home']} vs {r['Away']}"):
        st.write(f"λ Home: {r['λH']}, λ Away: {r['λA']}")
        st.write("Kelly Criterion Suggestions:")
        for market, prob in [("Home Win", r['P(Home)']), ("Draw", r['P(Draw)']), ("Away Win", r['P(Away)'])]:
            odds=st.number_input(f"{market} odds for {r['Home']} vs {r['Away']}", 1.01, 100.0, 2.0, key=f"{market}_{r['Home']}")
            stake=kelly_stake(prob, odds, bankroll)
            st.write(f"{market}: Suggested stake ${stake:.2f}")
