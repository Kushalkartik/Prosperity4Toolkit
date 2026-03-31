import pandas as pd
import numpy as np

def calc_order_book_imbalance(df):
    """Calculates Order Book Imbalance (OBI)."""
    if 'bid_volume_1' not in df.columns or 'ask_volume_1' not in df.columns:
        return pd.Series(0, index=df.index)
        
    obi = (df['bid_volume_1'] - df['ask_volume_1']) / (df['bid_volume_1'] + df['ask_volume_1'])
    return obi.fillna(0)

def calc_microprice(df):
    """Calculates Liquidity-Weighted Fair Value (Microprice)."""
    if not all(col in df.columns for col in ['bid_price_1', 'ask_price_1', 'bid_volume_1', 'ask_volume_1']):
        return df['mid_price'] if 'mid_price' in df.columns else pd.Series(0, index=df.index)
        
    numerator = (df['bid_price_1'] * df['ask_volume_1']) + (df['ask_price_1'] * df['bid_volume_1'])
    denominator = df['bid_volume_1'] + df['ask_volume_1']
    return (numerator / denominator).fillna(df['mid_price'])

def calc_z_score(series, window=20):
    """Calculates Rolling Z-Score for Statistical Arbitrage."""
    rolling_mean = series.rolling(window=window, min_periods=1).mean()
    rolling_std = series.rolling(window=window, min_periods=1).std()
    rolling_std = rolling_std.replace(0, np.nan) 
    return ((series - rolling_mean) / rolling_std).fillna(0)

def calc_hurst_exponent(series, max_lag=20):
    """Calculates the Hurst Exponent."""
    series = np.array(series.dropna())
    if len(series) < max_lag * 2:
        return 0.5 
    
    lags = range(2, max_lag)
    tau = [np.sqrt(np.nanvar(np.subtract(series[lag:], series[:-lag]))) for lag in lags]
    
    valid = [(l, t) for l, t in zip(lags, tau) if t > 0]
    if not valid: return 0.5
    
    lags, tau = zip(*valid)
    poly = np.polyfit(np.log(lags), np.log(tau), 1)
    return round(poly[0] * 2.0, 3)

def calc_autocorrelation(series, lag=1):
    """Calculates Lag-N Autocorrelation (NaN Safe)."""
    val = series.autocorr(lag=lag)
    return 0.0 if pd.isna(val) else round(val, 3)
    
def calc_volatility(series, window=20):
    """Calculates recent volatility (NaN Safe)."""
    recent_prices = series.tail(window)
    val = recent_prices.std()
    return 0.0 if pd.isna(val) else round(val, 2)

def calc_rolling_hurst(series, window=50, max_lag=10):
    """Calculates the Hurst Exponent on a rolling window."""
    def _hurst(ts):
        if len(ts) < max_lag * 2: return 0.5
        lags = range(2, max_lag)
        tau = [np.std(ts[lag:] - ts[:-lag]) for lag in lags]
        valid = [(l, t) for l, t in zip(lags, tau) if t > 0]
        if not valid: return 0.5
        lags, tau = zip(*valid)
        poly = np.polyfit(np.log(lags), np.log(tau), 1)
        return poly[0] * 2.0

    return series.rolling(window=window).apply(_hurst, raw=True).fillna(0.5)

def calc_rolling_volatility(series, window=50):
    """Rolling Volatility."""
    return series.rolling(window=window).std().fillna(0)

def calc_rolling_autocorr(series, window=50, lag=1):
    """Rolling Autocorrelation."""
    return series.rolling(window=window).apply(lambda x: pd.Series(x).autocorr(lag=lag), raw=False).fillna(0)

# --- MISSING FUNCTIONS ADDED BELOW ---

def calc_obv(df):
    """On-Balance Volume (OBV)."""
    if df.empty or 'close' not in df.columns or 'bid_volume_1' not in df.columns:
        return pd.Series(0, index=df.index)
        
    total_vol = df['bid_volume_1'] + df['ask_volume_1']
    direction = np.sign(df['close'].diff()).fillna(0)
    
    obv = (direction * total_vol).cumsum()
    return obv

