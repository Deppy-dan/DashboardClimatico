import dash
from dash import html, dcc
import dash_bootstrap_components as dbc
from dash_iconify import DashIconify
from dash.dependencies import Input, Output, State
import datetime
import pandas as pd
import numpy as np
import requests

# ----------------------------------------------------
# 🔗 CONEXÃO COM MONGODB LOCAL (COMENTADA)
# ----------------------------------------------------
# from pymongo import MongoClient
# client = MongoClient("mongodb://localhost:27017/")
# db = client["PrimeiroBanco"]
# ----------------------------------------------------

# ====================================================
# 🌎 OPENWEATHERMAP CONFIG AND FETCHING
# ====================================================

API_KEY = "5edc570fb7a5c76604ffb2ee88296033"
LAT, LON = -23.55, -46.63 # São Paulo, por exemplo

openweather_data = {}
openweather_icon_map = {
    'clear sky': 'lucide:sun',
    'few clouds': 'lucide:cloud-sun',
    'scattered clouds': 'lucide:cloud',
    'broken clouds': 'lucide:cloud-drizzle',
    'overcast clouds': 'lucide:cloudy',
    'shower rain': 'lucide:cloud-drizzle',
    'rain': 'lucide:cloud-rain',
    'thunderstorm': 'lucide:cloud-lightning',
    'snow': 'lucide:cloud-snow',
    'mist': 'lucide:fog',
    'light rain': 'lucide:cloud-rain-heavy',
    'moderate rain': 'lucide:cloud-rain-heavy',
    # Adicione mais mappings conforme necessário para a descrição em português
    'céu limpo': 'lucide:sun',
    'nuvens dispersas': 'lucide:cloud-sun',
    'chuva leve': 'lucide:cloud-rain-heavy',
}

try:
    url = f"https://api.openweathermap.org/data/2.5/weather?lat={LAT}&lon={LON}&appid={API_KEY}&units=metric&lang=pt_br"
    res = requests.get(url)
    data = res.json()

    if res.status_code == 200 and 'main' in data and 'weather' in data:
        temp = data['main']['temp']
        description = data['weather'][0]['description']
        # Mapeia tanto a descrição em inglês quanto em português (lowercase)
        icon_key = description.lower()
        
        openweather_data = {
            "temp": f"{temp:.0f}°C",
            "icon": openweather_icon_map.get(icon_key, 'lucide:cloud-question'), # Ícone padrão se não for mapeado
            "description": description.capitalize()
        }
        print(f"Dados OpenWeather: {openweather_data['temp']}, {openweather_data['description']}")
    else:
        print("Erro ao buscar dados do OpenWeather:", data)
except Exception as e:
    print(f"Exceção ao conectar com OpenWeather: {e}")

# ====================================================
# 📅 FUNÇÃO PARA DIAS DA SEMANA
# ====================================================

def get_day_name(days_ahead):
    """Retorna o nome do dia da semana (em Português) para 'days_ahead' dias no futuro."""
    today = datetime.datetime.now()
    future_date = today + datetime.timedelta(days=days_ahead)
    # 0=Segunda, 6=Domingo.
    day_names = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
    return day_names[future_date.weekday()]

# ====================================================
# 📦 CARREGAMENTO E PRÉ-PROCESSAMENTO DO CSV
# ====================================================

CSV_FILE = "dados_inmet2_mongo.csv"
df_diario = pd.DataFrame() 

try:
    # 1. Carregar o CSV usando pandas
    df_clima = pd.read_csv(CSV_FILE, sep=";", encoding="utf-8") 
    
    # 2. Renomear e limpar colunas
    df_clima.columns = df_clima.columns.str.strip() 
    
    if 'Data' in df_clima.columns: 
        df_clima['Data'] = df_clima['Data'].astype(str).str.strip() 
        
        # 3. Converter colunas para numérico (substituindo vírgulas por pontos)
        for col in df_clima.columns: 
            if col not in ['Data', 'Hora UTC']: 
                 # Substitui vírgulas por pontos e tenta converter para float para calcular a média
                 df_clima[col] = df_clima[col].astype(str).str.replace(',', '.', regex=False).apply(pd.to_numeric, errors='coerce') 
        
        # 4. Agrupa os dados por dia (média das horas)
        df_diario = df_clima.groupby('Data').mean(numeric_only=True).reset_index() 
        # O formato da coluna 'Data' aqui é 'DD/MM/AAAA'
    
    else:
        print(f"Erro: Coluna 'Data' não encontrada em {CSV_FILE}.") 
