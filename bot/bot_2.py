from datamodel import OrderDepth, TradingState, Order
from typing import List, Tuple, Dict
import traceback

class Trader:

    def __init__(self):
        pass

    def run(self, state: TradingState) -> Tuple[Dict[str, List[Order]], int, str]:
        result = {}
        conversions = 0

        try:
            # ============================================================
            # EMERALDS (unchanged simple alpha)
            # ============================================================
            if "EMERALDS" in state.order_depths:
                orders: List[Order] = []
                od: OrderDepth = state.order_depths["EMERALDS"]

                FAIR = 10000
                LIMIT = 80
                pos = state.position.get("EMERALDS", 0)

                if od.sell_orders:
                    for ask in sorted(od.sell_orders.keys()):
                        if ask <= FAIR:
                            vol = abs(od.sell_orders[ask])
                            qty = min(vol, LIMIT - pos)
                            if qty > 0:
                                orders.append(Order("EMERALDS", ask, qty))
                                pos += qty

                if od.buy_orders:
                    for bid in sorted(od.buy_orders.keys(), reverse=True):
                        if bid >= FAIR:
                            vol = od.buy_orders[bid]
                            qty = min(vol, LIMIT + pos)
                            if qty > 0:
                                orders.append(Order("EMERALDS", bid, -qty))
                                pos -= qty

                result["EMERALDS"] = orders

            # ============================================================
            # TOMATOES (SPIKE TRAP V2 - BOOK BASED)
            # ============================================================
            if "TOMATOES" in state.order_depths:
                orders: List[Order] = []
                od: OrderDepth = state.order_depths["TOMATOES"]

                pos = int(state.position.get("TOMATOES", 0))
                LIMIT = 80

                if od.buy_orders and od.sell_orders:

                    best_bid = max(od.buy_orders.keys())
                    best_ask = min(od.sell_orders.keys())

                    spread = best_ask - best_bid

                    buy_cap = LIMIT - pos
                    sell_cap = LIMIT + pos

                    # =====================================================
                    # 1. DETERMINE DEPTH (d)
                    # =====================================================
                    # You observed spikes ~2-3 ticks, but we go deeper
                    if spread > 10:
                        d = 3
                    else:
                        d = 2

                    # =====================================================
                    # 2. ENTRY (ONLY IF LOW INVENTORY)
                    # =====================================================
                    if abs(pos) < 20:

                        bid_entry = best_bid - d
                        ask_entry = best_ask + d

                        size = 8  # small size for high frequency

                        if buy_cap > 0:
                            orders.append(Order("TOMATOES", bid_entry, min(size, buy_cap)))

                        if sell_cap > 0:
                            orders.append(Order("TOMATOES", ask_entry, -min(size, sell_cap)))

                    # =====================================================
                    # 3. EXIT LOGIC (FAST PASSIVE EXIT)
                    # =====================================================
                    if pos > 0:
                        # LONG → exit near best ask
                        exit_price = best_ask - 1

                        # if stuck → more aggressive
                        if pos > 40:
                            exit_price = best_bid + 1

                        exit_price = max(exit_price, best_bid + 1)

                        orders.append(Order("TOMATOES", exit_price, -min(10, pos)))

                    elif pos < 0:
                        # SHORT → exit near best bid
                        exit_price = best_bid + 1

                        if pos < -40:
                            exit_price = best_ask - 1

                        exit_price = min(exit_price, best_ask - 1)

                        orders.append(Order("TOMATOES", exit_price, min(10, -pos)))

                result["TOMATOES"] = orders

        except Exception as e:
            print(f"CRITICAL ERROR: {e}")
            print(traceback.format_exc())
            return {}, 0, ""

        return result, conversions, ""