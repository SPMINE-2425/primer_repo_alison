import pandas as pd
import re

df = pd.read_csv("datos/goleadores.csv")

def jugadores_info(nombre):
    """
    Devuelve la información de los jugadores.
    """
    df_copy = df.copy()  # Hacer una copia del DataFrame para evitar modificar el original
    df_copy['Player'] = df_copy['Player'].str.lower()  # Normalizar nombres de jugadores a minúsculas
    
    nombre = nombre.lower()  # Normalizar el nombre del jugador a minúsculas
    nombre = nombre.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("ñ", "n")  # Eliminar tildes
    nombre = nombre.replace(" ", "")  # Eliminar espacios en blanco
    nombre = re.sub(r'[^a-zA-Z]', '', nombre)  # Eliminar caracteres especiales
    df_copy['Player'] = df_copy['Player'].str.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("ñ", "n")  # Eliminar tildes en el DataFrame
    df_copy['Player'] = df_copy['Player'].str.replace(" ", "")  # Eliminar espacios en blanco en el DataFrame
    df_copy['Player'] = df_copy['Player'].str.replace(r'[^a-zA-Z]', '', regex=True)  # Eliminar caracteres especiales en el DataFrame

    # Filtrar el DataFrame por el nombre del jugador
    df_player = df_copy[df_copy['Player'].str.contains(nombre, case=False, regex=True)]

    if df_player.empty:
        return {"error": "Player not found"}
    # Convertir el DataFrame filtrado a un diccionario
    df_player = df.loc[df_player.index]
    
    
    df_player['Player'] = df_player['Player'].str.title()  # Formate
    
    df_player['Team'] = df_player['Team'].str.title()  # Formatear nombres de equipos

    df_player['Country'] = df_player['Country'].str.title()  # Formatear nombres de países
    df_player['Team Nationality'] = df_player['Team Nationality'].str.title()  # Formatear nombres de países
    df_player['Goals'] = df_player['Goals'].astype(int)  # Asegurarse de que los goles son enteros
    df_player['Penalty Goals'] = df_player['Penalty Goals'].astype(int)  # Asegurarse de que los goles de penalti son enteros
    df_player = df_player[['Player', 'Team', 'Country', 'Team Nationality', 'Goals', 'Penalty Goals']]

    return df_player.to_dict(orient='records')