except FileNotFoundError: 
    print(f"ERRO: Arquivo {CSV_FILE} não encontrado. Certifique-se de rodar o script de conversão primeiro.") 
except Exception as e: 
    print(f"Erro ao processar o CSV: {e}") 

# ====================================================
# 📦 FUNÇÃO DE CONSULTA (COM MAPEAMENTO CORRIGIDO)
# ====================================================

def get_data_for_date(selected_date_str): 
    """
    Busca o registro climático para a data selecionada no DataFrame.
    """
    if df_diario.empty or not selected_date_str: 
        return None 

    try:
        # 1. Converter YYYY-MM-DD (Dash) para DD/MM/AAAA (Formato de busca no DataFrame)
        date_obj = datetime.datetime.strptime(selected_date_str, "%Y-%m-%d") 
        csv_date_str = date_obj.strftime("%d/%m/%Y") 
    except ValueError: 
        return None # Data inválida

    # 2. Busca no DataFrame
    doc = df_diario[df_diario['Data'] == csv_date_str].iloc[0] if not df_diario[df_diario['Data'] == csv_date_str].empty else None 
    
    if doc is not None: 
        
        # Função auxiliar para garantir que NaNs sejam retornados como None ou 'N/A'
        def safe_value(value): 
            return value if pd.notna(value) else 'N/A' 

        # Mapeamento CORRIGIDO com base nos nomes exatos do seu diagnóstico
        return {
            "temperatura_ar": safe_value(doc.get("TEMPERATURA DO AR - BULBO SECO. HORARIA (øC)")), 
            "umidade": safe_value(doc.get("UMIDADE RELATIVA DO AR. HORARIA (%)")), 
            "precipitacao": safe_value(doc.get("PRECIPITA\x80ÇO TOTAL. HORµRIO (mm)")), 
            "temperatura_orvalho": safe_value(doc.get("TEMPERATURA DO PONTO DE ORVALHO (øC)")), 
            "pressao_estacao": safe_value(doc.get("PRESSAO ATMOSFERICA AO NIVEL DA ESTACAO. HORARIA (mB)")) 
        }
    return None 

# ----------------------------------------------------
# 1. COMPONENTE CLIMATE CARD (Cards de Dados)
# ----------------------------------------------------
def climate_card(icon_name, title, value, unit, trend=None, description=None): 
    
    trend_map = {
        "up": ("lucide:arrow-up", "#10b981"), 
        "down": ("lucide:arrow-down", "#ef4444"), 
        "stable": ("lucide:arrow-right", "#9ca3af") 
    }
    
    trend_indicator = None 
    if trend in trend_map: 
        icon, color = trend_map[trend] 
        
        trend_indicator = html.Span(
            DashIconify(icon=icon, width=15, color=color), 
            className="p-1 rounded-full action-badge-small", 
            style={"backgroundColor": "hsl(120 25% 97%)"} 
        )

    is_numeric = isinstance(value, (float, int, np.number)) 
    display_value = f"{value:.1f}" if is_numeric else str(value) 

    return dbc.Card(
        dbc.CardBody([
            html.Div(className="d-flex justify-content-between align-items-start mb-3", children=[
                html.Div(
                    DashIconify(icon=icon_name, width=24, color="hsl(142 76% 36%)"), 
                    className="p-3 rounded-xl", 
                    style={"backgroundColor": "hsl(142 76% 36% / 0.1)"} 
                ),
                trend_indicator 
            ]),
            
            html.H3(title, className="text-sm font-medium mb-1"), 
            
            html.Div(className="d-flex align-items-baseline gap-1", children=[
                html.H1(display_value, className="card-title fs-3 fw-bold mb-0 climate-value-text"), 
                html.P(unit, className="lead fs-5 mb-0") if is_numeric else None 
            ]),
            
            html.P(description, className="card-text small mt-2") if description else None 
        ]),
        className="climate-card", 
    ) 

