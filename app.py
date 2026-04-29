import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List
import pyodbc
from datetime import datetime
import data_engine

app = FastAPI()

# Cadena de conexión corregida para tu base de datos SQL Server
DB_CONN_STR = r"DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost\SQLEXPRESS;DATABASE=GestionPedidosDB;Trusted_Connection=yes;"

def get_db_connection():
    try:
        # Timeout de 5 segundos para evitar que el servidor se quede colgado si la DB no responde
        return pyodbc.connect(DB_CONN_STR, timeout=5)
    except Exception as e:
        print(f"Error de conexión a SQL Server: {e}")
        return None

class MetaLoteData(BaseModel):
    vendedores: List[str]
    meta: float
    semana: int
    mes: int

@app.get("/")
def serve_index():
    # Sirve el archivo HTML principal
    return FileResponse('index.html')

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    # Procesa el archivo Excel enviado desde el frontend
    content = await file.read()
    success, message = data_engine.process_excel(content)
    if not success:
        raise HTTPException(status_code=400, detail=message)
    return {"message": message, "vendedores": data_engine.get_vendedores()}

@app.post("/metas_lote")
async def assign_metas(data: MetaLoteData):
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar a SQL Server.")
    
    try:
        cursor = conn.cursor()
        for vendedor in data.vendedores:
            # Lógica UPSERT: Actualiza si existe la combinación Vendedor-Mes-Semana, si no inserta.
            cursor.execute("""
                IF EXISTS (SELECT 1 FROM ConfiguracionVendedores WHERE Vendedor = ? AND Mes = ? AND Semana = ?)
                    UPDATE ConfiguracionVendedores SET MetaSemanal = ?, UltimaActualizacion = GETDATE()
                    WHERE Vendedor = ? AND Mes = ? AND Semana = ?
                ELSE
                    INSERT INTO ConfiguracionVendedores (Vendedor, Mes, Semana, MetaSemanal, UltimaActualizacion)
                    VALUES (?, ?, ?, ?, GETDATE())
            """, (vendedor, data.mes, data.semana, data.meta, vendedor, data.mes, data.semana,
                  vendedor, data.mes, data.semana, data.meta))
        conn.commit()
        return {"status": "success", "message": "Metas guardadas correctamente en SQL Server."}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.get("/dashboard/{vendedor}")
async def get_dashboard(vendedor: str, mes: int = 4, semana: int = 1):
    conn = get_db_connection()
    metas_semanales = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
    
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT Semana, MetaSemanal FROM ConfiguracionVendedores WHERE Vendedor = ? AND Mes = ?", (vendedor, mes))
            for row in cursor.fetchall():
                # Llenamos el diccionario de metas con lo que hay en SQL
                num_sem = int(row[0])
                if num_sem in metas_semanales:
                    metas_semanales[num_sem] = float(row[1])
        finally:
            conn.close()
            
    # Obtenemos los datos procesados del motor de Pandas
    res = data_engine.get_dashboard_data(vendedor, mes, semana, metas_semanales)
    
    # Cálculo final del cumplimiento mensual global para el KPI
    meta_total_mes = res["total_mes_meta"]
    res["cumplimiento_mes"] = (res["total_mes_vendido"] / meta_total_mes * 100) if meta_total_mes > 0 else 0
    
    return res

# --- BLOQUE DE ARRANQUE DEL SERVIDOR ---
if __name__ == "__main__":
    print("\n-----------------------------------------------------")
    print("SISTEMA ACTIVO. HAZ CTRL+CLIC EN EL ENLACE ABAJO:")
    print("http://127.0.0.1:8000")
    print("-----------------------------------------------------\n")
    uvicorn.run(app, host="127.0.0.1", port=8000)