def calc_mfi(df, window=14):
    """Money Flow Index (MFI)."""
    if df.empty or not all(c in df.columns for c in ['high', 'low', 'close', 'bid_volume_1']):
        return pd.Series(50, index=df.index)
        
    typical_price = (df['high'] + df['low'] + df['close']) / 3.0
    total_vol = df['bid_volume_1'] + df['ask_volume_1']
    raw_money_flow = typical_price * total_vol
    
    direction = np.sign(typical_price.diff()).fillna(0)
    
    positive_flow = np.where(direction > 0, raw_money_flow, 0)
    negative_flow = np.where(direction < 0, raw_money_flow, 0)
    
    pos_flow_sum = pd.Series(positive_flow).rolling(window=window, min_periods=1).sum()
    neg_flow_sum = pd.Series(negative_flow).rolling(window=window, min_periods=1).sum()
    
    neg_flow_sum = neg_flow_sum.replace(0, np.nan)
    money_ratio = pos_flow_sum / neg_flow_sum
    
    mfi = 100 - (100 / (1 + money_ratio))
    return mfi.fillna(50)

def calc_cvd(df):
    """Cumulative Volume Delta (CVD)."""
    if 'bid_volume_1' not in df.columns or 'ask_volume_1' not in df.columns:
        return pd.Series(0, index=df.index)
        
    delta = df['bid_volume_1'] - df['ask_volume_1']
    return delta.cumsum()

def calc_ofi_fair_value(df, lookback=3):
    """
    Ultra-Fast Anchor (3-4 Ticks).
    Shifts the mid-price based on the intense micro-pressure of the order book.
    """
    if df.empty or not all(c in df.columns for c in ['bid_price_1', 'ask_price_1', 'bid_volume_1', 'ask_volume_1']):
        return df['mid_price'] if 'mid_price' in df.columns else pd.Series(0, index=df.index)
        
    # Standard mid price
    mid_price = (df['bid_price_1'] + df['ask_price_1']) / 2.0
    
    # Volume imbalance (-1.0 to 1.0)
    imbalance = (df['bid_volume_1'] - df['ask_volume_1']) / (df['bid_volume_1'] + df['ask_volume_1'])
    
    # Smooth the imbalance over the last 3 ticks
    smoothed_imbalance = imbalance.rolling(window=lookback, min_periods=1).mean()
    
    # Shift the fair value by a fraction of the spread based on imbalance
    spread = df['ask_price_1'] - df['bid_price_1']
    ofi_fair_value = mid_price + (smoothed_imbalance * (spread / 2.0))
    
    return ofi_fair_value.fillna(mid_price)

def calc_kama(series, window=10, fast_ema=2, slow_ema=30):
    """
    Medium-Fast Anchor (10-20 Ticks).
    Kaufman's Adaptive Moving Average. Flattens out in noise, speeds up in trends.
    """
    # 1. Calculate the Efficiency Ratio (ER)
    change = series.diff(window).abs()
    volatility = series.diff().abs().rolling(window=window, min_periods=1).sum()
    
    # Avoid division by zero
    er = change / volatility.replace(0, np.nan)
    er = er.fillna(0)
    
    # 2. Calculate the Smoothing Constant (SC)
    fast_sc = 2.0 / (fast_ema + 1)
    slow_sc = 2.0 / (slow_ema + 1)
    
    sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2
    
    # 3. Apply the KAMA recursively
    kama = np.zeros_like(series)
    kama[window-1] = series.iloc[window-1] # Initialize
    
    series_values = series.values
    sc_values = sc.values
    
    for i in range(window, len(series)):
        # KAMA_current = KAMA_prev + SC * (Price - KAMA_prev)
        kama[i] = kama[i-1] + sc_values[i] * (series_values[i] - kama[i-1])
        
    # Fill initial NaNs with the raw series
    kama[:window-1] = series_values[:window-1]
    
    return pd.Series(kama, index=series.index)

def calc_kalman_filter(series, process_variance=1e-5, measurement_variance=0.01):
    """
    The Master Anchor.
    1D Kalman Filter to estimate the unobservable "True Fair Value" 
    from noisy tick measurements.
    """
    estimates = np.zeros_like(series)
    
    # Initial guesses
    posteri_estimate = series.iloc[0]
    posteri_error_estimate = 1.0
    
    series_values = series.values
    
    for i in range(len(series)):
        # --- PREDICTION STEP ---
        priori_estimate = posteri_estimate
        priori_error_estimate = posteri_error_estimate + process_variance
        
        # --- UPDATE STEP ---
        measurement = series_values[i]
        
        # Calculate Kalman Gain (How much should we trust the new measurement vs our prediction?)
        blending_factor = priori_error_estimate / (priori_error_estimate + measurement_variance)
        
        # Update the estimate based on the measurement and Kalman Gain
        posteri_estimate = priori_estimate + blending_factor * (measurement - priori_estimate)
        posteri_error_estimate = (1 - blending_factor) * priori_error_estimate
        
        estimates[i] = posteri_estimate
        
    return pd.Series(estimates, index=series.index)