# ----------------------------------------------------
# 2. COMPONENTE CLIMATE INDICATOR (Entressafra incluída)
# ----------------------------------------------------
def climate_indicator(custom_icon, label, value, color, action=None): 
    """Cria um indicador de plantio/colheita/entressafra.""" 
    
    color_class = f"indicator-circle-{color}" 
    
    action_icon = None 
    if action == "plantar": 
        action_icon = DashIconify(icon="lucide:arrow-down", width=18, className="action-badge-icon") 
    elif action == "colher": 
        action_icon = DashIconify(icon="lucide:arrow-up", width=18, className="action-badge-icon") 
        
    action_div = html.Div(
        action_icon,
        className="position-absolute top-0 end-0 rounded-circle shadow p-1 action-badge", 
        style={"width": "32px", "height": "32px", "display": "flex", "alignItems": "center", "justifyContent": "center"} 
    ) if action_icon else None 

    if custom_icon.endswith((".png", ".jpg", ".jpeg", ".svg")): 
        icon_content = html.Img(
            src=custom_icon,
            style={"width": "70%", "height": "70%", "object-fit": "contain"} 
        )
    else:
        icon_content = DashIconify(icon=custom_icon, width=40, color="white") 

    return html.Div(className="text-center", children=[
        html.Div(className="position-relative", children=[
            html.Div(icon_content,
                     className=f"rounded-circle d-flex align-items-center justify-content-center p-3 {color_class}", 
                     style={"width": "100px", "height": "100px", "cursor": "pointer"}), 
            action_div 
        ]),
        html.P(label, className="small text-white mb-0"), 
        html.P(value, className="fw-bold text-white") 
    ])

# ----------------------------------------------------
# 3. COMPONENTE FORECAST CARD (72h) - Corrigido e Dinâmico
# ----------------------------------------------------
def forecast_72h_card():
    """Cria o card de previsão de 72h com dados dinâmicos da API e cálculo de datas."""
    
    # 1. Dados de HOJE (OpenWeatherMap)
    today_temp = openweather_data.get("temp", "N/A") 
    today_icon = openweather_data.get("icon", "lucide:cloud-question") 
    today_desc = openweather_data.get("description", "Sem dados da API.")

    # 2. Dados estáticos e dinâmicos
    forecast_data = [
        {
            "day": "Hoje", 
            "temp": today_temp, 
            "icon": today_icon, 
            "bg_class": "forecast-today",
            "description": today_desc
        },
        {
            "day": "Amanhã", 
            "temp": "N/A", # Conforme solicitação: N/A
            "icon": "lucide:cloud-off", 
            "bg_class": "forecast-tomorrow",
            "description": "Dados da API indisponíveis."
        },
        {
            "day": get_day_name(2), # Nome do dia da semana depois de amanhã
            "temp": "N/A", 
            "icon": "lucide:droplets", 
            "bg_class": "forecast-friday",
            "description": "Dados da API indisponíveis." # Descrição estática para exemplo
        },
    ]
    
    # Conteúdo de cada coluna
    cols = []
    for item in forecast_data:
        cols.append(
            dbc.Col(
                html.Div(className=f"text-center p-3 h-100 {item['bg_class']} forecast-day-column", children=[
                    html.P(item['day'], className="small text-white mb-1"),
                    DashIconify(icon=item['icon'], width=40, color="white", className="mb-2"),
                    html.P(item['temp'], className="fw-bold text-white mb-0 mt-2"),
                    html.P(item['description'], className="extra-small text-white mb-0 mt-1 d-none d-lg-block"), 
                ]),
                xs=4, sm=4, md=4, lg=4, # Força a divisão em 3 colunas iguais (1/3)
                className="p-0" # Remove o padding padrão da coluna para juntar os blocos
            )
        )

    return dbc.Card(
        dbc.CardBody([
            html.H5("Previsão Futura (72h)", className="card-title text-white fw-bold mb-2"),
            html.P("Modelo de projeção: OpenWeatherMap (Hoje) + Estático (Próximos Dias).", className="text-muted small mb-4"),
            
            # Container principal para a barra de previsão
            dbc.Row(className="g-0 rounded-lg overflow-hidden forecast-bar-container", children=cols)
        ]),
        className="p-0 border-0 shadow-lg forecast-card", 
        style={'backgroundColor': 'hsl(140 25% 12%)', 'borderRadius': '0.75rem'}
    )


