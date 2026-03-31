from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import math

class Trader:
    ASSET = "TOMATOES"
    MAX_POSITION = 80
    
    # The threshold to define what a "spike" is. 
    # Try 2 or 3 depending on the visualizer.
    SPIKE_THRESHOLD = 2 

    def run(self, state: TradingState):
        result = {}
        
        # --- 1. MEMORY: FAST AVERAGE ---
        try:
            ema_price = float(state.traderData)
        except:
            ema_price = None
            
        if self.ASSET in state.order_depths:
            order_depth: OrderDepth = state.order_depths[self.ASSET]
            pos = state.position.get(self.ASSET, 0)
            
            if len(order_depth.sell_orders) > 0 and len(order_depth.buy_orders) > 0:
                best_ask = min(order_depth.sell_orders.keys())
                best_bid = max(order_depth.buy_orders.keys())
                mid_price = (best_bid + best_ask) / 2.0
                
                # Fast EMA to track the core price (Alpha 0.2 filters the 1-tick noise)
                if ema_price is None:
                    ema_price = mid_price
                else:
                    ema_price = ema_price + 0.2 * (mid_price - ema_price)
                    
                fair_value = round(ema_price)
                
                # --- 2. DEFAULT ENTRY TRAPS (Catching the Spike) ---
                my_bid = fair_value - self.SPIKE_THRESHOLD
                my_ask = fair_value + self.SPIKE_THRESHOLD
                
                # --- 3. THE LIMIT ORDER EXIT (Penny Jumping) ---
                if pos > 0:
                    # We are Long (caught a dip). We need to Sell.
                    # Place order at Best Ask - 1, but ensure we don't cross the Best Bid.
                    my_ask = max(best_bid + 1, best_ask - 1)
                    
                    # Back off our buy trap so we don't accumulate more while trying to exit
                    my_bid = fair_value - self.SPIKE_THRESHOLD - 2
                    
                elif pos < 0:
                    # We are Short (caught a rip). We need to Buy.
                    # Place order at Best Bid + 1, but ensure we don't cross the Best Ask.
                    my_bid = min(best_ask - 1, best_bid + 1)
                    
                    # Back off our sell trap
                    my_ask = fair_value + self.SPIKE_THRESHOLD + 2
                    
                # --- 4. EXECUTION ---
                buy_vol = self.MAX_POSITION - pos
                sell_vol = -self.MAX_POSITION - pos
                
                orders: List[Order] = []
                
                if buy_vol > 0:
                    orders.append(Order(self.ASSET, my_bid, buy_vol))
                if sell_vol < 0:
                    orders.append(Order(self.ASSET, my_ask, sell_vol))
                    
                result[self.ASSET] = orders
                
        traderData = str(ema_price) if ema_price is not None else ""
        conversions = 1
        
        return result, conversions, traderData