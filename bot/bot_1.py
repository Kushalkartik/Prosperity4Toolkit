from datamodel import OrderDepth, TradingState, Order
from typing import List, Tuple, Dict
import traceback

class Trader:
    """
    V26 - The Pure Scalper
    Strategy: Zero predictive math. Pure order-book manipulation and inventory-based quote leaning.
              Never crosses the spread, never pays taker fees.
    """

    def run(self, state: TradingState) -> Tuple[Dict[str, List[Order]], int, str]:
        result = {}
        conversions = 0

        try:
            # =====================================================================
            # ASSET 1: EMERALDS (The 10k Peg)
            # =====================================================================
            if "EMERALDS" in state.order_depths:
                orders: List[Order] = []
                od: OrderDepth = state.order_depths["EMERALDS"]
                LIMIT = 85
                FAIR = 10000
                current_pos = state.position.get("EMERALDS", 0)

                # 1. Sweep Bot Mistakes
                if od.sell_orders:
                    for ask_price in sorted(od.sell_orders.keys()):
                        if ask_price <= FAIR:
                            vol = abs(od.sell_orders[ask_price])
                            qty = min(vol, LIMIT - current_pos)
                            if qty > 0:
                                orders.append(Order("EMERALDS", ask_price, qty))
                                current_pos += qty

                if od.buy_orders:
                    for bid_price in sorted(od.buy_orders.keys(), reverse=True):
                        if bid_price >= FAIR:
                            vol = od.buy_orders[bid_price]
                            qty = min(vol, LIMIT + current_pos)
                            if qty > 0:
                                orders.append(Order("EMERALDS", bid_price, -qty))
                                current_pos -= qty

                buy_capacity = LIMIT - current_pos
                sell_capacity = LIMIT + current_pos

                place_bid = True
                place_ask = True
                best_bid = 9993
                best_ask = 10007

                if current_pos > 70:
                    place_bid = False
                    best_ask = 10002
                elif current_pos > 40:
                    best_bid = 9995
                    best_ask = 10004
                elif current_pos < -70:
                    place_ask = False
                    best_bid = 9998
                elif current_pos < -40:
                    best_bid = 9996
                    best_ask = 10005

                if place_bid and buy_capacity > 0:
                    orders.append(Order("EMERALDS", best_bid, buy_capacity))
                if place_ask and sell_capacity > 0:
                    orders.append(Order("EMERALDS", best_ask, -sell_capacity))

                result["EMERALDS"] = orders

            # =====================================================================
            # ASSET 2: TOMATOES (The Quote Leaner)
            # =====================================================================
            if "TOMATOES" in state.order_depths:
                orders: List[Order] = []
                od: OrderDepth = state.order_depths["TOMATOES"]
                pos = int(state.position.get("TOMATOES", 0))
                LIMIT = 80

                if od.buy_orders and od.sell_orders:
                    best_bid_bot = int(max(od.buy_orders.keys()))
                    best_ask_bot = int(min(od.sell_orders.keys()))

                    buy_cap = int(LIMIT - pos)
                    sell_cap = int(LIMIT + pos)

                    # 1. Start exactly 1 tick inside the bots to capture maximum flow
                    my_bid = best_bid_bot + 1
                    my_ask = best_ask_bot - 1

                    # 2. Inventory Quote Leaning
                    if pos > 40:
                        my_bid = best_bid_bot  # Step back to avoid accumulating more
                        my_ask = best_ask_bot - 2  # Lower ask to clear inventory faster
                    if pos > 80:
                        my_bid = 1  # Hard stop on buying
                        my_ask = best_ask_bot - 3  # Aggressive limit clear

                    if pos < -40:
                        my_ask = best_ask_bot  # Step back to avoid shorting more
                        my_bid = best_bid_bot + 2  # Raise bid to cover shorts faster
                    if pos < -80:
                        my_ask = 100000  # Hard stop on selling
                        my_bid = best_bid_bot + 3  # Aggressive limit cover

                    # 3. Spread Integrity (Never cross the opposite bot, never self-cross)
                    my_bid = min(my_bid, best_ask_bot - 1)
                    my_ask = max(my_ask, best_bid_bot + 1)

                    if my_bid >= my_ask:
                        my_bid = my_ask - 1

                    if buy_cap > 0 and my_bid > 0:
                        orders.append(Order("TOMATOES", int(my_bid), buy_cap))
                    if sell_cap > 0 and my_ask < 100000:
                        orders.append(Order("TOMATOES", int(my_ask), -sell_cap))

                result["TOMATOES"] = orders

        except Exception as e:
            print(f"CRITICAL ERROR: {e}")
            print(traceback.format_exc())
            return {}, 0, ""

        return result, conversions, ""