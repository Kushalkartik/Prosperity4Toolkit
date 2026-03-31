import streamlit as st
import pandas as pd
import json
import io
import subprocess
import numpy as np
import os
import sys
import re
import copy
import zipfile
import datetime
import plotly.graph_objects as go
from streamlit_lightweight_charts import renderLightweightCharts

# --- 0. STREAMLIT MEMORY NUKE ---
if 'app_version' not in st.session_state or st.session_state.app_version != 'v24_slick_stepper':
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.app_version = 'v24_slick_stepper'

# --- IMPORT OUR QUANT INDICATORS ---
from indicators import (calc_order_book_imbalance, calc_microprice, calc_z_score, 
                        calc_rolling_hurst, calc_rolling_volatility, calc_autocorrelation, 
                        calc_hurst_exponent, calc_volatility, calc_obv, calc_mfi, calc_cvd,
                        calc_ofi_fair_value, calc_kama, calc_kalman_filter, calc_tight_tracker)

# --- 1. CORE CONFIGURATION ---
st.set_page_config(layout="wide", page_title="Universal Quant Terminal")
st.title("📈 Prosperity Universal Quant Platform")

# --- 2. ADVANCED LOG PARSER (Scorched-Earth Sanitizer + Shadow Book) ---
@st.cache_data
def parse_data(file_content, filename=""):
    activities_df = pd.DataFrame()
    trades_list = []
    shadow_book_dict = {}
    
    try:
        if filename.endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(file_content)) as z:
                target_file = next((f for f in z.namelist() if f.endswith('.log')), None)
                if not target_file:
                    target_file = next((f for f in z.namelist() if f.endswith('.json')), None)
                
                if target_file:
                    file_content = z.read(target_file)
                    filename = target_file
                else:
                    return pd.DataFrame(), [], {}

        content = file_content.decode("utf-8") if isinstance(file_content, bytes) else file_content
        is_csv = filename.endswith('.csv')
        
        # --- BULLETPROOF SHADOW BOOK EXTRACTION ---
        for match in re.finditer(r'SHADOW_BOOK:(\d+):(\[.*?\])', content):
            try:
                ts = int(match.group(1))
                raw_json = match.group(2)
                clean_json = raw_json.replace('\\"', '"').replace("\\'", '"')
                orders = json.loads(clean_json)
                shadow_book_dict[ts] = orders
            except Exception:
                pass

        if is_csv:
            activities_df = pd.read_csv(io.StringIO(content), sep=";")
        else:
            try:
                data = json.loads(content)
                if isinstance(data, dict):
                    if "activitiesLog" in data:
                        activities_df = pd.read_csv(io.StringIO(data["activitiesLog"]), sep=";")
                    for key in ["tradeHistory", "trades"]:
                        if key in data:
                            th = data[key]
                            if isinstance(th, str):
                                try: trades_list = json.loads(th)
                                except: pass
                            elif isinstance(th, list):
                                trades_list = th
            except:
                pass

            if activities_df.empty:
                start_idx = content.find("day;timestamp;product;")
                if start_idx != -1:
                    end_idx = content.find("\n\nTrade History:", start_idx)
                    if end_idx == -1: end_idx = content.find("Trade History:", start_idx)
                    csv_content = content[start_idx:end_idx] if end_idx != -1 else content[start_idx:]
                    if csv_content.strip():
                        lines = [line for line in csv_content.strip().split('\n') if line.strip()]
                        header = lines[0].split(';')
                        max_cols = max(len(line.split(';')) for line in lines)
                        if max_cols > len(header): header.extend([f"extra_{i}" for i in range(max_cols - len(header))])
                        activities_df = pd.read_csv(io.StringIO("\n".join(lines)), sep=";", names=header, skiprows=1)

            if not trades_list:
                trade_idx = content.find("Trade History:")
                if trade_idx != -1:
                    json_str = content[trade_idx + len("Trade History:"):].strip()
                    fixed_json = re.sub(r',\s*}', '}', json_str)
                    fixed_json = re.sub(r',\s*]', ']', fixed_json)
                    try: trades_list = json.loads(fixed_json)
                    except: pass
                else:
                    match = re.search(r'\[\s*\{.*?"timestamp".*?"buyer".*?"seller".*?\}\s*\]', content, re.DOTALL)
                    if match:
                        try: trades_list = json.loads(match.group(0))
                        except: pass

        if not activities_df.empty:
            activities_df.columns = [str(c).strip().lower() for c in activities_df.columns]
            activities_df = activities_df.loc[:, ~activities_df.columns.duplicated()].copy()
            
            if 'timestamp' in activities_df.columns:
                activities_df['timestamp'] = pd.to_numeric(activities_df['timestamp'], errors='coerce')
                activities_df = activities_df.dropna(subset=['timestamp'])

        for col in ['mid_price', 'profit_and_loss', 'position', 'bid_price_1', 'ask_price_1', 'bid_volume_1', 'ask_volume_1']:
            if col in activities_df.columns: 
                activities_df[col] = pd.to_numeric(activities_df[col], errors='coerce')

        return activities_df, trades_list, shadow_book_dict
    except Exception as e:
        print(f"Parser Error: {e}")
        return pd.DataFrame(), [], {}

