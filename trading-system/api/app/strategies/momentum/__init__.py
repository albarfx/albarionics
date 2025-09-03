"""
Momentum Trading Strategies

This package contains momentum-based trading strategies including
trend following, breakout detection, and momentum oscillator strategies.
"""

from .trend_following import TrendFollowingStrategy
from .breakout_detection import BreakoutDetectionStrategy
from .momentum_oscillator import MomentumOscillatorStrategy

__all__ = [
    "TrendFollowingStrategy",
    "BreakoutDetectionStrategy", 
    "MomentumOscillatorStrategy"
]
