"""
数字孪生个人碳账本
Digital Twin Personal Carbon Ledger

一个用于追踪、计算和管理个人碳足迹的完整系统。
"""

__version__ = "1.0.0"
__author__ = "Digital Carbon Ledger Team"

from .data_fetchers import (
    BaseFetcher,
    AlipayFetcher,
    WeChatFetcher,
    SmartHomeFetcher,
    TravelFetcher
)
from .carbon_calculator import (
    CarbonCalculator,
    CarbonFactor,
    CarbonFactorLibrary,
    NLPRecognizer,
    CarbonEmissionResult,
    RecognizedCategory
)
from .prediction import (
    MonteCarloPredictor,
    TrendAnalyzer,
    PredictionResult,
    TrendAnalysisResult
)
from .credit_rating import (
    CreditRatingSystem,
    RatingResult
)
from .carbon_trading import (
    CarbonCreditManager,
    CarbonTradingClient,
    GreenRewardSystem,
    DonationManager,
    RewardOption,
    DonationProject,
    CreditBalance,
    TradingResult
)
from .api import app

__all__ = [
    "BaseFetcher",
    "AlipayFetcher",
    "WeChatFetcher",
    "SmartHomeFetcher",
    "TravelFetcher",
    "CarbonCalculator",
    "CarbonFactor",
    "CarbonFactorLibrary",
    "NLPRecognizer",
    "CarbonEmissionResult",
    "RecognizedCategory",
    "MonteCarloPredictor",
    "TrendAnalyzer",
    "PredictionResult",
    "TrendAnalysisResult",
    "CreditRatingSystem",
    "RatingResult",
    "CarbonCreditManager",
    "CarbonTradingClient",
    "GreenRewardSystem",
    "DonationManager",
    "RewardOption",
    "DonationProject",
    "CreditBalance",
    "TradingResult",
    "app",
    "__version__",
    "__author__"
]
