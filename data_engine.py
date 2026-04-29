import pandas as pd
from datetime import datetime
import io

# Memoria volátil para los pedidos cargados
df_global = pd.DataFrame()

def process_excel(file_content: bytes):
    global df_global
    try:
        df_original = pd.read_excel(io.BytesIO(file_content))
        # Columnas requeridas según el historial de desarrollo
        cols_kpi = ['Nro documento', 'Fecha', 'Valor neto', 'Nombre vendedor']
        
        # Filtrado y limpieza
        df = df_original[[c for c in cols_kpi if c in df_original.columns]].copy()
        df['Nombre vendedor'] = df['Nombre vendedor'].astype(str).str.strip().str.upper()
        df['Valor neto'] = pd.to_numeric(df['Valor neto'], errors='coerce').fillna(0.0)
        df['Fecha'] = pd.to_datetime(df['Fecha'], errors='coerce')
        df = df.dropna(subset=['Fecha', 'Nombre vendedor'])
        
        # Unión incremental eliminando facturas duplicadas
        if not df_global.empty:
            df_global = pd.concat([df_global, df], ignore_index=True)
            df_global = df_global.drop_duplicates(subset=['Nro documento'], keep='last')
        else:
            df_global = df
            
        return True, f"Base de datos incremental actualizada. Registros totales: {len(df_global)}"
    except Exception as e:
        return False, f"Error en procesamiento: {str(e)}"

def get_vendedores():
    if df_global.empty: return []
    return sorted(df_global['Nombre vendedor'].unique().tolist())

def get_dashboard_data(vendedor: str, mes: int, semana: int, metas_por_semana: dict):
    if df_global.empty:
        return {"vendedor": vendedor, "semanas": [], "dias": [], "total_mes_vendido": 0}

    year = datetime.now().year
    # Filtro maestro del mes para el vendedor
    df_v = df_global[(df_global['Nombre vendedor'] == vendedor) & 
                     (df_global['Fecha'].dt.month == int(mes)) & 
                     (df_global['Fecha'].dt.year == year)]
    
    # Definición de rangos para el circuito mensual (4 semanas)
    start_date = pd.Timestamp(year, int(mes), 1)
    end_date = start_date + pd.offsets.MonthEnd(1)
    
    semanas_arr = []
    for s_num in range(1, 5):
        # Bloques de 7 días, excepto la última que cierra el mes
        r_start = start_date + pd.Timedelta(days=(s_num-1)*7)
        r_end = r_start + pd.Timedelta(days=6) if s_num < 4 else end_date
        
        if r_start > end_date: r_start = end_date
        
        vendido_sem = float(df_v[(df_v['Fecha'] >= r_start) & (df_v['Fecha'] <= r_end)]['Valor neto'].sum())
        meta_sem = float(metas_por_semana.get(s_num, 0.0))
        
        semanas_arr.append({
            "numero": s_num,
            "rango": f"{r_start.day} al {r_end.day}",
            "vendido": vendido_sem,
            "meta": meta_sem,
            "cumplimiento": (vendido_sem / meta_sem * 100) if meta_sem > 0 else 0.0
        })

    # Detalle Día a Día de la semana seleccionada
    dias_arr = []
    r_start_sel = start_date + pd.Timedelta(days=(int(semana)-1)*7)
    r_end_sel = r_start_sel + pd.Timedelta(days=6) if int(semana) < 4 else end_date
    
    dias_es = {'Monday': 'Lun', 'Tuesday': 'Mar', 'Wednesday': 'Mié', 'Thursday': 'Jue', 'Friday': 'Vie', 'Saturday': 'Sáb', 'Sunday': 'Dom'}
    
    curr = r_start_sel
    while curr <= r_end_sel and curr <= end_date:
        vendido_dia = float(df_v[df_v['Fecha'].dt.date == curr.date()]['Valor neto'].sum())
        dias_arr.append({
            "fecha": curr.strftime('%d/%m'),
            "dia_semana": dias_es.get(curr.strftime('%A'), curr.strftime('%a')),
            "vendido": vendido_dia
        })
        curr += pd.Timedelta(days=1)

    return {
        "total_mes_vendido": float(df_v['Valor neto'].sum()),
        "total_mes_meta": sum(metas_por_semana.values()),
        "semanas": semanas_arr,
        "dias": dias_arr,
        "semana_actual": semana
    }