# ----------------------------------------------------
# 4. LAYOUT PRINCIPAL (COM HEADER FIXO)
# ----------------------------------------------------

FARM_HERO_IMAGE = "/assets/farm-hero.jpg"
CORN_ICON_IMAGE = "/assets/corn-icon-v3.png"

app = dash.Dash(__name__,
                 external_stylesheets=[dbc.themes.DARKLY, 'custom_styles.css'],
                 suppress_callback_exceptions=True) 


max_date = datetime.date.today() 

app.layout = html.Div(className="main-app-container", children=[ 
    
    # NOVOS COMPONENTES PARA O NAVBAR DINÂMICO
    dcc.Location(id='url', refresh=False), 
    html.Div(id='dummy-output', style={'display': 'none'}), 
    
    # Header FIXO E DINÂMICO
    html.Header(
        id='main-header', # NOVO: ID para JavaScript
        className="p-3 mb-4", 
        style={
            'transition': 'background-color 0.3s ease-in-out, box-shadow 0.3s ease-in-out', 
            'position': 'fixed', # Congela a barra no topo
            'width': '100%', 
            'top': 0, 
            'zIndex': 1000, 
        },
        children=[
        dbc.Container(children=[ 
            dbc.Row(className="align-items-center justify-content-between", children=[ 
                dbc.Col(lg=6, children=[ 
                    html.Div(className="d-flex align-items-center gap-3", children=[ 
                        html.Div(DashIconify(icon="lucide:sprout", width=25, color="white"), className="p-2 rounded-lg", style={'backgroundColor': 'hsl(142 76% 46%)'}), 
                        html.Div([
                            html.H1("AgroClima", className="text-white fs-4 mb-0"), 
                            html.P("Dashboard INMET", className="text-muted small mb-0") 
                        ])
                    ])
                ]),
                dbc.Col(lg=6, className="text-end text-muted small", children=[ 
                    html.Span("Data Selecionada: ", className="d-none d-sm-inline"), 
                    html.Span(id='selected-date-display', className="text-white fw-bold") 
                ])
            ])
        ])
    ]),
    
    # Adicione uma DIV VAZIA para compensar a altura do Header fixo (evita que o Hero Section fique escondido)
    html.Div(style={'height': '80px'}), 
    
    # **********************************************
    # 2. Hero Section com Farm Visualization (DINÂMICO VIA CSV) - NOVO CÓDIGO AQUI!
    # **********************************************
    dbc.Container(className="py-5 pt-0", children=[
        html.Section([
            html.Div(className="text-center mb-5", children=[
                html.H2("Monitoramento Climático Inteligente", className="text-white fw-bold fs-1"),
                html.P("Dados em tempo real do INMET para otimizar seu plantio", className="text-muted lead")
            ]),

            # Imagem da fazenda com indicadores dinâmicos
            html.Div(className="position-relative rounded-3 overflow-hidden shadow-lg",
                     style={
                         "minHeight": "400px",
                         "backgroundColor": "transparent",
                         "marginBottom": "2rem"
                     },
                     children=[
                         html.Img(src="/assets/farm-hero.jpg",
                                  style={"width": "100%", "height": "auto", "display": "block", "borderRadius": "1rem"}),

                         # Contêiner dos indicadores dinâmicos (ID 'farm-indicators' é crucial para o callback)
                         html.Div(id="farm-indicators",
                                  className="position-absolute inset-0",
                                  style={"top": 0, "left": 0, "width": "100%", "height": "100%"})
                     ])
        ])
    ]),
    # **********************************************
    
    # SELEÇÃO DE DATA E CARDS DINÂMICOS
    dbc.Container(className="py-5 pt-0", children=[ 
        html.H3("Condições Atuais", className="text-white fw-bold mb-4"), 
        
        # Seletor de Data e Botão de Diagnóstico
        html.Div(className="d-flex align-items-center mb-5", children=[ 
            html.P("Escolha a Data da Consulta:", className="text-white lead mb-0 me-3"), 
            dcc.DatePickerSingle(
                id='date-selector', 
                min_date_allowed=datetime.date(2025, 1, 1), 
                max_date_allowed=max_date, 
                initial_visible_month=max_date, 
                date=datetime.date(2025, 1, 1), # Data que sabemos que existe no CSV
                display_format='DD/MM/YYYY', 
                style={'color': '#000', 'backgroundColor': 'white', 'borderRadius': '0.5rem', 'padding': '5px'} 
            ),
            # Botão de Diagnóstico
            dbc.Button(
                "Diagnóstico CSV", 
                id="open-mongodb-modal", 
                color="secondary", 
                outline=True, 
                className="ms-3 small" 
            )
        ]),

        # Modal de Diagnóstico
        dbc.Modal(
            [
                dbc.ModalHeader(dbc.ModalTitle("Diagnóstico de Consulta ao CSV/MongoDB")), 
                dbc.ModalBody(id="mongodb-query-output"), 
                dbc.ModalFooter(
                    dbc.Button("Fechar", id="close-mongodb-modal", className="ms-auto", n_clicks=0) 
                ),
            ],
            id="mongodb-modal", 
            centered=True, 
            is_open=False, 
        ),

        # Local onde os cards com dados do CSV serão renderizados
        html.Div(id='climate-cards-output', children=[ 
            html.Div(className="mt-5", children=[ 
                dbc.Spinner(color="success", children=[ 
                    html.P("Carregando dados...", className="text-muted mt-3") 
                ])
            ])
        ])
    ]),
    
    # Forecast Section (Atualizado com o novo forecast_72h_card)
    html.Section(className="py-5", style={'backgroundColor': 'hsl(140 20% 18%)'}, children=[
        dbc.Container(children=[
            html.H3("Previsão de temperatura", className="text-white fw-bold mb-4"),
            # NOVO CARD DE PREVISÃO
            forecast_72h_card() 
        ])
    ]),
    
    # Footer
    html.Footer(className="py-4 border-top", style={'backgroundColor': 'hsl(140 25% 12%)'}, children=[ 
        dbc.Container(className="text-center", children=[ 
            html.P("Dados fornecidos pelo INMET - Instituto Nacional de Meteorologia", className="small text-muted mb-0") 
        ])
    ])
])


