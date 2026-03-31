from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import math
import json

class Trader:
    ASSET = "TOMATOES"
    MAX_POSITION = 50 
    
    # The multiplier for our dynamic threshold (Experiment with this!)
    Z_SCORE_THRESHOLD = 2.5 

    def run(self, state: TradingState):
        result = {}
        
        # --- 1. LIGHTWEIGHT MEMORY RETRIEVAL ---
        try:
            mem = json.loads(state.traderData)
            ema_price = mem.get("ema_price", None)
            ema_variance = mem.get("ema_variance", None)
        except:
            ema_price = None
            ema_variance = None

        if self.ASSET in state.order_depths:
            order_depth: OrderDepth = state.order_depths[self.ASSET]
            current_position = state.position.get(self.ASSET, 0)
            
            if len(order_depth.sell_orders) != 0 and len(order_depth.buy_orders) != 0:
                best_ask = min(order_depth.sell_orders.keys())
                best_bid = max(order_depth.buy_orders.keys())
                mid_price = (best_bid + best_ask) / 2.0
                
                # --- 2. O(1) DYNAMIC VOLATILITY MATH ---
                alpha = 0.05 # Smoothing factor (roughly equivalent to 40-tick window)
                
                if ema_price is None or ema_variance is None:
                    ema_price = mid_price
                    ema_variance = 1.0 # Default starting variance
                else:
                    # Update Price EMA
                    delta = mid_price - ema_price
                    ema_price = ema_price + alpha * delta
                    # Update Variance EMA
                    ema_variance = (1 - alpha) * ema_variance + alpha * (delta ** 2)
                
                # Standard Deviation is the square root of variance
                std_dev = math.sqrt(ema_variance)
                
                # --- 3. DYNAMIC THRESHOLD CALCULATION ---
                # We want to place orders exactly at the volatility edge
                dynamic_edge = math.ceil(std_dev * self.Z_SCORE_THRESHOLD)
                
                # Minimum spread safeguard (never quote tighter than 2 ticks)
                spread_edge = max(2, dynamic_edge)
                
                my_bid = math.floor(ema_price) - spread_edge
                my_ask = math.ceil(ema_price) + spread_edge
                
                # --- 4. INVENTORY PROTECTION ---
                if current_position > 20:
                    my_bid -= 2 
                    my_ask -= 1 
                elif current_position < -20:
                    my_bid += 1 
                    my_ask += 2 
                    
                buy_volume = self.MAX_POSITION - current_position
                sell_volume = -self.MAX_POSITION - current_position
                
                orders: List[Order] = []
                
                if buy_volume > 0:
                    orders.append(Order(self.ASSET, my_bid, buy_volume))
                if sell_volume < 0:
                    orders.append(Order(self.ASSET, my_ask, sell_volume))
                    
                result[self.ASSET] = orders

        # --- 5. SAVE STATE ---
        traderData = json.dumps({"ema_price": ema_price, "ema_variance": ema_variance})
        conversions = 1
        
        return result, conversions, traderData