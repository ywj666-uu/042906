"""
数据抓取模块
Data Fetchers Module
"""

from .alipay_fetcher import AlipayFetcher
from .wechat_fetcher import WeChatFetcher
from .smart_home_fetcher import SmartHomeFetcher
from .travel_fetcher import TravelFetcher
from .base_fetcher import BaseFetcher

__all__ = [
    "AlipayFetcher",
    "WeChatFetcher",
    "SmartHomeFetcher",
    "TravelFetcher",
    "BaseFetcher"
]
