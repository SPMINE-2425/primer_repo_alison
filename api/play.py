# api/play.py
# Ejecuta: uvicorn api.play:app --reload

from typing import List, Dict, Any, Optional
import re
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# =========================
# Config
# =========================
CSV_PATH = "datos/goleadores.csv"
COL_PLAYER = "Player"
COL_TEAM = "Team"
COL_COUNTRY = "Country"
COL_GOALS = "Goals"

# =========================
# App
# =========================
app = FastAPI(
    title="API Goleadores (play)",
    version="1.1.0",
    description="API para estadísticas de goles con filtros y paginación",
)

# CORS (ajusta origins si quieres restringir)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # en prod, especifica dominios
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================
# Carga de datos
# =========================
try:
    df: pd.DataFrame = pd.read_csv(CSV_PATH)
except FileNotFoundError:
    df = pd.DataFrame(columns=[COL_PLAYER, COL_TEAM, COL_COUNTRY, COL_GOALS])

# Normalizaciones mínimas
if COL_GOALS in df.columns:
    df[COL_GOALS] = pd.to_numeric(df[COL_GOALS], errors="coerce").fillna(0).astype(int)
for c in [COL_PLAYER, COL_TEAM, COL_COUNTRY]:
    if c in df.columns:
        df[c] = df[c].fillna("").astype(str)

# =========================
# Utilidades
# =========================
def normalizar_texto(texto: str) -> str:    # tener una forma uniforme de comparar textos 
    # (jugadores, equipos, países) y permitir coincidencias parciales sin problemas de tildes/espacios.
    if not isinstance(texto, str):
        texto = "" if texto is None else str(texto)
    t = texto.lower()
    t = (
        t.replace("á", "a").replace("é", "e").replace("í", "i")
        .replace("ó", "o").replace("ú", "u").replace("ñ", "n")
    )
    t = t.replace(" ", "")
    t = re.sub(r"[^a-z]", "", t)
    return t

# columnas normalizadas para filtros
# columnas auxiliares precomputadas que aceleran filtros y búsquedas 
# (.str.contains) con los textos ya normalizados.
if COL_PLAYER in df.columns:
    df["_player_norm"] = df[COL_PLAYER].apply(normalizar_texto)
if COL_TEAM in df.columns:
    df["_team_norm"] = df[COL_TEAM].apply(normalizar_texto)
if COL_COUNTRY in df.columns:
    df["_country_norm"] = df[COL_COUNTRY].apply(normalizar_texto)

def need(cols: List[str]) -> None: # asegurar que antes de agrupar/filtrar existen las columnas requeridas (si no, devolvemos 500 explicando la causa).
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise HTTPException(status_code=500, detail=f"Faltan columnas: {missing}")

def apply_filters( #reusar la misma lógica de filtros en varios endpoints (DRY). Filtros tolerantes a variaciones de escritura.
    base: pd.DataFrame,
    country: Optional[str] = None,
    team: Optional[str] = None,
    min_goals: Optional[int] = None,
) -> pd.DataFrame:
    subset = base
    if country:
        q = normalizar_texto(country)
        subset = subset[subset["_country_norm"].str.contains(q, na=False)]
    if team:
        q = normalizar_texto(team)
        subset = subset[subset["_team_norm"].str.contains(q, na=False)]
    if (min_goals is not None) and (COL_GOALS in subset.columns):
        subset = subset[subset[COL_GOALS] >= int(min_goals)]
    return subset

def paginate(df_in: pd.DataFrame, limit: int, offset: int) -> pd.DataFrame: # paginación simple por slicing; útil para tops grandes o listados extensos.
    return df_in.iloc[offset: offset + limit]

# =========================
# Modelos
# =========================
class PlayerInfo(BaseModel):
    Player: str
    Team: str
    Country: str
    Goals: int

class GroupGoals(BaseModel):
    name: str
    goals: int

# =========================
# Endpoints
# =========================
# trazabilidad del DataFrame. Devuelven nombres de columnas, tipos (dtypes) y una muestra. 
# Muy útil en clase o debugging.

@app.get("/health", tags=["estado"])
def health():
    return {"status": "ok"}