# --- MICROSTRUCTURE ANCHORS ---

def calc_ofi_fair_value(df, lookback=3):
    """Ultra-Fast Anchor (3-4 Ticks)."""
    if df.empty or not all(c in df.columns for c in ['bid_price_1', 'ask_price_1', 'bid_volume_1', 'ask_volume_1']):
        return df['mid_price'] if 'mid_price' in df.columns else pd.Series(0, index=df.index)
        
    mid_price = (df['bid_price_1'] + df['ask_price_1']) / 2.0
    imbalance = (df['bid_volume_1'] - df['ask_volume_1']) / (df['bid_volume_1'] + df['ask_volume_1'])
    smoothed_imbalance = imbalance.rolling(window=lookback, min_periods=1).mean()
    spread = df['ask_price_1'] - df['bid_price_1']
    ofi_fair_value = mid_price + (smoothed_imbalance * (spread / 2.0))
    
    return ofi_fair_value.fillna(mid_price)

def calc_kama(series, window=10, fast_ema=2, slow_ema=30):
    """Medium-Fast Anchor (10-20 Ticks). Kaufman's Adaptive Moving Average."""
    change = series.diff(window).abs()
    volatility = series.diff().abs().rolling(window=window, min_periods=1).sum()
    
    er = change / volatility.replace(0, np.nan)
    er = er.fillna(0)
    
    fast_sc = 2.0 / (fast_ema + 1)
    slow_sc = 2.0 / (slow_ema + 1)
    sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2
    
    kama = np.zeros_like(series)
    kama[window-1] = series.iloc[window-1] 
    
    series_values = series.values
    sc_values = sc.values
    
    for i in range(window, len(series)):
        kama[i] = kama[i-1] + sc_values[i] * (series_values[i] - kama[i-1])
        
    kama[:window-1] = series_values[:window-1]
    return pd.Series(kama, index=series.index)

def calc_kalman_filter(series, process_variance=1e-5, measurement_variance=0.01):
    """The Master Anchor. 1D Kalman Filter."""
    estimates = np.zeros_like(series)
    
    posteri_estimate = series.iloc[0]
    posteri_error_estimate = 1.0
    series_values = series.values
    
    for i in range(len(series)):
        priori_estimate = posteri_estimate
        priori_error_estimate = posteri_error_estimate + process_variance
        
        measurement = series_values[i]
        blending_factor = priori_error_estimate / (priori_error_estimate + measurement_variance)
        
        posteri_estimate = priori_estimate + blending_factor * (measurement - priori_estimate)
        posteri_error_estimate = (1 - blending_factor) * priori_error_estimate
        
        estimates[i] = posteri_estimate
        
    return pd.Series(estimates, index=series.index)

def calc_tight_tracker(series, threshold=2.0, max_spike_duration=1):
    """
    A State-Machine filter that perfectly hugs the price but freezes during spikes.
    If the price stays spiked for > max_spike_duration, it accepts the new trend and snaps to it.
    Strictly lagged by 1 tick.
    """
    result = []
    
    # Initialize state
    current_anchor = series.iloc[0]
    spike_counter = 0
    
    series_values = series.values
    
    for i in range(len(series_values)):
        # 1. LAG BY 1: Output the anchor BEFORE evaluating the current tick's price
        result.append(current_anchor)
        
        price = series_values[i]
        
        # 2. EVALUATE: Is this an outlier?
        if abs(price - current_anchor) > threshold:
            spike_counter += 1
            
            # If the price stays here for more than 1 tick, it's a real trend change, not a spike.
            if spike_counter > max_spike_duration:
                current_anchor = price # Snap to the new reality
                spike_counter = 0      # Reset counter
            else:
                # It's a fake spike. Do nothing. The anchor freezes in place.
                pass 
        else:
            # 3. NORMAL MOVEMENT: Track it very tightly (Fast EMA)
            current_anchor = current_anchor * 0.5 + price * 0.5
            spike_counter = 0 # Reset counter because price returned to normal
            
    return pd.Series(result, index=series.index)