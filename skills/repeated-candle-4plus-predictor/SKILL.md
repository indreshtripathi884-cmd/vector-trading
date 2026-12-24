# Repeated Candle 4+ Predictor

Predicts next candle UP/DOWN based on 254 exact OHLC patterns that occurred ≥4 times Jan-Nov 2026 and went 100% same direction.

Usage: `from skills.repeated_candle_4plus_predictor.skill import predict; predict('EURUSD', (o,h,l,c))`

Confidence 100% directional, zero-range flat candles filtered as not tradable.