# ===========================
# ⚙️ CALLBACK PARA ATUALIZAÇÃO DOS CARDS
# ===========================

@app.callback(
    [Output('climate-cards-output', 'children'),
     Output('selected-date-display', 'children')],
    [Input('date-selector', 'date')]
)
def update_cards_by_date(selected_date):
    
    display_date = "N/A" 
    if selected_date: 
        try:
            date_obj = datetime.datetime.strptime(selected_date, "%Y-%m-%d") 
            display_date = date_obj.strftime("%d/%m/%Y") 
        except:
            pass
            
    data = get_data_for_date(selected_date) 
    
    if df_diario.empty: 
        return (dbc.Alert("Erro: CSV não foi carregado corretamente. Verifique o console.", color="danger", className="mt-4"), display_date) 

    # Verifica se há dados e se o campo principal (temperatura) não é 'N/A'
    is_valid_data = data and data.get("temperatura_ar") != 'N/A'

    if not is_valid_data: 
        return (dbc.Alert(f"Nenhum dado climático completo encontrado no CSV para a data: {display_date}. Verifique se a data existe no arquivo.", color="warning", className="mt-4"), 
                 display_date)

    # Dados encontrados, renderiza os cards
    cards_layout = dbc.Row(className="g-4", children=[ 
        dbc.Col(lg=4, md=6, children=[ 
            climate_card("lucide:thermometer", "Temperatura do Ar", data.get("temperatura_ar", "N/A"), "°C", "up", "Valor médio") 
        ]),
        dbc.Col(lg=4, md=6, children=[ 
            climate_card("lucide:droplets", "Umidade Relativa", data.get("umidade", "N/A"), "%", "stable", "Umidade média do ar") 
        ]),
        dbc.Col(lg=4, md=6, children=[ 
            climate_card("lucide:cloud", "Precipitação", data.get("precipitacao", "N/A"), "mm", "down", "Média de precipitação") 
        ]),
        dbc.Col(lg=4, md=6, children=[ 
            climate_card("lucide:thermometer-sun", "Ponto de Orvalho", data.get("temperatura_orvalho", "N/A"), "°C", "stable", "Temperatura média do orvalho") 
        ]),
        dbc.Col(lg=4, md=6, children=[ 
            climate_card("lucide:gauge", "Pressão na Estação", data.get("pressao_estacao", "N/A"), "hPa", "up", "Pressão média") 
        ]),
        dbc.Col(lg=4, md=6, children=[ 
              # Card Fictício para completar o layout
            climate_card("lucide:wind", "Velocidade do Vento", 1.5, "m/s", "up", "Velocidade média horária") 
        ]),
    ])
    
    return cards_layout, display_date 


