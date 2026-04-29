"""
碳排放计算模块
Carbon Calculator Module
"""

from .nlp_recognizer import NLPRecognizer, RecognizedCategory
from .carbon_factors import CarbonFactor, CarbonFactorLibrary
from .calculator import CarbonCalculator, CarbonEmissionResult

__all__ = [
    "NLPRecognizer",
    "RecognizedCategory",
    "CarbonFactor",
    "CarbonFactorLibrary",
    "CarbonCalculator",
    "CarbonEmissionResult"
]
