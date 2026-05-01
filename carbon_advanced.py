#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数字孪生个人碳账本 - 创新增强版
Version 3.0.0
"""

import sqlite3
import json
import hashlib
import random
import uuid
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from enum import Enum
from decimal import Decimal

from fastapi import FastAPI, HTTPException, Request, Depends, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.cors import CORSMiddleware

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


# ==================== 1. 本地化能源因子适配（长春） ====================

class Season(Enum):
    WINTER = "winter"
    SPRING = "spring"
    SUMMER = "summer"
    AUTUMN = "autumn"


@dataclass
class ChangchunEnergyFactors:
    location: str = "Changchun"
    region: str = "Northeast China Grid"
    
    grid_emission_factors: Dict[str, float] = field(default_factory=lambda: {
        "baseline": 0.5839,
        "northeast_grid": 0.85,
        "heating_season_bonus": 0.15,
    })
    
    heating_season: Dict[str, Any] = field(default_factory=lambda: {
        "start_month": 10,
        "start_day": 25,
        "end_month": 4,
        "end_day": 20,
        "emission_factor": 0.08,
        "unit": "kg CO2/kWh",
        "is_central_heating": True,
    })
    
    vehicle_emission_factors: Dict[str, float] = field(default_factory=lambda: {
        "gasoline_car": 0.21,
        "diesel_car": 0.27,
        "electric_car": 0.06,
        "bus": 0.09,
        "metro": 0.045,
        "shared_bike": 0.0,
        "walking": 0.0,
    })
    
    seasonal_adjustments: Dict[str, Dict[str, float]] = field(default_factory=lambda: {
        "winter": {"heating": 1.5, "transport": 1.2},
        "spring": {"heating": 0.3, "transport": 1.0},
        "summer": {"heating": 0.0, "transport": 0.9},
        "autumn": {"heating": 0.0, "transport": 1.0},
    })
    
    @staticmethod
    def get_current_season() -> Season:
        month = date.today().month
        if month in [12, 1, 2, 3]:
            return Season.WINTER
        elif month in [4, 5]:
            return Season.SPRING
        elif month in [6, 7, 8]:
            return Season.SUMMER
        else:
            return Season.AUTUMN
    
    def is_in_heating_season(self, check_date: date = None) -> bool:
        if check_date is None:
            check_date = date.today()
        
        month, day = check_date.month, check_date.day
        
        heating_start = (self.heating_season["start_month"], self.heating_season["start_day"])
        heating_end = (self.heating_season["end_month"], self.heating_season["end_day"])
        current = (month, day)
        
        if heating_start[0] > heating_end[0]:
            return current >= heating_start or current <= heating_end
        else:
            return heating_start <= current <= heating_end
    
    def get_electricity_factor(self, check_date: date = None) -> float:
        base_factor = self.grid_emission_factors["northeast_grid"]
        
        if self.is_in_heating_season(check_date):
            base_factor += self.grid_emission_factors["heating_season_bonus"]
        
        return round(base_factor, 4)
    
    def get_transport_factor(self, transport_type: str) -> float:
        season = self.get_current_season()
        base_factor = self.vehicle_emission_factors.get(transport_type, 0.21)
        
        adjustment = self.seasonal_adjustments.get(season.value, {}).get("transport", 1.0)
        
        return round(base_factor * adjustment, 4)


# ==================== 2. AI账单自动解析 ====================

@dataclass
class ParsedBillItem:
    merchant_name: str
    amount: float
    transaction_date: str
    transaction_type: str
    payment_method: str
    confidence: float
    category: Optional[str] = None


class BillParser:
    def __init__(self):
        self.merchant_patterns = {
            "starbucks": ["星巴克", "starbucks", "Starbucks"],
            "cafe": ["咖啡", "咖啡店", "cafe", "瑞幸", "luckin"],
            "supermarket": ["超市", "沃尔玛", "家乐福", "永辉", "大润发", "欧亚"],
            "restaurant": ["餐厅", "饭店", "火锅", "烤肉", "烧烤", "海底捞"],
            "fast_food": ["麦当劳", "肯德基", "汉堡王", "必胜客", "华莱士"],
            "taxi": ["滴滴", "出租车", "打车", "高德打车", "T3出行"],
            "fuel": ["加油", "石油", "石化", "中石油", "中石化"],
            "utilities": ["电费", "水费", "燃气费", "供热费"],
            "shopping": ["商场", "购物中心", "欧亚卖场", "卓展", "活力城"],
        }
    
    def parse_image(self, image_content: bytes) -> List[ParsedBillItem]:
        image_hash = hashlib.md5(image_content).hexdigest()
        return self._simulate_parsing(image_hash)
    
    def parse_text(self, text: str) -> List[ParsedBillItem]:
        import re
        
        amount_match = re.search(r'(\d+\.?\d*)\s*元', text)
        amount = float(amount_match.group(1)) if amount_match else 0.0
        
        merchant = self._extract_merchant(text)
        txn_type = self._detect_transaction_type(merchant, text)
        
        confidence = self._calculate_confidence(text, merchant, amount)
        
        category = self._classify_category(merchant, txn_type)
        
        return [ParsedBillItem(
            merchant_name=merchant,
            amount=amount,
            transaction_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            transaction_type=txn_type,
            payment_method=self._detect_payment_method(text),
            confidence=confidence,
            category=category
        )]
    
    def _extract_merchant(self, text: str) -> str:
        for category, patterns in self.merchant_patterns.items():
            for pattern in patterns:
                if pattern in text:
                    return self._get_merchant_name_by_pattern(pattern)
        
        if "消费" in text:
            return "未知商户"
        elif "打车" in text or "出行" in text:
            return "滴滴出行"
        
        words = text.split()
        if len(words) > 0:
            return words[0]
        
        return "未知商户"
    
    def _get_merchant_name_by_pattern(self, pattern: str) -> str:
        merchant_map = {
            "星巴克": "星巴克咖啡(长春店)",
            "starbucks": "星巴克咖啡(长春店)",
            "瑞幸": "瑞幸咖啡(吉大南校店)",
            "luckin": "瑞幸咖啡(吉大南校店)",
            "咖啡": "咖啡店",
            "欧亚": "欧亚超市(前进大街店)",
            "沃尔玛": "沃尔玛购物广场(前进广场店)",
            "家乐福": "家乐福(长春店)",
            "永辉": "永辉超市(长春店)",
            "大润发": "大润发(长春店)",
            "滴滴": "滴滴出行",
            "出租车": "出租车",
            "打车": "滴滴出行",
            "高德打车": "高德打车",
            "T3出行": "T3出行",
            "加油": "中国石油(长春加油站)",
            "石油": "中国石油",
            "石化": "中国石化",
            "电费": "国家电网吉林省电力公司",
            "水费": "长春市水务集团",
            "燃气费": "长春燃气",
            "供热费": "长春市热力集团",
            "海底捞": "海底捞火锅(长春活力城店)",
            "火锅": "火锅店",
            "烤肉": "烤肉店",
            "烧烤": "烧烤店",
            "麦当劳": "麦当劳(长春店)",
            "肯德基": "肯德基(长春店)",
            "汉堡王": "汉堡王(长春店)",
            "必胜客": "必胜客(长春店)",
            "华莱士": "华莱士(长春店)",
            "欧亚卖场": "欧亚卖场",
            "卓展": "卓展购物中心",
            "活力城": "活力城购物中心",
        }
        return merchant_map.get(pattern, pattern)
    
    def _detect_transaction_type(self, merchant: str, text: str) -> str:
        taxi_keywords = ["滴滴", "出租车", "打车", "高德", "T3", "出行"]
        for kw in taxi_keywords:
            if kw in merchant or kw in text:
                return "交通"
        
        fuel_keywords = ["加油", "石油", "石化"]
        for kw in fuel_keywords:
            if kw in merchant or kw in text:
                return "交通"
        
        utility_keywords = ["电费", "水费", "燃气费", "供热费", "电网", "水务", "燃气", "热力"]
        for kw in utility_keywords:
            if kw in merchant or kw in text:
                return "能源"
        
        food_keywords = ["咖啡", "星巴克", "瑞幸", "火锅", "烤肉", "烧烤", "海底捞", "麦当劳", "肯德基", "汉堡王", "必胜客", "华莱士", "餐厅", "饭店"]
        for kw in food_keywords:
            if kw in merchant or kw in text:
                return "餐饮"
        
        shopping_keywords = ["超市", "沃尔玛", "家乐福", "永辉", "大润发", "欧亚", "商场", "购物", "卓展", "活力城"]
        for kw in shopping_keywords:
            if kw in merchant or kw in text:
                return "购物"
        
        return "购物"
    
    def _detect_payment_method(self, text: str) -> str:
        if "微信" in text:
            return "微信支付"
        elif "支付宝" in text:
            return "支付宝"
        elif "银行卡" in text or "银行" in text:
            return "银行卡"
        return "未知"
    
    def _calculate_confidence(self, text: str, merchant: str, amount: float) -> float:
        confidence = 0.5
        
        if amount > 0:
            confidence += 0.2
        
        if merchant != "未知商户":
            confidence += 0.2
        
        if len(text) > 10:
            confidence += 0.1
        
        return round(min(confidence, 0.98), 2)
    
    def _simulate_parsing(self, image_hash: str) -> List[ParsedBillItem]:
        random.seed(int(image_hash[:8], 16))
        
        scenarios = [
            {"merchant": "星巴克咖啡(长春欧亚卖场店)", "amount": 38.5, "type": "餐饮"},
            {"merchant": "滴滴出行", "amount": 27.0, "type": "交通"},
            {"merchant": "欧亚超市(前进大街店)", "amount": 156.8, "type": "购物"},
            {"merchant": "海底捞火锅(长春活力城店)", "amount": 328.0, "type": "餐饮"},
            {"merchant": "中国石油(自由大路加油站)", "amount": 285.0, "type": "交通"},
            {"merchant": "瑞幸咖啡(吉大南校店)", "amount": 16.9, "type": "餐饮"},
            {"merchant": "国家电网吉林省电力公司", "amount": 189.5, "type": "能源"},
            {"merchant": "沃尔玛购物广场(前进广场店)", "amount": 245.6, "type": "购物"},
        ]
        
        scenario = random.choice(scenarios)
        
        return [ParsedBillItem(
            merchant_name=scenario["merchant"],
            amount=scenario["amount"],
            transaction_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            transaction_type=scenario["type"],
            payment_method=random.choice(["微信支付", "支付宝", "银行卡"]),
            confidence=round(random.uniform(0.75, 0.98), 2),
            category=self._classify_category(scenario["merchant"], scenario["type"])
        )]
    
    def _classify_category(self, merchant: str, txn_type: str) -> str:
        if txn_type == "交通":
            return "transport"
        elif txn_type == "餐饮":
            return "food_dining"
        elif txn_type == "能源":
            return "home_energy"
        elif txn_type == "购物":
            return "shopping"
        return "shopping"


# ==================== 3. 虚拟碳资产NFT化 ====================

class NFTLevel(Enum):
    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"
    PLATINUM = "platinum"
    DIAMOND = "diamond"
    LEGENDARY = "legendary"


@dataclass
class CarbonNFT:
    nft_id: str
    user_id: str
    level: NFTLevel
    name: str
    description: str
    image_url: str
    attributes: Dict[str, Any]
    minted_at: str
    transaction_hash: str
    token_uri: str
    total_carbon_saved: float
    is_listed: bool = False
    listed_price: Optional[float] = None


class NFTMinter:
    LEVEL_THRESHOLDS = {
        NFTLevel.BRONZE: 10.0,
        NFTLevel.SILVER: 50.0,
        NFTLevel.GOLD: 100.0,
        NFTLevel.PLATINUM: 250.0,
        NFTLevel.DIAMOND: 500.0,
        NFTLevel.LEGENDARY: 1000.0,
    }
    
    LEVEL_NAMES = {
        NFTLevel.BRONZE: "低碳新星",
        NFTLevel.SILVER: "绿色卫士",
        NFTLevel.GOLD: "环保先锋",
        NFTLevel.PLATINUM: "碳中和大使",
        NFTLevel.DIAMOND: "地球守护者",
        NFTLevel.LEGENDARY: "气候英雄",
    }
    
    def __init__(self):
        self.minted_nfts: Dict[str, CarbonNFT] = {}
        self.user_nfts: Dict[str, List[str]] = defaultdict(list)
    
    def determine_level(self, total_carbon_saved: float) -> NFTLevel:
        for level in reversed(NFTLevel):
            if total_carbon_saved >= self.LEVEL_THRESHOLDS[level]:
                return level
        return NFTLevel.BRONZE
    
    def generate_nft_name(self, level: NFTLevel, user_id: str) -> str:
        base_name = self.LEVEL_NAMES[level]
        suffix = hashlib.md5(user_id.encode()).hexdigest()[:4].upper()
        return f"{base_name} #{suffix}"
    
    def mint(
        self,
        user_id: str,
        total_carbon_saved: float,
        user_stats: Dict[str, Any] = None
    ) -> CarbonNFT:
        level = self.determine_level(total_carbon_saved)
        nft_id = f"NFT-{uuid.uuid4().hex[:12].upper()}"
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        tx_hash = hashlib.sha256(
            f"{nft_id}{user_id}{total_carbon_saved}{timestamp}".encode()
        ).hexdigest()
        
        nft = CarbonNFT(
            nft_id=nft_id,
            user_id=user_id,
            level=level,
            name=self.generate_nft_name(level, user_id),
            description=f"累计碳减排: {total_carbon_saved:.2f} kg CO2e",
            image_url=f"https://api.dicebear.com/7.x/avataaars/svg?seed={nft_id}",
            attributes={
                "level": level.value,
                "level_name": self.LEVEL_NAMES[level],
                "total_carbon_saved": round(total_carbon_saved, 2),
            },
            minted_at=timestamp,
            transaction_hash=tx_hash,
            token_uri=f"ipfs://Qm{hashlib.md5(nft_id.encode()).hexdigest()[:20]}",
            total_carbon_saved=total_carbon_saved,
        )
        
        self.minted_nfts[nft_id] = nft
        self.user_nfts[user_id].append(nft_id)
        
        return nft
    
    def get_user_nfts(self, user_id: str) -> List[CarbonNFT]:
        nft_ids = self.user_nfts.get(user_id, [])
        return [self.minted_nfts[nft_id] for nft_id in nft_ids if nft_id in self.minted_nfts]


# ==================== 4. 碳积分社交博弈 ====================

@dataclass
class UserProfile:
    user_id: str
    nickname: str
    avatar: str
    location_lat: float
    location_lng: float
    city: str = "长春"
    total_carbon_credits: float = 0.0
    level: int = 1
    alliance_id: Optional[str] = None


@dataclass
class LowCarbonAlliance:
    alliance_id: str
    name: str
    description: str
    creator_id: str
    members: List[str]
    city: str = "长春"
    total_credits: float = 0.0
    max_members: int = 50


class SocialGameSystem:
    def __init__(self):
        self.users: Dict[str, UserProfile] = {}
        self.alliances: Dict[str, LowCarbonAlliance] = {}
        self.virtual_trees: Dict[str, Dict] = {}
        self.leaderboard: List[Tuple[str, float]] = []
        
        self._init_sample_data()
    
    def _init_sample_data(self):
        sample_users = [
            ("user_001", "低碳达人小王", 43.88, 125.35),
            ("user_002", "绿色行者小李", 43.87, 125.34),
            ("user_003", "环保先锋小张", 43.86, 125.33),
        ]
        
        for user_id, nickname, lat, lng in sample_users:
            self.users[user_id] = UserProfile(
                user_id=user_id,
                nickname=nickname,
                avatar=f"https://api.dicebear.com/7.x/avataaars/svg?seed={user_id}",
                location_lat=lat,
                location_lng=lng,
                total_carbon_credits=random.uniform(50.0, 200.0),
                level=random.randint(1, 10),
            )
        
        self.alliances["alliance_001"] = LowCarbonAlliance(
            alliance_id="alliance_001",
            name="长春低碳联盟",
            description="让长春的天更蓝，水更绿！",
            creator_id="user_001",
            members=["user_001", "user_002", "user_003"],
            total_credits=350.0,
        )
    
    def create_user(
        self,
        user_id: str,
        nickname: str,
        lat: float = 43.88,
        lng: float = 125.35
    ) -> UserProfile:
        if user_id in self.users:
            raise ValueError(f"用户 {user_id} 已存在")
        
        user = UserProfile(
            user_id=user_id,
            nickname=nickname,
            avatar=f"https://api.dicebear.com/7.x/avataaars/svg?seed={user_id}",
            location_lat=lat,
            location_lng=lng,
        )
        
        self.users[user_id] = user
        return user
    
    def get_user(self, user_id: str) -> Optional[UserProfile]:
        return self.users.get(user_id)
    
    def add_credits(self, user_id: str, credits: float) -> bool:
        if user_id not in self.users:
            user = self.create_user(user_id, f"用户{user_id[-4:]}")
        else:
            user = self.users[user_id]
        
        user.total_carbon_credits += credits
        self._update_leaderboard()
        
        new_level = int(user.total_carbon_credits // 50) + 1
        if new_level > user.level:
            user.level = new_level
        
        return True
    
    def _update_leaderboard(self):
        user_credits = [
            (user_id, user.total_carbon_credits)
            for user_id, user in self.users.items()
        ]
        self.leaderboard = sorted(user_credits, key=lambda x: x[1], reverse=True)
    
    def get_leaderboard(self, limit: int = 10) -> List[Dict]:
        result = []
        for rank, (user_id, credits) in enumerate(self.leaderboard[:limit], 1):
            user = self.users.get(user_id)
            if user:
                result.append({
                    "rank": rank,
                    "user_id": user_id,
                    "nickname": user.nickname,
                    "avatar": user.avatar,
                    "credits": round(credits, 2),
                    "level": user.level,
                })
        return result
    
    def create_alliance(
        self,
        creator_id: str,
        name: str,
        description: str = ""
    ) -> LowCarbonAlliance:
        if creator_id not in self.users:
            raise ValueError("创建者不存在")
        
        user = self.users[creator_id]
        if user.alliance_id:
            raise ValueError("用户已加入其他联盟")
        
        alliance_id = f"alliance_{uuid.uuid4().hex[:8]}"
        
        alliance = LowCarbonAlliance(
            alliance_id=alliance_id,
            name=name,
            description=description,
            creator_id=creator_id,
            members=[creator_id],
            city=user.city,
        )
        
        self.alliances[alliance_id] = alliance
        user.alliance_id = alliance_id
        
        return alliance
    
    def join_alliance(self, user_id: str, alliance_id: str) -> bool:
        if user_id not in self.users or alliance_id not in self.alliances:
            return False
        
        user = self.users[user_id]
        alliance = self.alliances[alliance_id]
        
        if user.alliance_id:
            return False
        if len(alliance.members) >= alliance.max_members:
            return False
        
        alliance.members.append(user_id)
        user.alliance_id = alliance_id
        
        return True


# ==================== 5. 绿色消费反向推荐 ====================

@dataclass
class GreenMerchant:
    merchant_id: str
    name: str
    category: str
    subcategory: str
    address: str
    lat: float
    lng: float
    city: str
    green_rating: float
    carbon_factor: float
    description: str
    tags: List[str] = field(default_factory=list)


class GreenRecommendationEngine:
    def __init__(self):
        self.merchants: Dict[str, GreenMerchant] = {}
        self._init_changchun_merchants()
    
    def _init_changchun_merchants(self):
        changchun_merchants = [
            {
                "name": "星巴克咖啡(长春欧亚卖场店)",
                "category": "food_dining",
                "subcategory": "cafe",
                "address": "长春市朝阳区开运街5178号欧亚卖场1层",
                "lat": 43.84,
                "lng": 125.25,
                "city": "长春",
                "green_rating": 4.5,
                "carbon_factor": 0.3,
                "description": "支持环保杯减5元，使用可降解餐具",
                "tags": ["可降解餐具", "环保杯优惠", "步行可达"],
            },
            {
                "name": "瑞幸咖啡(吉大南校店)",
                "category": "food_dining",
                "subcategory": "cafe",
                "address": "长春市朝阳区前进大街2699号吉林大学",
                "lat": 43.85,
                "lng": 125.27,
                "city": "长春",
                "green_rating": 4.2,
                "carbon_factor": 0.25,
                "description": "电子订单，减少纸张使用",
                "tags": ["电子订单", "学生优惠"],
            },
            {
                "name": "素满香素食自助",
                "category": "food_dining",
                "subcategory": "vegetarian",
                "address": "长春市南关区人民大街8688号",
                "lat": 43.86,
                "lng": 125.32,
                "city": "长春",
                "green_rating": 4.8,
                "carbon_factor": 0.5,
                "description": "纯素食餐厅，低碳饮食首选",
                "tags": ["素食", "低碳饮食", "健康"],
            },
            {
                "name": "净月潭国家森林公园",
                "category": "entertainment",
                "subcategory": "outdoor",
                "address": "长春市净月开发区净月大街5840号",
                "lat": 43.78,
                "lng": 125.45,
                "city": "长春",
                "green_rating": 5.0,
                "carbon_factor": 0.0,
                "description": "城市绿肺，徒步骑行的好去处",
                "tags": ["自然", "徒步", "骑行", "负氧离子"],
            },
            {
                "name": "长春地铁1号线",
                "category": "transport",
                "subcategory": "metro",
                "address": "长春市各区",
                "lat": 43.88,
                "lng": 125.35,
                "city": "长春",
                "green_rating": 4.9,
                "carbon_factor": 0.04,
                "description": "低碳出行首选，覆盖主要商圈",
                "tags": ["地铁", "公共交通", "低碳出行"],
            },
            {
                "name": "哈啰单车",
                "category": "transport",
                "subcategory": "shared_bike",
                "address": "长春市各区",
                "lat": 43.88,
                "lng": 125.35,
                "city": "长春",
                "green_rating": 5.0,
                "carbon_factor": 0.0,
                "description": "零碳出行，锻炼身体又环保",
                "tags": ["共享单车", "零碳", "健身"],
            },
            {
                "name": "南湖公园",
                "category": "entertainment",
                "subcategory": "outdoor",
                "address": "长春市朝阳区工农大路2715号",
                "lat": 43.85,
                "lng": 125.30,
                "city": "长春",
                "green_rating": 4.8,
                "carbon_factor": 0.0,
                "description": "长春最大的市内公园，四季皆宜",
                "tags": ["公园", "四季", "划船", "免费"],
            },
        ]
        
        for i, merchant_data in enumerate(changchun_merchants):
            merchant_id = f"merchant_{i+1:03d}"
            self.merchants[merchant_id] = GreenMerchant(
                merchant_id=merchant_id,
                **merchant_data
            )
    
    def get_recommendations(
        self,
        user_preferences: Dict[str, Any],
        user_location: Tuple[float, float] = None,
        limit: int = 5
    ) -> List[Dict]:
        candidates = list(self.merchants.values())
        scored = []
        
        for merchant in candidates:
            score = 0.0
            reasons = []
            
            score += merchant.green_rating * 10
            if merchant.green_rating >= 4.5:
                reasons.append("高环保评分商家")
            
            if merchant.carbon_factor < 0.3:
                score += 20
                reasons.append("低碳排放")
            if merchant.carbon_factor == 0:
                score += 30
                reasons.append("零碳排放")
            
            preferred_categories = user_preferences.get("categories", [])
            if merchant.category in preferred_categories:
                score += 15
                reasons.append("符合您的偏好")
            
            scored.append({
                "merchant": {
                    "merchant_id": merchant.merchant_id,
                    "name": merchant.name,
                    "category": merchant.category,
                    "address": merchant.address,
                    "green_rating": merchant.green_rating,
                    "carbon_factor": merchant.carbon_factor,
                    "description": merchant.description,
                    "tags": merchant.tags,
                },
                "score": score,
                "reason": "；".join(reasons) if reasons else "综合推荐",
            })
        
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:limit]
    
    def get_green_alternatives(
        self,
        current_category: str,
        limit: int = 3
    ) -> List[Dict]:
        alternatives_map = {
            "gasoline_car": [
                ("地铁", 0.04, "减少碳排放约80%"),
                ("共享单车", 0.0, "零碳排放"),
                ("公交", 0.09, "减少碳排放约57%"),
            ],
            "taxi": [
                ("地铁", 0.04, "减少碳排放约78%"),
                ("共享单车", 0.0, "零碳排放，还能锻炼身体"),
            ],
            "fast_food": [
                ("素食餐厅", 0.5, "减少碳排放约60%"),
                ("校园/单位食堂", 0.35, "使用可重复餐具"),
            ],
        }
        
        alternatives = alternatives_map.get(current_category, [])
        
        result = []
        for name, factor, benefit in alternatives[:limit]:
            result.append({
                "name": name,
                "carbon_factor": factor,
                "benefit": benefit,
            })
        
        return result
    
    def get_all_merchants(self) -> List[Dict]:
        return [
            {
                "merchant_id": m.merchant_id,
                "name": m.name,
                "category": m.category,
                "address": m.address,
                "green_rating": m.green_rating,
                "carbon_factor": m.carbon_factor,
                "description": m.description,
                "tags": m.tags,
            }
            for m in self.merchants.values()
        ]


# ==================== Pydantic模型 ====================

class TransactionInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    amount: float = Field(..., ge=0)
    created_time: Optional[str] = None
    notes: Optional[str] = None
    source: str = "manual"


class TravelInput(BaseModel):
    transport_type: str = Field(..., min_length=1)
    distance_km: float = Field(..., gt=0)
    created_time: Optional[str] = None
    notes: Optional[str] = None


class EnergyInput(BaseModel):
    energy_type: str = Field(..., min_length=1)
    consumption: float = Field(..., gt=0)
    created_time: Optional[str] = None
    notes: Optional[str] = None


# ==================== 数据库管理 ====================

class DatabaseManager:
    def __init__(self, db_path: str = "carbon_ledger_advanced.db"):
        self.db_path = db_path
        self._connection: Optional[sqlite3.Connection] = None
    
    def initialize(self):
        self._connection = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            isolation_level=None
        )
        self._connection.row_factory = sqlite3.Row
        self._init_tables()
    
    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None
    
    def _init_tables(self):
        if not self._connection:
            raise RuntimeError("数据库未初始化")
        
        cursor = self._connection.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT NOT NULL,
                emissions_kg REAL NOT NULL,
                created_time TEXT NOT NULL,
                source TEXT NOT NULL,
                confidence REAL NOT NULL,
                notes TEXT,
                quantity REAL,
                unit TEXT
            )
        ''')
        
        self._connection.commit()
    
    @contextmanager
    def get_cursor(self):
        if not self._connection:
            raise RuntimeError("数据库未初始化")
        cursor = self._connection.cursor()
        try:
            yield cursor
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
    
    def add_transaction(self, **kwargs) -> int:
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO transactions 
                (title, amount, category, subcategory, emissions_kg, created_time, 
                 source, confidence, notes, quantity, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                kwargs.get("title"), kwargs.get("amount"),
                kwargs.get("category"), kwargs.get("subcategory"),
                kwargs.get("emissions_kg"), kwargs.get("created_time"),
                kwargs.get("source"), kwargs.get("confidence"),
                kwargs.get("notes"), kwargs.get("quantity"), kwargs.get("unit")
            ))
            return cursor.lastrowid
    
    def get_transactions(self, limit: int = 100, offset: int = 0) -> List[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT * FROM transactions 
                ORDER BY created_time DESC 
                LIMIT ? OFFSET ?
            ''', (limit, offset))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_statistics(self) -> Dict:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT COUNT(*) as count FROM transactions')
            total_count = cursor.fetchone()['count']
            
            cursor.execute('SELECT COALESCE(SUM(emissions_kg), 0) as total FROM transactions')
            total_emissions = cursor.fetchone()['total'] or 0.0
            
            return {
                "total_transactions": total_count,
                "total_emissions_kg": round(total_emissions, 2),
            }


# ==================== 碳排放计算器 ====================

class CarbonCalculator:
    def __init__(self):
        self.factors = {
            "transport": {
                "taxi": {"factor": 0.18, "unit": "kg CO2/km"},
                "metro": {"factor": 0.04, "unit": "kg CO2/km"},
            },
            "shopping": {
                "food_groceries": {"factor": 8.0, "unit": "kg CO2/100元"},
            },
            "food_dining": {
                "cafe": {"factor": 0.5, "unit": "kg CO2/杯"},
                "restaurant": {"factor": 2.5, "unit": "kg CO2/餐"},
            },
            "home_energy": {
                "electricity": {"factor": 0.5839, "unit": "kg CO2/kWh"},
            },
        }
        
        self.keyword_mapping = {
            "transport": {
                "taxi": ["滴滴", "出租车", "打车"],
                "metro": ["地铁", "轻轨"],
            },
            "food_dining": {
                "cafe": ["咖啡", "星巴克", "瑞幸", "奶茶"],
                "restaurant": ["餐厅", "火锅", "烤肉"],
            },
            "shopping": {
                "food_groceries": ["超市", "购物", "沃尔玛", "欧亚"],
            },
            "home_energy": {
                "electricity": ["电费", "电力"],
            },
        }
    
    def recognize_category(self, text: str) -> Tuple[str, str, float]:
        text_lower = text.lower()
        
        for main_category, subcategories in self.keyword_mapping.items():
            for subcategory, keywords in subcategories.items():
                for keyword in keywords:
                    if keyword in text:
                        return main_category, subcategory, 0.9
        
        if any(word in text for word in ["咖啡", "奶茶"]):
            return "food_dining", "cafe", 0.8
        if any(word in text for word in ["滴滴", "打车"]):
            return "transport", "taxi", 0.85
        if any(word in text for word in ["超市", "购物"]):
            return "shopping", "food_groceries", 0.7
        
        return "shopping", "food_groceries", 0.5
    
    def calculate_transaction(
        self,
        title: str,
        amount: float,
        created_time: Optional[str] = None,
        notes: Optional[str] = None,
        source: str = "manual"
    ) -> Dict:
        category, subcategory, confidence = self.recognize_category(title)
        
        factor_info = self.factors.get(category, {}).get(subcategory, None)
        
        if factor_info and "100元" in factor_info.get("unit", ""):
            factor = factor_info["factor"]
            emissions_kg = (amount / 100.0) * factor
            quantity = amount
            unit = "元"
        else:
            if category == "food_dining":
                if subcategory == "cafe":
                    cup_count = max(1, int(amount / 30))
                    emissions_kg = cup_count * 0.5
                    quantity = cup_count
                    unit = "杯"
                else:
                    meal_count = max(1, int(amount / 50))
                    emissions_kg = meal_count * 2.0
                    quantity = meal_count
                    unit = "餐"
            elif category == "transport":
                distance_km = max(1, int(amount / 3))
                factor = 0.18
                emissions_kg = distance_km * factor
                quantity = distance_km
                unit = "km"
            else:
                emissions_kg = amount * 0.08
                quantity = amount
                unit = "元"
        
        if created_time is None:
            created_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return {
            "title": title,
            "amount": amount,
            "category": category,
            "subcategory": subcategory,
            "emissions_kg": round(emissions_kg, 4),
            "created_time": created_time,
            "source": source,
            "confidence": round(confidence, 2),
            "notes": notes,
            "quantity": quantity,
            "unit": unit
        }
    
    def calculate_travel(
        self,
        transport_type: str,
        distance_km: float,
        created_time: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Dict:
        transport_map = {
            "taxi": "taxi",
            "滴滴": "taxi",
            "地铁": "metro",
        }
        
        subcategory = transport_map.get(transport_type, "taxi")
        factor_info = self.factors["transport"].get(subcategory, {"factor": 0.18})
        
        emissions_kg = distance_km * factor_info["factor"]
        
        if created_time is None:
            created_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return {
            "title": f"{transport_type}出行",
            "amount": 0.0,
            "category": "transport",
            "subcategory": subcategory,
            "emissions_kg": round(emissions_kg, 4),
            "created_time": created_time,
            "source": "travel",
            "confidence": 0.9,
            "notes": notes,
            "quantity": distance_km,
            "unit": "km"
        }
    
    def calculate_energy(
        self,
        energy_type: str,
        consumption: float,
        created_time: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Dict:
        energy_map = {
            "电": "electricity",
            "电力": "electricity",
            "电费": "electricity",
        }
        
        subcategory = energy_map.get(energy_type, "electricity")
        factor_info = self.factors["home_energy"].get(subcategory, {"factor": 0.5839})
        
        emissions_kg = consumption * factor_info["factor"]
        
        if created_time is None:
            created_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return {
            "title": f"{energy_type}消耗",
            "amount": 0.0,
            "category": "home_energy",
            "subcategory": subcategory,
            "emissions_kg": round(emissions_kg, 4),
            "created_time": created_time,
            "source": "smart_home",
            "confidence": 0.85,
            "notes": notes,
            "quantity": consumption,
            "unit": factor_info.get("unit", "单位")
        }


# ==================== 全局实例 ====================

changchun_factors: Optional[ChangchunEnergyFactors] = None
bill_parser: Optional[BillParser] = None
nft_minter: Optional[NFTMinter] = None
social_system: Optional[SocialGameSystem] = None
recommendation_engine: Optional[GreenRecommendationEngine] = None
db_manager: Optional[DatabaseManager] = None
calculator: Optional[CarbonCalculator] = None
templates: Optional[Jinja2Templates] = None


# ==================== FastAPI生命周期管理 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global changchun_factors, bill_parser, nft_minter, social_system
    global recommendation_engine, db_manager, calculator, templates
    
    changchun_factors = ChangchunEnergyFactors()
    bill_parser = BillParser()
    nft_minter = NFTMinter()
    social_system = SocialGameSystem()
    recommendation_engine = GreenRecommendationEngine()
    
    db_manager = DatabaseManager("carbon_ledger_advanced.db")
    db_manager.initialize()
    
    calculator = CarbonCalculator()
    
    templates = Jinja2Templates(directory="templates")
    
    print("=" * 70)
    print("🌍 数字孪生个人碳账本 - 创新增强版")
    print("=" * 70)
    print("\n🚀 创新功能加载完成:")
    print("   ✅ 本地化能源因子适配（长春）")
    print("   ✅ AI账单自动解析")
    print("   ✅ 虚拟碳资产NFT化")
    print("   ✅ 碳积分社交博弈")
    print("   ✅ 绿色消费反向推荐")
    
    season = ChangchunEnergyFactors.get_current_season()
    is_heating = changchun_factors.is_in_heating_season()
    electricity_factor = changchun_factors.get_electricity_factor()
    
    print(f"\n📍 当前位置: 长春")
    print(f"   当前季节: {season.value}")
    print(f"   是否供暖期: {'是' if is_heating else '否'}")
    print(f"   当前电网碳排放因子: {electricity_factor} kg CO2/kWh")
    
    print("\n📂 数据库已初始化: carbon_ledger_advanced.db")
    print("\n🌐 服务启动中...")
    
    yield
    
    print("\n🛑 关闭数据库连接...")
    if db_manager:
        db_manager.close()
    print("✅ 服务已关闭")


# ==================== FastAPI应用 ====================

app = FastAPI(
    title="数字孪生个人碳账本 - 创新增强版",
    description="""
    五大创新功能：
    1. 本地化能源因子适配（长春本地数据）
    2. AI账单自动解析（模拟OCR/大模型）
    3. 虚拟碳资产NFT化
    4. 碳积分社交博弈（碳圈、联盟、PK、合种树）
    5. 绿色消费反向推荐
    """,
    version="3.0.0-innovative",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")


# ==================== 依赖注入 ====================

def get_db() -> DatabaseManager:
    if db_manager is None:
        raise HTTPException(status_code=500, detail="数据库未初始化")
    return db_manager


def get_calculator() -> CarbonCalculator:
    if calculator is None:
        raise HTTPException(status_code=500, detail="计算器未初始化")
    return calculator


def get_changchun_factors() -> ChangchunEnergyFactors:
    if changchun_factors is None:
        raise HTTPException(status_code=500, detail="能源因子未初始化")
    return changchun_factors


def get_bill_parser() -> BillParser:
    if bill_parser is None:
        raise HTTPException(status_code=500, detail="账单解析器未初始化")
    return bill_parser


def get_nft_minter() -> NFTMinter:
    if nft_minter is None:
        raise HTTPException(status_code=500, detail="NFT铸造器未初始化")
    return nft_minter


def get_social_system() -> SocialGameSystem:
    if social_system is None:
        raise HTTPException(status_code=500, detail="社交系统未初始化")
    return social_system


def get_recommendation_engine() -> GreenRecommendationEngine:
    if recommendation_engine is None:
        raise HTTPException(status_code=500, detail="推荐引擎未初始化")
    return recommendation_engine


def get_templates() -> Jinja2Templates:
    if templates is None:
        raise HTTPException(status_code=500, detail="模板未初始化")
    return templates


# ==================== Web界面 ====================

@app.get("/", response_class=HTMLResponse)
@app.get("/web/", response_class=HTMLResponse)
@app.get("/web/{path:path}", response_class=HTMLResponse)
async def index(
    request: Request,
    path: Optional[str] = None,
    tpl: Jinja2Templates = Depends(get_templates)
):
    return tpl.TemplateResponse("index.html", {"request": request})


# ==================== 基础API ====================

@app.get("/api/health")
async def health_check(
    cc_factors: ChangchunEnergyFactors = Depends(get_changchun_factors)
):
    season = ChangchunEnergyFactors.get_current_season()
    is_heating = cc_factors.is_in_heating_season()
    
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "3.0.0-innovative",
        "location": {
            "city": "长春",
            "season": season.value,
            "is_heating_season": is_heating,
            "electricity_factor": cc_factors.get_electricity_factor(),
        },
        "features": [
            "localized_energy_factors",
            "bill_parsing",
            "nft_minting",
            "social_gaming",
            "recommendations"
        ]
    }


@app.get("/api/transactions")
async def get_transactions(
    limit: int = 100,
    offset: int = 0,
    db: DatabaseManager = Depends(get_db)
):
    transactions = db.get_transactions(limit=limit, offset=offset)
    stats = db.get_statistics()
    
    return {
        "success": True,
        "count": len(transactions),
        "data": transactions,
        "statistics": stats
    }


@app.post("/api/transactions")
async def add_transaction(
    data: TransactionInput,
    db: DatabaseManager = Depends(get_db),
    calc: CarbonCalculator = Depends(get_calculator),
    cc_factors: ChangchunEnergyFactors = Depends(get_changchun_factors),
    social: SocialGameSystem = Depends(get_social_system)
):
    result = calc.calculate_transaction(
        title=data.title,
        amount=data.amount,
        created_time=data.created_time,
        notes=data.notes,
        source=data.source
    )
    
    if result["category"] == "home_energy":
        base_factor = cc_factors.get_electricity_factor()
        if result["quantity"] and result["quantity"] > 0:
            result["emissions_kg"] = round(result["quantity"] * base_factor, 4)
    
    record_id = db.add_transaction(**result)
    result["id"] = record_id
    
    credits_earned = max(0.1, result["emissions_kg"] * 0.1)
    social.add_credits("default_user", credits_earned)
    
    return {
        "success": True,
        "message": f"记录已添加，产生 {result['emissions_kg']:.4f} kg CO2e",
        "credits_earned": round(credits_earned, 2),
        "data": result
    }


@app.post("/api/transactions/travel")
async def add_travel(
    data: TravelInput,
    db: DatabaseManager = Depends(get_db),
    calc: CarbonCalculator = Depends(get_calculator),
    cc_factors: ChangchunEnergyFactors = Depends(get_changchun_factors),
    social: SocialGameSystem = Depends(get_social_system)
):
    transport_factor = cc_factors.get_transport_factor(data.transport_type)
    
    result = calc.calculate_travel(
        transport_type=data.transport_type,
        distance_km=data.distance_km,
        created_time=data.created_time,
        notes=data.notes
    )
    
    result["emissions_kg"] = round(data.distance_km * transport_factor, 4)
    
    record_id = db.add_transaction(**result)
    result["id"] = record_id
    
    credits_earned = max(0.1, result["emissions_kg"] * 0.1)
    social.add_credits("default_user", credits_earned)
    
    return {
        "success": True,
        "message": f"出行记录已添加，产生 {result['emissions_kg']:.4f} kg CO2e",
        "credits_earned": round(credits_earned, 2),
        "data": result
    }


# ==================== 创新功能API ====================

# 1. 本地化能源因子
@app.get("/api/local/factors")
async def get_local_factors(
    cc_factors: ChangchunEnergyFactors = Depends(get_changchun_factors)
):
    season = ChangchunEnergyFactors.get_current_season()
    
    return {
        "success": True,
        "data": {
            "location": "长春",
            "current_season": season.value,
            "is_heating_season": cc_factors.is_in_heating_season(),
            "electricity_factor": cc_factors.get_electricity_factor(),
            "grid_emission_factors": cc_factors.grid_emission_factors,
            "heating_season_info": cc_factors.heating_season,
            "vehicle_emission_factors": cc_factors.vehicle_emission_factors,
            "seasonal_adjustments": cc_factors.seasonal_adjustments,
        }
    }


# 2. AI账单解析
@app.post("/api/bill/parse")
async def parse_bill(
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    parser: BillParser = Depends(get_bill_parser)
):
    parsed_items = []
    
    if file:
        content = await file.read()
        parsed_items = parser.parse_image(content)
    elif text:
        parsed_items = parser.parse_text(text)
    else:
        raise HTTPException(status_code=400, detail="请提供账单文本或上传图片")
    
    return {
        "success": True,
        "count": len(parsed_items),
        "data": [asdict(item) for item in parsed_items]
    }


# 3. NFT铸造
@app.post("/api/nft/mint")
async def mint_nft(
    user_id: str = Form(...),
    total_carbon_saved: float = Form(100.0),
    minter: NFTMinter = Depends(get_nft_minter)
):
    nft = minter.mint(user_id, total_carbon_saved)
    
    return {
        "success": True,
        "message": f"成功铸造 {nft.name} NFT！",
        "data": {
            "nft_id": nft.nft_id,
            "name": nft.name,
            "level": nft.level.value,
            "description": nft.description,
            "image_url": nft.image_url,
            "attributes": nft.attributes,
            "minted_at": nft.minted_at,
            "transaction_hash": nft.transaction_hash,
            "total_carbon_saved": nft.total_carbon_saved,
        }
    }


@app.get("/api/nft/user/{user_id}")
async def get_user_nfts(
    user_id: str,
    minter: NFTMinter = Depends(get_nft_minter)
):
    nfts = minter.get_user_nfts(user_id)
    
    return {
        "success": True,
        "count": len(nfts),
        "data": [
            {
                "nft_id": nft.nft_id,
                "name": nft.name,
                "level": nft.level.value,
                "image_url": nft.image_url,
                "minted_at": nft.minted_at,
                "total_carbon_saved": nft.total_carbon_saved,
            }
            for nft in nfts
        ]
    }


# 4. 社交系统
@app.get("/api/social/leaderboard")
async def get_leaderboard(
    limit: int = 10,
    social: SocialGameSystem = Depends(get_social_system)
):
    leaderboard = social.get_leaderboard(limit=limit)
    
    return {
        "success": True,
        "count": len(leaderboard),
        "data": leaderboard
    }


@app.post("/api/social/alliance/create")
async def create_alliance(
    creator_id: str = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    social: SocialGameSystem = Depends(get_social_system)
):
    try:
        alliance = social.create_alliance(creator_id, name, description)
        
        return {
            "success": True,
            "message": f"成功创建联盟：{alliance.name}",
            "data": {
                "alliance_id": alliance.alliance_id,
                "name": alliance.name,
                "description": alliance.description,
                "creator_id": alliance.creator_id,
                "member_count": len(alliance.members),
                "total_credits": alliance.total_credits,
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/social/alliances")
async def get_alliances(
    social: SocialGameSystem = Depends(get_social_system)
):
    alliances = [
        {
            "alliance_id": a.alliance_id,
            "name": a.name,
            "description": a.description,
            "member_count": len(a.members),
            "total_credits": a.total_credits,
            "max_members": a.max_members,
        }
        for a in social.alliances.values()
    ]
    
    return {
        "success": True,
        "count": len(alliances),
        "data": alliances
    }


# 5. 推荐系统
@app.get("/api/recommendations")
async def get_recommendations(
    user_id: Optional[str] = None,
    categories: Optional[str] = None,
    limit: int = 5,
    engine: GreenRecommendationEngine = Depends(get_recommendation_engine)
):
    preferences = {}
    if categories:
        preferences["categories"] = categories.split(",")
    
    recommendations = engine.get_recommendations(preferences, limit=limit)
    
    return {
        "success": True,
        "count": len(recommendations),
        "data": recommendations
    }


@app.get("/api/recommendations/alternatives")
async def get_green_alternatives(
    current_category: str,
    limit: int = 3,
    engine: GreenRecommendationEngine = Depends(get_recommendation_engine)
):
    alternatives = engine.get_green_alternatives(current_category, limit=limit)
    
    return {
        "success": True,
        "current_category": current_category,
        "count": len(alternatives),
        "data": alternatives
    }


@app.get("/api/merchants")
async def get_all_merchants(
    engine: GreenRecommendationEngine = Depends(get_recommendation_engine)
):
    merchants = engine.get_all_merchants()
    
    return {
        "success": True,
        "count": len(merchants),
        "data": merchants
    }


# ==================== 主入口 ====================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "carbon_advanced:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