# ===========================
# ⚙️ CALLBACK PARA DIAGNÓSTICO DO CSV
# ===========================

@app.callback(
    [Output("mongodb-modal", "is_open"),
     Output("mongodb-query-output", "children")],
    [Input("open-mongodb-modal", "n_clicks"),
     Input("close-mongodb-modal", "n_clicks")],
    [State("mongodb-modal", "is_open"),
     State("date-selector", "date")]
)
def toggle_mongodb_modal(n1, n2, is_open, selected_date):
    
    if n1 or n2: 
        is_open = not is_open 
    
    if not is_open: 
        return is_open, html.P("Selecione uma data para realizar o diagnóstico.") 

    # --- Lógica de Diagnóstico ---
    csv_date_str = "N/A" 
    doc_found = "Não buscado" 
    
    if selected_date: 
        try:
            date_obj = datetime.datetime.strptime(selected_date, "%Y-%m-%d") 
            csv_date_str = date_obj.strftime("%d/%m/%Y") 
            
            # Realiza a busca no DataFrame
            doc_row = df_diario[df_diario['Data'] == csv_date_str] 

            if not df_diario.empty and not doc_row.empty: 
                doc = doc_row.iloc[0].to_dict() 
                
                # Renderiza o diagnóstico 
                doc_found = html.Div([
                    html.P("✅ Registro encontrado no CSV!", className="text-success"),
                    html.P("Assegure que os nomes das colunas (Ex: 'TEMPERATURA DO AR...') correspondem exatamente ao código.", className="text-muted small"),
                    html.Pre(str({k: v for k, v in doc.items() if pd.notna(v) and k in ['Data', 'PRECIPITA\x80ÇO TOTAL. HORµRIO (mm)']}), 
                              style={'backgroundColor': '#252525', 'padding': '10px', 'borderRadius': '5px', 'overflowX': 'scroll'})
                ])
            else:
                doc_found = html.P("❌ Nenhum registro encontrado com a data exata ou o CSV está vazio.", className="text-danger") 

        except ValueError: 
            csv_date_str = "Formato de data inválido do seletor." 
            doc_found = html.P("Erro ao formatar a data.", className="text-warning") 
        except Exception as e: 
            doc_found = html.P(f"Erro inesperado: {e}", className="text-warning") 


    output_content = [ 
        html.H5("String de Data para Busca no CSV:"), 
        html.P(f"'{csv_date_str}'", className="fw-bold text-info fs-4"), 
        html.H5("Status da Busca no DataFrame:"), 
        doc_found, 
        html.P("A busca usa a coluna 'Data' no formato DD/MM/AAAA. Verifique a saída da linha encontrada se estiver em 'N/A'.", className="small") 
    ]
    
    return is_open, output_content 


# ===============================================
# 🧠 FUNÇÕES E CALLBACK PARA O FARM VISUALIZATION
# ===============================================

# Função para decidir ações por cultura (com base nos dados do CSV)
def get_crop_action(temp, umidade, chuva):
    """Retorna recomendações de ação para cada cultura com base nos dados climáticos."""
    # Trata valores nulos/ausentes
    if any(v == 'N/A' or v is None for v in [temp, umidade, chuva]):
        return {"Milho": "entressafra", "Soja": "entressafra", "Feijão": "entressafra", "Trigo": "entressafra"}

    actions = {}

    # 🌽 Milho
    if 20 <= temp <= 30 and chuva > 2:
        actions["Milho"] = "plantar"
    elif temp < 25 and chuva < 1:
        actions["Milho"] = "colher"
    else:
        actions["Milho"] = "entressafra"

    # 🌱 Soja
    if 22 <= temp <= 32 and umidade > 60:
        actions["Soja"] = "plantar"
    elif temp < 28 and chuva < 1:
        actions["Soja"] = "colher"
    else:
        actions["Soja"] = "entressafra"

    # 🫘 Feijão
    if 18 <= temp <= 28 and 1 <= chuva <= 3:
        actions["Feijão"] = "plantar"
    elif temp < 25 and chuva < 1:
        actions["Feijão"] = "colher"
    else:
        actions["Feijão"] = "entressafra"

    # 🌾 Trigo
    if 10 <= temp <= 22 and 1 <= chuva <= 2:
        actions["Trigo"] = "plantar"
    elif temp < 20 and chuva < 1:
        actions["Trigo"] = "colher"
    else:
        actions["Trigo"] = "entressafra"

    return actions

