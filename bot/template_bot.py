import json
from datamodel import Order, TradingState

class Trader:
    
    # Define your position limits here
    POSITION_LIMIT = {
        "EMERALDS": 80,
        "TOMATOES": 80,
        # Add future products here
    }

    def __init__(self):
        # Initialize any persistent state, history, or trackers here
        self.price_history = {}
        pass

    # -------------------------------
    # HELPER FUNCTIONS
    # -------------------------------
    # (Teammates can add their math, fair value, and indicator functions here)
    
    
    # -------------------------------
    # MAIN LOGIC PER PRODUCT
    # -------------------------------
    def trade_product(self, product, order_depth, position):
        """
        Teammates write their actual trading logic here.
        Must return a list of Order objects.
        """
        orders = []

        # Failsafe: Skip if the order book is empty
        if not order_depth.buy_orders or not order_depth.sell_orders:
            return orders

        best_bid = max(order_depth.buy_orders.keys())
        best_ask = min(order_depth.sell_orders.keys())
        mid = (best_bid + best_ask) / 2

        limit = self.POSITION_LIMIT.get(product, 0)
        max_buy = limit - position
        max_sell = limit + position

        # ==========================================
        # WRITE YOUR STRATEGY HERE
        # ==========================================
        
        # Example dummy logic:
        # if max_buy > 0:
        #     orders.append(Order(product, best_bid + 1, min(10, max_buy)))
        # if max_sell > 0:
        #     orders.append(Order(product, best_ask - 1, -min(10, max_sell)))

        return orders

    # -------------------------------
    # MAIN RUN (DO NOT MODIFY TELEMETRY)
    # -------------------------------
    def run(self, state: TradingState):
        result = {}
        conversions = 0
        traderData = ""

        # 1. Generate Orders
        for product in state.order_depths:
            position = state.position.get(product, 0)
            order_depth = state.order_depths[product]

            # Call the custom strategy logic
            orders = self.trade_product(product, order_depth, position)
            result[product] = orders

        # ==========================================
        # --- SHADOW BOOK TELEMETRY INJECTION ---
        # ==========================================
        shadow_book = []
        for symbol, orders in result.items():
            for order in orders:
                shadow_book.append({
                    "symbol": symbol,
                    "price": order.price,
                    "quantity": order.quantity,
                    "type": "BUY" if order.quantity > 0 else "SELL"
                })
        
        # Stream the unexecuted orders to the UI Visualizer
        if shadow_book:
            print(f"SHADOW_BOOK:{state.timestamp}:{json.dumps(shadow_book)}")
        # ==========================================

        return result, conversions, traderData