# --- 3. OHLC AGGREGATOR ---
def aggregate_to_ohlc(df, value_col, bin_size):
    if df is None or df.empty or 'timestamp' not in df.columns: 
        return pd.DataFrame()
    
    df = df.loc[:, ~df.columns.duplicated()].copy()
    df = df.sort_values('timestamp')
    df['bin_time'] = (df['timestamp'] // bin_size) * bin_size
    
    agg_dict = {'open': (value_col, 'first'), 'high': (value_col, 'max'), 'low': (value_col, 'min'), 'close': (value_col, 'last')}
    for col in ['bid_volume_1', 'ask_volume_1']:
        if col in df.columns: agg_dict[col] = (col, 'sum')
    for col in ['bid_price_1', 'ask_price_1', 'mid_price']:
        if col in df.columns: agg_dict[col] = (col, 'last')
    if 'position' in df.columns: agg_dict['position'] = ('position', 'last')
    if 'profit_and_loss' in df.columns: agg_dict['profit_and_loss'] = ('profit_and_loss', 'last')
    
    res = df.groupby('bin_time', as_index=False).agg(**agg_dict)
    
    if 'bin_time' in res.columns:
        res.rename(columns={'bin_time': 'timestamp'}, inplace=True)
    
    return res

# --- 4. UI: GLOBAL CONTROLS & SIDEBAR ---
st.sidebar.header("📁 Data Upload")
uploaded_file = st.sidebar.file_uploader("Upload Data (.csv, .log, .json, .zip)", type=["csv", "log", "json", "zip"])

if uploaded_file:
    df, manual_trades, manual_shadow = parse_data(uploaded_file.getvalue(), uploaded_file.name)
else:
    df, manual_trades, manual_shadow = pd.DataFrame(), [], {}
    
unique_assets = df['product'].unique().tolist() if not df.empty and 'product' in df.columns else []

st.sidebar.header("⏱️ Timeframe")
tf_options = {"Raw (1 Tick)": 100, "5 Ticks": 500, "10 Ticks": 1000, "20 Ticks": 2000, "50 Ticks": 5000, "100 Ticks": 10000}
selected_tf = st.sidebar.selectbox("Aggregation:", list(tf_options.keys()))
bin_size = tf_options[selected_tf]

base_tv_layout = {
    "layout": {"textColor": "#d1d4dc", "background": {"type": "solid", "color": "#131722"}},
    "grid": {"vertLines": {"color": "#2B2B43"}, "horzLines": {"color": "#2B2B43"}},
    "crosshair": {"mode": 0},
    "timeScale": {"timeVisible": True, "secondsVisible": True},
    "rightPriceScale": {"autoScale": True, "scaleMargins": {"top": 0.05, "bottom": 0.25}} 
}

tab_trend, tab_arb, tab_basket, tab_options, tab_backtest = st.tabs(["📊 Trend & Trades", "⚖️ Arbitrage", "🧺 Baskets", "📉 Options Matrix", "⚙️ Visual Backtest"])

# ==========================================
# MODULE 1: SINGLE ASSET & CLEAN CHARTING
# ==========================================
with tab_trend:
    if not df.empty and unique_assets:
        asset = st.selectbox("🎯 Target Asset:", unique_assets, key="manual_asset")
        raw_df = df[df['product'] == asset].copy()
        asset_df = aggregate_to_ohlc(raw_df, 'mid_price', bin_size)
        base_unix = 1767225600 
        
        if not asset_df.empty and 'timestamp' in asset_df.columns:
            asset_df['time'] = base_unix + (asset_df['timestamp'] / 100).astype(int)
            
            try: asset_df['zscore'] = calc_z_score(asset_df.get('close', pd.Series(dtype=float)), window=20)
            except: asset_df['zscore'] = 0.0
            asset_df['sma_50'] = asset_df.get('close', pd.Series(dtype=float)).rolling(50).mean().bfill()
            
            if 'custom_indicators' not in st.session_state:
                st.session_state.custom_indicators = {}
            
            base_overlays = ['Bot Trades', 'Strategy Signals', 'Hurst Line', 'OFI Fair Value', 'KAMA', 'Kalman Filter', 'Custom SMA', 'OBV', 'MFI']
            base_bottom = ['Volatility', 'CVD']
            
            avail_overlays = base_overlays + [k for k, v in st.session_state.custom_indicators.items() if v['type'] == 'Overlay']
            avail_bottom = base_bottom + [k for k, v in st.session_state.custom_indicators.items() if v['type'] == 'Bottom Pane']

            col_a, col_b = st.columns(2)
            selected_overlays = col_a.multiselect("📈 Select Chart Overlays:", avail_overlays, default=[])
            selected_bottom_panes = col_b.multiselect("📉 Select Bottom Panes:", avail_bottom, default=[])
            
            with st.expander("➕ Create Custom Indicator", expanded=False):
                with st.form("custom_ind_form"):
                    st.markdown("Write Python code to compute your indicator. Use `df` as the input DataFrame. Assign the final Pandas Series to a variable named `result`.")
                    c1, c2, c3 = st.columns([3, 2, 1])
                    ci_name = c1.text_input("Indicator Name", placeholder="e.g., EMA 20")
                    ci_type = c2.radio("Display Type:", ["Overlay", "Bottom Pane"], horizontal=True)
                    ci_color = c3.color_picker("Line Color", "#00E676")
                    ci_code = st.text_area("Python Logic:", value="result = df['close'].rolling(20).mean()")
                    
                    if st.form_submit_button("Save Custom Indicator"):
                        if ci_name:
                            st.session_state.custom_indicators[ci_name] = {
                                "type": ci_type,
                                "code": ci_code,
                                "color": ci_color
                            }
                            st.success(f"Added '{ci_name}'! You can now select it from the dropdown menus above.")
                            st.rerun()

            st.markdown("---")

            candle_data = []
            all_markers = []

            for index, row in asset_df.iterrows():
                t = int(row.get('time', 0))
                o, h, l, c = row.get('open', 0), row.get('high', 0), row.get('low', 0), row.get('close', 0)
                z = row.get('zscore', 0.0)
                sma_50 = row.get('sma_50', c)
                is_green = c >= o
                candle_color = "rgba(38, 166, 154, 1)" if is_green else "rgba(239, 83, 80, 1)"

                if 'Strategy Signals' in selected_overlays:
                    if c > sma_50 and z < -1.5 and is_green:
                        all_markers.append({"time": t, "position": "belowBar", "color": "#00BCD4", "shape": "arrowUp", "text": "BUY DIP"})
                    elif c < sma_50 and z > 1.5 and not is_green:
                        all_markers.append({"time": t, "position": "aboveBar", "color": "#E91E63", "shape": "arrowDown", "text": "SHORT RIP"})

                candle_data.append({"time": t, "open": o, "high": h, "low": l, "close": c, "color": candle_color, "wickColor": candle_color, "borderColor": candle_color})

            if 'Bot Trades' in selected_overlays and st.session_state.get('bt_trades'):
                marker_dict = {}
                for trade in st.session_state.bt_trades:
                    if trade.get('symbol') == asset:
                        t_time = base_unix + int(trade.get('timestamp', 0) / 100)
                        qty = trade.get('quantity', 0)
                        if t_time not in marker_dict: marker_dict[t_time] = {'b': 0, 's': 0}
                        if trade.get('buyer') == "SUBMISSION": marker_dict[t_time]['b'] += qty
                        elif trade.get('seller') == "SUBMISSION": marker_dict[t_time]['s'] += qty
                        
                for t_time, data in marker_dict.items():
                    if data['b'] > 0: all_markers.append({"time": t_time, "position": "belowBar", "color": "#00FF00", "shape": "arrowUp", "text": f"B {data['b']}"})
                    if data['s'] > 0: all_markers.append({"time": t_time, "position": "aboveBar", "color": "#FF0000", "shape": "arrowDown", "text": f"S {data['s']}"})

            all_markers = sorted(all_markers, key=lambda x: x['time'])

            main_layout = copy.deepcopy(base_tv_layout)
            main_layout["height"] = 550
            candle_series = {"type": "Candlestick", "data": candle_data, "options": {"borderVisible": True}}
            if len(all_markers) > 0: candle_series["markers"] = all_markers
            
            series_list_main = [candle_series]

            if 'Hurst Line' in selected_overlays:
                try: asset_df['rolling_hurst'] = calc_rolling_hurst(asset_df['close'], window=100)
                except: asset_df['rolling_hurst'] = 0.5
                hurst_data = asset_df.dropna(subset=['rolling_hurst'])[['time', 'rolling_hurst']].rename(columns={'rolling_hurst': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": hurst_data, "options": {"color": "#FF9800", "lineWidth": 2, "title": "Hurst (>0.5 Trend)", "priceScaleId": "hurst_scale", "scaleMargins": {"top": 0.8, "bottom": 0}}})

            if 'OFI Fair Value' in selected_overlays:
                asset_df['ofi_fv'] = calc_ofi_fair_value(asset_df, lookback=3)
                ofi_data = asset_df.dropna(subset=['ofi_fv'])[['time', 'ofi_fv']].rename(columns={'ofi_fv': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": ofi_data, "options": {"color": "#E91E63", "lineWidth": 2, "title": "OFI Fair Value"}})

            if 'KAMA' in selected_overlays:
                asset_df['kama'] = calc_kama(asset_df['close'], window=10)
                kama_data = asset_df.dropna(subset=['kama'])[['time', 'kama']].rename(columns={'kama': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": kama_data, "options": {"color": "#FFEB3B", "lineWidth": 2, "title": "KAMA (Adaptive)"}})

            if 'Kalman Filter' in selected_overlays:
                asset_df['kalman'] = calc_kalman_filter(asset_df['close'])
                kalman_data = asset_df.dropna(subset=['kalman'])[['time', 'kalman']].rename(columns={'kalman': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": kalman_data, "options": {"color": "#00E676", "lineWidth": 2, "title": "Kalman Filter"}})

            if 'Custom SMA' in selected_overlays:
                asset_df['tight_tracker'] = calc_tight_tracker(asset_df['close'], threshold=1.5, max_spike_duration=2) 
                sma_data = asset_df.dropna(subset=['tight_tracker'])[['time', 'tight_tracker']].rename(columns={'tight_tracker': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": sma_data, "options": {"color": "#FFFFFF", "lineWidth": 2, "title": "Tight Snap-Tracker"}})

            if 'OBV' in selected_overlays:
                asset_df['obv'] = calc_obv(asset_df)
                obv_data = asset_df.dropna(subset=['obv'])[['time', 'obv']].rename(columns={'obv': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": obv_data, "options": {"color": "#2196F3", "lineWidth": 2, "title": "OBV (On-Balance Volume)", "priceScaleId": "obv_scale"}})

            if 'MFI' in selected_overlays:
                asset_df['mfi'] = calc_mfi(asset_df, window=14)
                mfi_data = asset_df.dropna(subset=['mfi'])[['time', 'mfi']].rename(columns={'mfi': 'value'}).to_dict('records')
                series_list_main.append({"type": "Line", "data": mfi_data, "options": {"color": "#00BCD4", "lineWidth": 2, "title": "MFI (Money Flow Index)", "priceScaleId": "mfi_scale"}})

            for ind in selected_overlays:
                if ind in st.session_state.custom_indicators:
                    conf = st.session_state.custom_indicators[ind]
                    local_vars = {'df': asset_df.copy(), 'pd': pd, 'np': np}
                    try:
                        exec(conf['code'], globals(), local_vars)
                        if 'result' in local_vars:
                            asset_df[ind] = local_vars['result']
                            custom_data = asset_df.dropna(subset=[ind])[['time', ind]].rename(columns={ind: 'value'}).to_dict('records')
                            series_list_main.append({"type": "Line", "data": custom_data, "options": {"color": conf['color'], "lineWidth": 2, "title": ind, "priceScaleId": f"custom_{ind}"}})
                    except Exception as e:
                        st.error(f"Error compiling custom overlay '{ind}': {e}")

            bottom_panes = []

            if 'Volatility' in selected_bottom_panes:
                try: asset_df['rolling_vol'] = calc_rolling_volatility(asset_df['close'], window=100)
                except: asset_df['rolling_vol'] = 0.0
                vol_data = asset_df.dropna(subset=['rolling_vol'])[['time', 'rolling_vol']].rename(columns={'rolling_vol': 'value'}).to_dict('records')
                bottom_panes.append({"type": "Histogram", "data": vol_data, "options": {"color": "#9C27B0", "title": "Volatility", "priceFormat": {"type": "volume"}}})

            if 'CVD' in selected_bottom_panes:
                asset_df['cvd'] = calc_cvd(asset_df)
                cvd_data = asset_df.dropna(subset=['cvd'])[['time', 'cvd']].rename(columns={'cvd': 'value'}).to_dict('records')
                bottom_panes.append({"type": "Area", "data": cvd_data, "options": {"lineColor": "#FF9800", "topColor": "rgba(255, 152, 0, 0.3)", "bottomColor": "rgba(255, 152, 0, 0.0)", "title": "CVD (Cumulative Vol Delta)"}})

            for ind in selected_bottom_panes:
                if ind in st.session_state.custom_indicators:
                    conf = st.session_state.custom_indicators[ind]
                    local_vars = {'df': asset_df.copy(), 'pd': pd, 'np': np}
                    try:
                        exec(conf['code'], globals(), local_vars)
                        if 'result' in local_vars:
                            asset_df[ind] = local_vars['result']
                            custom_data = asset_df.dropna(subset=[ind])[['time', ind]].rename(columns={ind: 'value'}).to_dict('records')
                            bottom_panes.append({"type": "Line", "data": custom_data, "options": {"color": conf['color'], "lineWidth": 2, "title": ind}})
                    except Exception as e:
                        st.error(f"Error compiling custom pane '{ind}': {e}")

            num_panes = len(bottom_panes)
            if num_panes > 0:
                pane_height = 0.15 
                main_layout["height"] = 550 + (num_panes * 120) 
                main_bottom_margin = (num_panes * pane_height) + 0.05
                main_layout["rightPriceScale"]["scaleMargins"] = {"top": 0.05, "bottom": min(0.9, main_bottom_margin)}
                
                for i, pane in enumerate(bottom_panes):
                    top_margin = 1.0 - (num_panes - i) * pane_height
                    bottom_margin = (num_panes - i - 1) * pane_height
                    pane["options"]["priceScaleId"] = f"bottom_scale_{i}"
                    pane["options"]["scaleMargins"] = {"top": top_margin + 0.02, "bottom": bottom_margin}
                    series_list_main.append(pane)

            charts_to_render = [{"chart": main_layout, "series": series_list_main}]
            dynamic_key = f"trend_tv_{hash(tuple(selected_overlays))}_{hash(tuple(selected_bottom_panes))}"
            renderLightweightCharts(charts_to_render, key=dynamic_key)


# ==========================================
# MODULE 5: THE STATE-SAFE BACKTESTER
# ==========================================
with tab_backtest:
    st.subheader("Execution Engine & Results")
    
    bt_mode = st.radio("Data Source:", ["Visualize Uploaded Log (Platform)", "Run Local Backtest (Custom Engine)"], horizontal=True)

    if 'bt_executed' not in st.session_state:
        st.session_state.bt_executed = False
        st.session_state.bt_df = pd.DataFrame()
        st.session_state.bt_trades = []
        st.session_state.bt_shadow = {}
        st.session_state.bt_target = ""
        st.session_state.bt_stdout = ""

    if bt_mode == "Run Local Backtest (Custom Engine)":
        bot_folder = "bot"
        bot_files = [f for f in os.listdir(bot_folder) if f.endswith(".py")] if os.path.exists(bot_folder) else []
        data_folder = "data"
        data_options = []
        
        if os.path.exists(data_folder):
            for item in os.listdir(data_folder):
                item_path = os.path.join(data_folder, item)
                if os.path.isdir(item_path):
                    data_options.append({"label": f"📁 {item} (Run All Days)", "type": "folder", "name": item})
                    for file in os.listdir(item_path):
                        if file.endswith(".csv") and file.startswith("prices_"):
                            match = re.search(r'round_(\d+)_day_(-?\d+)', file)
                            if match:
                                r_num, d_num = match.groups()
                                data_options.append({"label": f"📄 {item} / Day {d_num} Only", "type": "file", "round": r_num, "day": d_num})

        col1, col2 = st.columns(2)
        selected_bot = col1.selectbox("🤖 Select Algorithm:", bot_files, key="bt_bot_select") if bot_files else None
        selected_data = col2.selectbox("📊 Select Data Target:", data_options, format_func=lambda x: x["label"], key="bt_data_select") if data_options else None

        if st.button("🚀 Execute Local Trade Simulation", use_container_width=True):
            if selected_bot and selected_data:
                with st.spinner("Compiling and executing against C++ engine..."):
                    try:
                        bot_path = os.path.abspath(os.path.join(bot_folder, selected_bot))
                        master_data_path = os.path.abspath(data_folder)
                        
                        if selected_data["type"] == "folder":
                            match = re.search(r'\d+', selected_data["name"])
                            target_arg = match.group() if match else "0"
                        else:
                            target_arg = f"{selected_data['round']}-{selected_data['day']}"
                        cmd_string = f'"{sys.executable}" custom_bt.py "{bot_path}" {target_arg} --data "{master_data_path}"'
                        result = subprocess.run(cmd_string, shell=True, capture_output=True, text=True)
                        
                        if result.returncode == 0:
                            log_dirs = ['.', 'backtests', 'logs']
                            log_files = []
                            for d in log_dirs:
                                if os.path.exists(d): log_files.extend([os.path.join(d, f) for f in os.listdir(d) if f.endswith('.log')])
                                    
                            if log_files:
                                latest_log = max(log_files, key=os.path.getmtime)
                                with open(latest_log, 'rb') as f: log_content = f.read()
                                
                                parsed_df, parsed_trades, parsed_shadow = parse_data(log_content, filename="local_engine.log")
                                
                                st.session_state.bt_executed = True
                                st.session_state.bt_df = parsed_df
                                st.session_state.bt_trades = parsed_trades
                                st.session_state.bt_shadow = parsed_shadow
                                st.session_state.bt_target = target_arg
                                st.session_state.bt_stdout = result.stdout
                            else:
                                st.error("Execution completed, but no .log file found.")
                        else:
                            st.session_state.bt_executed = False
                            st.error("Engine Crash!")
                            st.code(result.stderr, language="bash")
                    except Exception as e:
                        st.error(f"Execution Failed: {e}")

    else:
        st.info("Upload an official .log, .json, or .zip file from the IMC platform in the left sidebar to visualize it here.")
        if not df.empty:
            if st.button("🚀 Render Uploaded Platform Log", use_container_width=True):
                st.session_state.bt_executed = True
                st.session_state.bt_df = df
                st.session_state.bt_trades = manual_trades
                st.session_state.bt_shadow = manual_shadow
                st.session_state.bt_target = uploaded_file.name
                
                summary = [f"Platform Log: {uploaded_file.name}", "="*35]
                if 'profit_and_loss' in df.columns and 'product' in df.columns:
                    final_pnls = df.groupby('product')['profit_and_loss'].last().dropna()
                    total_pnl = 0.0
                    for prod, pnl in final_pnls.items():
                        summary.append(f"{prod}: {pnl:,.0f}")
                        total_pnl += pnl
                    summary.append("-" * 35)
                    summary.append(f"Total profit: {total_pnl:,.0f}")
                else:
                    summary.append("No PnL data found in log.")
                    
                st.session_state.bt_stdout = "\n".join(summary)
        else:
            st.warning("Waiting for file upload...")

    if st.session_state.get('bt_executed') and not st.session_state.get('bt_df', pd.DataFrame()).empty:
        bt_df = st.session_state.bt_df
        
        if 'product' not in bt_df.columns:
            st.error("⚠️ Log Data is missing the 'product' column. Check the Raw Engine Logs.")
        else:
            try:
                st.success(f"Execution Complete for Target: {st.session_state.bt_target}")
                st.markdown("---")
                
                bt_trades = st.session_state.get('bt_trades', [])
                bt_shadow = st.session_state.get('bt_shadow', {})
                bt_assets = bt_df['product'].dropna().unique().tolist()
                
                if not bt_assets:
                    st.warning("No valid assets found in the log.")
                else:
                    target_bt_asset = st.selectbox("Select Asset to Visualize:", bt_assets, key="bt_asset_viz")
                    
                    raw_bt_df = bt_df[bt_df['product'] == target_bt_asset].copy()
                    bt_asset_df = aggregate_to_ohlc(raw_bt_df, 'mid_price', bin_size)
                    
                    if bt_asset_df.empty or 'timestamp' not in bt_asset_df.columns:
                        st.error("⚠️ Visualizer aborted: Could not extract valid timestamps from the log.")
                    else:
                        base_unix = 1767225600 
                        bt_asset_df['time'] = base_unix + (bt_asset_df.get('timestamp', pd.Series(dtype=float)) / 100).fillna(0).astype(int)
                        
                        bt_markers = []
                        trade_logs = []
                        if bt_trades:
                            marker_dict = {}
                            for t in bt_trades:
                                if t.get('symbol') == target_bt_asset:
                                    t_time = base_unix + int(t.get('timestamp', 0) / 100)
                                    qty = t.get('quantity', 0)
                                    price = t.get('price', 0)
                                    
                                    buyer = str(t.get('buyer', ''))
                                    seller = str(t.get('seller', ''))
                                    
                                    is_bot_buyer = (buyer == "SUBMISSION")
                                    is_bot_seller = (seller == "SUBMISSION")
                                    
                                    if t_time not in marker_dict: marker_dict[t_time] = {'b': 0, 's': 0}
                                    
                                    if is_bot_buyer and not is_bot_seller:
                                        marker_dict[t_time]['b'] += qty
                                        trade_logs.append({'timestamp': t.get('timestamp', 0), 'pos_delta': qty, 'cash_delta': -qty * price})
                                    elif is_bot_seller and not is_bot_buyer:
                                        marker_dict[t_time]['s'] += qty
                                        trade_logs.append({'timestamp': t.get('timestamp', 0), 'pos_delta': -qty, 'cash_delta': qty * price})
                                        
                            for t_time, data in marker_dict.items():
                                if data['b'] > 0: bt_markers.append({"time": t_time, "position": "belowBar", "color": "#00FF00", "shape": "arrowUp", "text": f"B {data['b']}"})
                                if data['s'] > 0: bt_markers.append({"time": t_time, "position": "aboveBar", "color": "#FF0000", "shape": "arrowDown", "text": f"S {data['s']}"})
                        
                        bt_markers = sorted(bt_markers, key=lambda x: x.get('time', 0))

                        if trade_logs:
                            agg_dict = {}
                            for t in trade_logs:
                                b_time = (t.get('timestamp', 0) // bin_size) * bin_size
                                if b_time not in agg_dict:
                                    agg_dict[b_time] = {'pos': 0.0, 'cash': 0.0}
                                agg_dict[b_time]['pos'] += t.get('pos_delta', 0.0)
                                agg_dict[b_time]['cash'] += t.get('cash_delta', 0.0)
                            
                            ts_series = bt_asset_df.get('timestamp', pd.Series(dtype=float))
                            bt_asset_df['pos_delta'] = ts_series.map(lambda ts: agg_dict.get(ts, {}).get('pos', 0.0)).fillna(0)
                            bt_asset_df['cash_delta'] = ts_series.map(lambda ts: agg_dict.get(ts, {}).get('cash', 0.0)).fillna(0)
                            
                            bt_asset_df['calc_position'] = bt_asset_df['pos_delta'].cumsum()
                            bt_asset_df['calc_cash'] = bt_asset_df['cash_delta'].cumsum()
                            bt_asset_df['calc_pnl'] = bt_asset_df['calc_cash'] + (bt_asset_df['calc_position'] * bt_asset_df.get('close', 0.0))
                        else:
                            bt_asset_df['calc_position'] = bt_asset_df.get('position', 0.0)
                            bt_asset_df['calc_pnl'] = bt_asset_df.get('profit_and_loss', 0.0)

                        st.markdown("### Execution Statistics")
                        c1, c2, c3, c4, c5, c6 = st.columns(6)
                        
                        total_executions = len(trade_logs)
                        buy_executions = sum(1 for t in trade_logs if t.get('pos_delta', 0) > 0)
                        sell_executions = sum(1 for t in trade_logs if t.get('pos_delta', 0) < 0)
                        buy_volume = sum(t.get('pos_delta', 0) for t in trade_logs if t.get('pos_delta', 0) > 0)
                        sell_volume = sum(abs(t.get('pos_delta', 0)) for t in trade_logs if t.get('pos_delta', 0) < 0)
                        
                        pnl_diffs = bt_asset_df['calc_pnl'].diff()
                        profitable_ticks = (pnl_diffs > 0).sum()
                        losing_ticks = (pnl_diffs < 0).sum()
                        win_rate = (profitable_ticks / (profitable_ticks + losing_ticks) * 100) if (profitable_ticks + losing_ticks) > 0 else 0
                        
                        c1.metric("Total Executions", total_executions)
                        c2.metric("Buy Executions", buy_executions)
                        c3.metric("Sell Executions", sell_executions)
                        c4.metric("Total Buy Qty", int(buy_volume))
                        c5.metric("Total Sell Qty", int(sell_volume))
                        c6.metric("Profitable Ticks", f"{profitable_ticks} ({win_rate:.1f}%)")
                        
                        st.markdown("---")

                        # --- 1. MAIN PRICE CHART ---
                        bt_series_list_main = [{
                            "type": "Candlestick", 
                            "data": bt_asset_df[['time', 'open', 'high', 'low', 'close']].to_dict('records'), 
                            "options": {"upColor": "#26a69a", "downColor": "#ef5350", "borderVisible": False, "wickUpColor": "#26a69a", "wickDownColor": "#ef5350"},
                            "markers": bt_markers
                        }]

                        bt_layout_main = copy.deepcopy(base_tv_layout)
                        bt_layout_main["height"] = 450 
                        bt_charts_to_render = [{"chart": bt_layout_main, "series": bt_series_list_main}]

                        # --- 2. TOTAL P&L PANE ---
                        pnl_df = bt_asset_df[['time', 'calc_pnl']].rename(columns={'calc_pnl': 'value'}).dropna()
                        if not pnl_df.empty and (pnl_df['value'] != 0).any():
                            pnl_layout = copy.deepcopy(base_tv_layout)
                            pnl_layout["height"] = 200
                            bt_charts_to_render.append({
                                "chart": pnl_layout, 
                                "series": [{
                                    "type": "Area", 
                                    "data": pnl_df.to_dict('records'), 
                                    "options": {"lineColor": "#2962FF", "topColor": "rgba(41, 98, 255, 0.3)", "bottomColor": "rgba(41, 98, 255, 0.0)", "title": "Total P&L"}
                                }]
                            })

                        # --- 3. INVENTORY PANE ---
                        pos_df = bt_asset_df[['time', 'calc_position']].rename(columns={'calc_position': 'value'}).dropna()
                        if not pos_df.empty and (pos_df['value'] != 0).any():
                            pos_layout = copy.deepcopy(base_tv_layout)
                            pos_layout["height"] = 200
                            
                            pos_records = []
                            for _, row in pos_df.iterrows():
                                val = row['value']
                                color = "rgba(38, 166, 154, 0.8)" if val > 0 else "rgba(239, 83, 80, 0.8)"
                                pos_records.append({"time": row['time'], "value": val, "color": color})

                            bt_charts_to_render.append({
                                "chart": pos_layout, 
                                "series": [{"type": "Histogram", "data": pos_records, "options": {"title": "Inventory (Position)", "priceFormat": {"type": "volume"}}}]
                            })

                        renderLightweightCharts(bt_charts_to_render, key="bt_tv_chart_final")
                        
                        # --- 4. INTERACTIVE L3 ORDER BOOK DOM WITH SHADOW BOOK ---
                        st.markdown("### 🔍 Microstructure: L3 Order Book & Shadow Book")
                        st.info("Solid Bars = Market Liquidity | Hologram Bars = Your Projected Orders | Gray Tags = External Market Trades")

                        available_timestamps = sorted(raw_bt_df['timestamp'].dropna().unique())
                        if len(available_timestamps) > 0:
                            
                            if 'dom_index' not in st.session_state or st.session_state.dom_index >= len(available_timestamps):
                                st.session_state.dom_index = 0
                            
                            # Calculate the expected time string for the current index
                            current_ts = available_timestamps[st.session_state.dom_index]
                            current_sec = int(current_ts / 100)
                            current_time_str = f"{current_sec // 3600:02d}:{(current_sec % 3600) // 60:02d}:{current_sec % 60:02d}"

                            col1, col2, col3, col4 = st.columns([1.5, 0.5, 0.5, 4]) # Slicker button widths
                            
                            # Unbound value injection (avoids Streamlit lock errors)
                            user_time_str = col1.text_input("Enter Time (HH:MM:SS):", value=current_time_str)
                            
                            # Manual time input logic
                            if user_time_str != current_time_str:
                                try:
                                    parts = [int(p.strip()) for p in user_time_str.split(':')]
                                    if len(parts) == 3:    user_seconds = parts[0] * 3600 + parts[1] * 60 + parts[2]
                                    elif len(parts) == 2:  user_seconds = parts[0] * 60 + parts[1]
                                    else:                  user_seconds = parts[0]
                                    
                                    target_ts = user_seconds * 100
                                    idx = (np.abs(np.array(available_timestamps) - target_ts)).argmin()
                                    st.session_state.dom_index = int(idx)
                                    st.rerun() # Refresh with new index immediately
                                except Exception:
                                    col1.error("Invalid format")

                            # Clean Arrow Buttons
                            if col2.button("◀", use_container_width=True):
                                st.session_state.dom_index = max(0, st.session_state.dom_index - 1)
                                st.rerun()
                                
                            if col3.button("▶", use_container_width=True):
                                st.session_state.dom_index = min(len(available_timestamps)-1, st.session_state.dom_index + 1)
                                st.rerun()

                            selected_ts_int = int(available_timestamps[st.session_state.dom_index])
                            actual_seconds = int(selected_ts_int / 100)
                            actual_time = datetime.time(actual_seconds // 3600, (actual_seconds % 3600) // 60, actual_seconds % 60)

                            col4.success(f"Viewing exact tick at **{actual_time.strftime('%H:%M:%S')}** (Raw Tick ID: {selected_ts_int})")

                            tick_data = raw_bt_df[raw_bt_df['timestamp'] == selected_ts_int].iloc[0]

                            bids = []
                            asks = []
                            for i in range(1, 4):
                                bp = tick_data.get(f'bid_price_{i}')
                                bv = tick_data.get(f'bid_volume_{i}')
                                if pd.notna(bp) and pd.notna(bv) and bv > 0:
                                    bids.append({'Price': float(bp), 'Volume': int(bv)}) 
                                
                                ap = tick_data.get(f'ask_price_{i}')
                                av = tick_data.get(f'ask_volume_{i}')
                                if pd.notna(ap) and pd.notna(av) and av > 0:
                                    asks.append({'Price': float(ap), 'Volume': int(av)}) 

                            fig = go.Figure()
                            
                            # --- 1. DRAW ACTUAL L3 MARKET LIQUIDITY (Solid Bars) ---
                            for ask in sorted(asks, key=lambda x: x['Price']):
                                fig.add_trace(go.Bar(
                                    y=[ask['Price']], x=[-ask['Volume']], 
                                    orientation='h', name='Market Ask', marker_color='#ef5350',
                                    text=[str(ask['Volume'])], textposition='outside', width=0.8
                                ))
                            
                            for bid in sorted(bids, key=lambda x: x['Price']):
                                fig.add_trace(go.Bar(
                                    y=[bid['Price']], x=[bid['Volume']],
                                    orientation='h', name='Market Bid', marker_color='#26a69a',
                                    text=[str(bid['Volume'])], textposition='outside', width=0.8
                                ))

                            # --- 2. OVERLAY SHADOW BOOK TELEMETRY (Hologram Bars) ---
                            if selected_ts_int in bt_shadow:
                                shadow_orders = [o for o in bt_shadow[selected_ts_int] if o.get('symbol') == target_bt_asset]
                                
                                shadow_bids = {}
                                shadow_asks = {}
                                for o in shadow_orders:
                                    price = float(o.get('price'))
                                    qty = abs(int(o.get('quantity')))
                                    if o.get('type') == 'BUY':
                                        shadow_bids[price] = shadow_bids.get(price, 0) + qty
                                    else:
                                        shadow_asks[price] = shadow_asks.get(price, 0) + qty
                                        
                                for price, qty in shadow_asks.items():
                                    fig.add_trace(go.Bar(
                                        y=[price], x=[-qty], 
                                        orientation='h', name='Bot Intended Ask',
                                        marker=dict(pattern_shape="/", pattern_fgcolor="#FFB74D", color="rgba(0,0,0,0)", line=dict(color="#FFB74D", width=2)),
                                        text=[f"[{qty}]"], textposition='outside', textfont=dict(color="#FFB74D"), width=0.8
                                    ))
                                    
                                for price, qty in shadow_bids.items():
                                    fig.add_trace(go.Bar(
                                        y=[price], x=[qty],
                                        orientation='h', name='Bot Intended Bid',
                                        marker=dict(pattern_shape="\\", pattern_fgcolor="#4DD0E1", color="rgba(0,0,0,0)", line=dict(color="#4DD0E1", width=2)),
                                        text=[f"[{qty}]"], textposition='outside', textfont=dict(color="#4DD0E1"), width=0.8
                                    ))

                            # --- 3. OVERLAY ALL EXECUTIONS ON THE DOM (Neon & Gray Tags) ---
                            if bt_trades:
                                tick_trades = [t for t in bt_trades if t.get('symbol') == target_bt_asset and t.get('timestamp') == selected_ts_int]
                                
                                bot_buys = {}
                                bot_sells = {}
                                market_trades = {}
                                
                                for t in tick_trades:
                                    qty = t.get('quantity', 0)
                                    price = float(t.get('price', 0))
                                    
                                    buyer = str(t.get('buyer', ''))
                                    seller = str(t.get('seller', ''))
                                    
                                    is_bot_buyer = (buyer == "SUBMISSION")
                                    is_bot_seller = (seller == "SUBMISSION")
                                    
                                    if is_bot_buyer and not is_bot_seller:
                                        bot_buys[price] = bot_buys.get(price, 0) + qty
                                    elif is_bot_seller and not is_bot_buyer:
                                        bot_sells[price] = bot_sells.get(price, 0) + qty
                                    elif not is_bot_buyer and not is_bot_seller:
                                        market_trades[price] = market_trades.get(price, 0) + qty
                                        
                                for price, qty in bot_buys.items():
                                    fig.add_annotation(
                                        x=0, y=price, 
                                        text=f"🟢 BOT BOUGHT {qty} @ {price}", showarrow=False, xanchor='center',
                                        font=dict(color="#00E676", size=12, family="Arial Black"),
                                        bgcolor="rgba(0,0,0,0.8)", bordercolor="#00E676", borderwidth=2, borderpad=4
                                    )
                                    
                                for price, qty in bot_sells.items():
                                    fig.add_annotation(
                                        x=0, y=price, 
                                        text=f"🔴 BOT SOLD {qty} @ {price}", showarrow=False, xanchor='center',
                                        font=dict(color="#FF1744", size=12, family="Arial Black"),
                                        bgcolor="rgba(0,0,0,0.8)", bordercolor="#FF1744", borderwidth=2, borderpad=4
                                    )
                                    
                                for price, qty in market_trades.items():
                                    fig.add_annotation(
                                        x=0, y=price, 
                                        text=f"⚙️ MARKET TRADED {qty} @ {price}", showarrow=False, xanchor='center',
                                        font=dict(color="#B0BEC5", size=10, family="Arial Black"),
                                        bgcolor="rgba(0,0,0,0.6)", bordercolor="#B0BEC5", borderwidth=1, borderpad=3
                                    )

                            fig.update_layout(
                                barmode='overlay',
                                title=f"DOM State @ {actual_time.strftime('%H:%M:%S')} | Mid-Price: {tick_data.get('mid_price', 'N/A')}",
                                yaxis=dict(title="Price Level", type='linear', tickformat=".1f"),
                                xaxis=dict(title="Volume", showticklabels=False), 
                                showlegend=True,
                                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                                height=400,
                                margin=dict(l=0, r=0, t=40, b=0),
                                paper_bgcolor="#131722", plot_bgcolor="#131722", font=dict(color="#d1d4dc")
                            )
                            
                            st.plotly_chart(fig, use_container_width=True)

            except Exception as e:
                st.error(f"⚠️ Render Engine Caught an Error: {str(e)}")
                
            st.markdown("---")
            with st.expander("View Raw Engine Logs", expanded=False):
                st.code(st.session_state.get('bt_stdout', ''), language="bash")