@app.get("/", tags=["estado"])
def root():
    return {"message": "API play.py activa", "rows": len(df), "version": "1.1.0"}

@app.get("/meta/columns", tags=["meta"])
def meta_columns():
    return {
        "dataframe_name": "df",
        "columns": list(df.columns),
        "dtypes": {c: str(df[c].dtype) for c in df.columns},
    }

@app.get("/meta/sample", tags=["meta"])
def meta_sample(n: int = Query(5, ge=1, le=50)):
    return df.head(n).to_dict(orient="records")

# ===== Jugadores =====
# Qué hace: busca jugadores por nombre (o parte del nombre), sin tildes/espacios, y devuelve su info.
# Por qué así: .str.contains sobre _player_norm permite búsquedas flexibles (ej. “maria” encuentra “María Fernanda”).

@app.get("/players/{player_name}", response_model=List[PlayerInfo], tags=["jugadores"])
def player_info_path(player_name: str):
    need([COL_PLAYER])
    q = normalizar_texto(player_name)
    matches = df[df["_player_norm"].str.contains(q, na=False)]
    if matches.empty:
        raise HTTPException(status_code=404, detail="Player not found")
    cols = [c for c in [COL_PLAYER, COL_TEAM, COL_COUNTRY, COL_GOALS] if c in df.columns]
    return matches[cols].to_dict(orient="records")

# Para qué: misma búsqueda pero pasando el nombre como query param (?name=) en lugar de en el path.

@app.get("/players/search", response_model=List[PlayerInfo], tags=["jugadores"])
def player_info_query(name: str = Query(..., description="Nombre (o parte) del jugador")):
    return player_info_path(name)

# ===== Rankings =====

@app.get("/players/top", response_model=List[PlayerInfo], tags=["rankings"])
def top_players(
    n: int = Query(10, ge=1, le=1000),
    country: Optional[str] = None,
    team: Optional[str] = None,
    min_goals: Optional[int] = None,
    offset: int = Query(0, ge=0),
):
    need([COL_GOALS])
    cols = [c for c in [COL_PLAYER, COL_TEAM, COL_COUNTRY, COL_GOALS] if c in df.columns]
    subset = apply_filters(df, country=country, team=team, min_goals=min_goals)
    # sort por Goals desc y luego Player asc para empates estables
    ranked = subset.sort_values([COL_GOALS, COL_PLAYER], ascending=[False, True])
    ranked = paginate(ranked, limit=n, offset=offset)
    return ranked[cols].to_dict(orient="records")

# ===== País =====
# Qué hace: suma goles por país y devuelve el país con más goles (empates resueltos alfabéticamente).
@app.get("/players/country/top", tags=["país"])
def country_top():
    need([COL_COUNTRY, COL_GOALS])
    grouped = (
        df.groupby(COL_COUNTRY, dropna=False)[COL_GOALS]
        .sum()
        .reset_index()
        .sort_values([COL_GOALS, COL_COUNTRY], ascending=[False, True])
        .head(1)
    )
    return grouped.to_dict(orient="records")

# Qué hace: devuelve todos los países con su total de goles, ordenados y paginados.
@app.get("/players/goals/country", tags=["país"])
def goals_by_country(
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    need([COL_COUNTRY, COL_GOALS])
    grouped = (
        df.groupby(COL_COUNTRY, dropna=False)[COL_GOALS]
        .sum()
        .reset_index()
        .sort_values([COL_GOALS, COL_COUNTRY], ascending=[False, True])
    )
    grouped = paginate(grouped, limit=limit, offset=offset)
    return grouped.to_dict(orient="records")

# ===== Equipos =====
# Qué hace: totales de goles por equipo, ordenados desc por goles, con paginación.
@app.get("/players/goals/team", tags=["equipo"])
def goals_by_team(
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    need([COL_TEAM, COL_GOALS])
    grouped = (
        df.groupby(COL_TEAM, dropna=False)[COL_GOALS]
        .sum()
        .reset_index()
        .sort_values([COL_GOALS, COL_TEAM], ascending=[False, True])
    )
    grouped = paginate(grouped, limit=limit, offset=offset)
    return grouped.to_dict(orient="records")