# Callback para atualizar os ícones sobre a imagem conforme o CSV
@app.callback(
    Output('farm-indicators', 'children'),
    Input('date-selector', 'date')
)
def update_farm_indicators(selected_date):
    data = get_data_for_date(selected_date)
    
    # Se não houver dados válidos, retorna a mensagem
    if not data or data.get("temperatura_ar") == 'N/A':
        return html.P("Nenhum dado disponível para os indicadores de plantio.", className="text-muted", style={"position": "absolute", "top": "50%", "left": "50%", "transform": "translate(-50%, -50%)"})

    # Converte para float, se possível, para a lógica
    try:
        temp = float(data.get("temperatura_ar", 0))
        umid = float(data.get("umidade", 0))
        chuva = float(data.get("precipitacao", 0))
    except (ValueError, TypeError):
        return html.P("Dados de clima inválidos para o cálculo das ações.", className="text-muted", style={"position": "absolute", "top": "50%", "left": "50%", "transform": "translate(-50%, -50%)"})

    actions = get_crop_action(temp, umid, chuva)

    def get_color_and_action(action):
        if action == "plantar": return ("green", "plantar")
        elif action == "colher": return ("red", "colher")
        else: return ("grey", None)

    return html.Div([
        # 🌽 Milho - Posição: 20% Top, 15% Left
        html.Div(style={"position": "absolute", "top": "50%", "left": "23.5%"},
                 children=[climate_indicator(CORN_ICON_IMAGE,
                                             actions["Milho"].capitalize(),
                                             "Milho",
                                             *get_color_and_action(actions["Milho"]))]),

        # 🌱 Soja - Posição: 35% Top, 35% Left
        html.Div(style={"position": "absolute", "top": "35%", "left": "43.5%"},
                 children=[climate_indicator("lucide:sprout",
                                             actions["Soja"].capitalize(),
                                             "Soja",
                                             *get_color_and_action(actions["Soja"]))]),

        # 🌾 Trigo - Posição: 60% Top, 55% Left
        html.Div(style={"position": "absolute", "top": "63%", "left": "43.5%"},
                 children=[climate_indicator("lucide:wheat",
                                             actions["Trigo"].capitalize(),
                                             "Trigo",
                                             *get_color_and_action(actions["Trigo"]))]),

        # 🫘 Feijão - Posição: 70% Top, 80% Left
        html.Div(style={"position": "absolute", "top": "48%", "left": "63.5%"},
                 children=[climate_indicator("lucide:bean",
                                             actions["Feijão"].capitalize(),
                                             "Feijão",
                                             *get_color_and_action(actions["Feijão"]))])
    ])

# ===========================
# 🚀 CLIENTSIDE CALLBACK PARA NAVBAR FIXA E DINÂMICA
# ===========================

app.clientside_callback(
    """
    function(pathname) {
        // Esta função se executa uma vez na inicialização e configura o listener de scroll.
        
        window.onscroll = function() {
            var header = document.getElementById('main-header');
            
            // 50px de rolagem para disparar a mudança de estilo
            if (window.scrollY > 50) {
                header.classList.add('scrolled');
                header.classList.remove('transparent');
            } else {
                header.classList.remove('scrolled');
                header.classList.add('transparent');
            }
        };
        
        // Aplica o estado inicial 'transparent' para carregar corretamente
        var header = document.getElementById('main-header');
        if (header) {
            header.classList.add('transparent');
        }
        
        return null; // Retorno dummy
    }
    """,
    Output('dummy-output', 'children'),
    Input('url', 'pathname') # Dispara na carga da página
)


# ===========================
# ▶️ EXECUÇÃO LOCAL
# ===========================
if __name__ == '__main__':
    app.run(debug=True)