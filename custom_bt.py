import sys
import runpy
import prosperity3bt.runner as runner

class DynamicLimits(dict):
    """
    A robust dictionary that intercepts KeyError crashes.
    If the backtester encounters a new asset it doesn't recognize, 
    it dynamically registers it instead of crashing.
    """
    def __getitem__(self, key):
        if key not in self:
            # Assign a safe, high default limit for unknown future assets 
            # so the engine doesn't crash during backtesting.
            # (You will still enforce actual limits inside your bot's logic)
            print(f"[System] Auto-registering unknown asset: '{key}'")
            self[key] = 1000000 
            return self[key]
        return super().__getitem__(key)

# 1. Replace the engine's static memory with our dynamic, crash-proof memory
runner.LIMITS = DynamicLimits(runner.LIMITS)

if __name__ == "__main__":
    # 2. Trick the engine into thinking it was run directly from the terminal
    sys.argv[0] = 'prosperity3bt'
    
    # 3. Execute the native application seamlessly with the passed arguments
    runpy.run_module('prosperity3bt', run_name='__main__')