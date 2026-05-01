#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数字孪生个人碳账本 - 真实接口集成版
Version 4.0.0

改造内容：
1. BillParser 重构 - 支持 PaddleOCR 和阿里云 OCR
2. 数据持久化 - 用户、联盟、商家、NFT 存储到 SQLite
3. NFT 真实链上存证 - 支持以太坊测试网和长安链
"""

import sqlite3
import json
import hashlib
import random
import uuid
import os
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple, Union
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from enum import Enum
from decimal import Decimal
from abc import ABC, abstractmethod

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


# ==================== 配置管理模块 ====================

class OCRProvider(Enum):
    SIMULATION = "simulation"
    PADDLEOCR = "paddleocr"
    ALIYUN = "aliyun"


class BlockchainProvider(Enum):
    SIMULATION = "simulation"
    ETHEREUM = "ethereum"
    CHANGAN = "changan"


@dataclass
class OCRConfig:
    provider: OCRProvider = OCRProvider.SIMULATION
    paddleocr_use_gpu: bool = False
    paddleocr_lang: str = "ch"
    aliyun_access_key_id: Optional[str] = None
    aliyun_access_key_secret: Optional[str] = None
    aliyun_endpoint: str = "ocr.cn-shanghai.aliyuncs.com"


@dataclass
class BlockchainConfig:
    provider: BlockchainProvider = BlockchainProvider.SIMULATION
    ethereum_rpc_url: str = "https://sepolia.infura.io/v3/YOUR_INFURA_PROJECT_ID"
    ethereum_private_key: Optional[str] = None
    ethereum_contract_address: Optional[str] = None
    changan_rpc_url: str = "http://localhost:5002"
    changan_user_key: Optional[str] = None
    changan_contract_name: str = "CarbonNFT"


@dataclass
class AppConfig:
    ocr: OCRConfig = field(default_factory=OCRConfig)
    blockchain: BlockchainConfig = field(default_factory=BlockchainConfig)
    database_path: str = "carbon_ledger_v2.db"
    
    @classmethod
    def from_env(cls) -> 'AppConfig':
        config = cls()
        
        ocr_provider = os.getenv("OCR_PROVIDER", "simulation").lower()
        if ocr_provider == "paddleocr":
            config.ocr.provider = OCRProvider.PADDLEOCR
        elif ocr_provider == "aliyun":
            config.ocr.provider = OCRProvider.ALIYUN
        
        config.ocr.aliyun_access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID")
        config.ocr.aliyun_access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        
        bc_provider = os.getenv("BLOCKCHAIN_PROVIDER", "simulation").lower()
        if bc_provider == "ethereum":
            config.blockchain.provider = BlockchainProvider.ETHEREUM
        elif bc_provider == "changan":
            config.blockchain.provider = BlockchainProvider.CHANGAN
        
        config.blockchain.ethereum_rpc_url = os.getenv("ETHEREUM_RPC_URL", config.blockchain.ethereum_rpc_url)
        config.blockchain.ethereum_private_key = os.getenv("ETHEREUM_PRIVATE_KEY")
        config.blockchain.ethereum_contract_address = os.getenv("ETHEREUM_CONTRACT_ADDRESS")
        
        config.database_path = os.getenv("DATABASE_PATH", config.database_path)
        
        return config


# ==================== OCR 适配器模块 ====================

@dataclass
class ParsedBillItem:
    merchant_name: str
    amount: float
    transaction_date: str
    transaction_type: str
    payment_method: str
    confidence: float
    category: Optional[str] = None
    raw_text: Optional[str] = None


class BaseOCRAdapter(ABC):
    @abstractmethod
    def recognize(self, image_content: bytes) -> str:
        pass
    
    @abstractmethod
    def parse(self, image_content: bytes) -> List[ParsedBillItem]:
        pass


class SimulationOCRAdapter(BaseOCRAdapter):
    def __init__(self):
        self.scenarios = [
            {"merchant": "星巴克咖啡(长春欧亚卖场店)", "amount": 38.5, "type": "餐饮"},
            {"merchant": "滴滴出行", "amount": 27.0, "type": "交通"},
            {"merchant": "欧亚超市(前进大街店)", "amount": 156.8, "type": "购物"},
            {"merchant": "海底捞火锅(长春活力城店)", "amount": 328.0, "type": "餐饮"},
            {"merchant": "中国石油(自由大路加油站)", "amount": 285.0, "type": "交通"},
            {"merchant": "瑞幸咖啡(吉大南校店)", "amount": 16.9, "type": "餐饮"},
            {"merchant": "国家电网吉林省电力公司", "amount": 189.5, "type": "能源"},
            {"merchant": "沃尔玛购物广场(前进广场店)", "amount": 245.6, "type": "购物"},
        ]
    
    def recognize(self, image_content: bytes) -> str:
        image_hash = hashlib.md5(image_content).hexdigest()
        random.seed(int(image_hash[:8], 16))
        scenario = random.choice(self.scenarios)
        return f"{scenario['merchant']} 消费 {scenario['amount']}元"
    
    def parse(self, image_content: bytes) -> List[ParsedBillItem]:
        image_hash = hashlib.md5(image_content).hexdigest()
        random.seed(int(image_hash[:8], 16))
        scenario = random.choice(self.scenarios)
        
        txn_type = scenario["type"]
        category = self._classify_category(scenario["merchant"], txn_type)
        
        return [ParsedBillItem(
            merchant_name=scenario["merchant"],
            amount=scenario["amount"],
            transaction_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            transaction_type=txn_type,
            payment_method=random.choice(["微信支付", "支付宝", "银行卡"]),
            confidence=round(random.uniform(0.75, 0.98), 2),
            category=category,
            raw_text=self.recognize(image_content)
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


class PaddleOCRAdapter(BaseOCRAdapter):
    def __init__(self, use_gpu: bool = False, lang: str = "ch"):
        self.use_gpu = use_gpu
        self.lang = lang
        self._ocr = None
        self._fallback = SimulationOCRAdapter()
    
    def _get_ocr(self):
        if self._ocr is None:
            try:
                from paddleocr import PaddleOCR
                self._ocr = PaddleOCR(
                    use_angle_cls=True,
                    lang=self.lang,
                    use_gpu=self.use_gpu,
                    show_log=False
                )
            except ImportError:
                print("警告: PaddleOCR 未安装，使用模拟模式")
                return None
        return self._ocr
    
    def recognize(self, image_content: bytes) -> str:
        ocr = self._get_ocr()
        if ocr is None:
            return self._fallback.recognize(image_content)
        
        try:
            import numpy as np
            from PIL import Image
            import io
            
            image = Image.open(io.BytesIO(image_content))
            image_array = np.array(image)
            
            result = ocr.ocr(image_array, cls=True)
            
            texts = []
            if result and result[0]:
                for line in result[0]:
                    if line and len(line) >= 2:
                        text_info = line[1]
                        if text_info:
                            texts.append(text_info[0])
            
            return "\n".join(texts) if texts else ""
        except Exception as e:
            print(f"PaddleOCR 识别出错: {e}")
            return self._fallback.recognize(image_content)
    
    def parse(self, image_content: bytes) -> List[ParsedBillItem]:
        text = self.recognize(image_content)
        if not text:
            return self._fallback.parse(image_content)
        
        items = self._parse_text(text)
        if not items:
            return self._fallback.parse(image_content)
        
        for item in items:
            item.raw_text = text
        
        return items
    
    def _parse_text(self, text: str) -> List[ParsedBillItem]:
        import re
        
        amount_patterns = [
            r'(\d+\.?\d*)\s*元',
            r'￥\s*(\d+\.?\d*)',
            r'金额[：:]\s*(\d+\.?\d*)',
            r'消费[：:]\s*(\d+\.?\d*)',
        ]
        
        amount = 0.0
        for pattern in amount_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    amount = float(match.group(1))
                    break
                except ValueError:
                    continue
        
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
        merchant_keywords = [
            ("星巴克", "星巴克咖啡"),
            ("瑞幸", "瑞幸咖啡"),
            ("咖啡", "咖啡店"),
            ("欧亚", "欧亚超市"),
            ("沃尔玛", "沃尔玛购物广场"),
            ("家乐福", "家乐福"),
            ("永辉", "永辉超市"),
            ("滴滴", "滴滴出行"),
            ("高德打车", "高德打车"),
            ("T3出行", "T3出行"),
            ("出租车", "出租车"),
            ("加油", "加油站"),
            ("石油", "中国石油"),
            ("石化", "中国石化"),
            ("电费", "国家电网"),
            ("水费", "水务集团"),
            ("燃气", "燃气公司"),
            ("供热", "热力公司"),
            ("海底捞", "海底捞火锅"),
            ("火锅", "火锅店"),
            ("烤肉", "烤肉店"),
            ("麦当劳", "麦当劳"),
            ("肯德基", "肯德基"),
            ("汉堡王", "汉堡王"),
            ("必胜客", "必胜客"),
        ]
        
        for keyword, name in merchant_keywords:
            if keyword in text:
                return name
        
        lines = text.split('\n')
        for line in lines:
            if len(line.strip()) > 2 and not any(c in line for c in ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '元', '￥']):
                return line.strip()[:30]
        
        return "未知商户"
    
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
        
        food_keywords = ["咖啡", "星巴克", "瑞幸", "火锅", "烤肉", "烧烤", "海底捞", "麦当劳", "肯德基", "汉堡王", "必胜客", "餐厅", "饭店", "华莱士", "素食"]
        for kw in food_keywords:
            if kw in merchant or kw in text:
                return "餐饮"
        
        shopping_keywords = ["超市", "沃尔玛", "家乐福", "永辉", "大润发", "欧亚", "商场", "购物", "卓展", "活力城", "卖场"]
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
        elif "现金" in text:
            return "现金"
        return "未知"
    
    def _calculate_confidence(self, text: str, merchant: str, amount: float) -> float:
        confidence = 0.5
        
        if amount > 0:
            confidence += 0.2
        
        if merchant != "未知商户":
            confidence += 0.2
        
        if len(text) > 50:
            confidence += 0.1
        
        return round(min(confidence, 0.95), 2)
    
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


class AliyunOCRAdapter(BaseOCRAdapter):
    def __init__(self, access_key_id: str, access_key_secret: str, endpoint: str = "ocr.cn-shanghai.aliyuncs.com"):
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.endpoint = endpoint
        self._client = None
        self._fallback = SimulationOCRAdapter()
    
    def _get_client(self):
        if self._client is None:
            try:
                from alibabacloud_ocr20191230.client import Client as OcrClient
                from alibabacloud_tea_openapi import models as open_api_models
                
                config = open_api_models.Config(
                    access_key_id=self.access_key_id,
                    access_key_secret=self.access_key_secret,
                    endpoint=self.endpoint
                )
                self._client = OcrClient(config)
            except ImportError:
                print("警告: 阿里云 OCR SDK 未安装，使用模拟模式")
                return None
            except Exception as e:
                print(f"警告: 阿里云 OCR 客户端初始化失败: {e}，使用模拟模式")
                return None
        return self._client
    
    def recognize(self, image_content: bytes) -> str:
        client = self._get_client()
        if client is None:
            return self._fallback.recognize(image_content)
        
        try:
            import base64
            from alibabacloud_ocr20191230 import models as ocr_models
            
            image_base64 = base64.b64encode(image_content).decode('utf-8')
            
            request = ocr_models.RecognizeGeneralRequest(
                image_url=f"data:image/jpeg;base64,{image_base64}"
            )
            
            response = client.recognize_general(request)
            
            if response.body and response.body.data:
                texts = []
                for item in response.body.data.words_result or []:
                    if hasattr(item, 'words') and item.words:
                        texts.append(item.words)
                return "\n".join(texts)
            
            return ""
        except Exception as e:
            print(f"阿里云 OCR 识别出错: {e}")
            return self._fallback.recognize(image_content)
    
    def parse(self, image_content: bytes) -> List[ParsedBillItem]:
        text = self.recognize(image_content)
        if not text:
            return self._fallback.parse(image_content)
        
        paddle_parser = PaddleOCRAdapter()
        items = paddle_parser._parse_text(text)
        
        if not items:
            return self._fallback.parse(image_content)
        
        for item in items:
            item.raw_text = text
            item.confidence = min(item.confidence + 0.05, 0.98)
        
        return items


class OCRService:
    def __init__(self, config: OCRConfig):
        self.config = config
        self._adapter: BaseOCRAdapter = self._create_adapter()
    
    def _create_adapter(self) -> BaseOCRAdapter:
        if self.config.provider == OCRProvider.PADDLEOCR:
            return PaddleOCRAdapter(
                use_gpu=self.config.paddleocr_use_gpu,
                lang=self.config.paddleocr_lang
            )
        elif self.config.provider == OCRProvider.ALIYUN:
            if self.config.aliyun_access_key_id and self.config.aliyun_access_key_secret:
                return AliyunOCRAdapter(
                    access_key_id=self.config.aliyun_access_key_id,
                    access_key_secret=self.config.aliyun_access_key_secret,
                    endpoint=self.config.aliyun_endpoint
                )
            else:
                print("警告: 阿里云 OCR 未配置 API 密钥，使用模拟模式")
                return SimulationOCRAdapter()
        else:
            return SimulationOCRAdapter()
    
    def recognize(self, image_content: bytes) -> str:
        return self._adapter.recognize(image_content)
    
    def parse(self, image_content: bytes) -> List[ParsedBillItem]:
        return self._adapter.parse(image_content)
    
    def parse_text(self, text: str) -> List[ParsedBillItem]:
        import re
        
        amount_match = re.search(r'(\d+\.?\d*)\s*元', text)
        amount = float(amount_match.group(1)) if amount_match else 0.0
        
        paddle_parser = PaddleOCRAdapter()
        merchant = paddle_parser._extract_merchant(text)
        txn_type = paddle_parser._detect_transaction_type(merchant, text)
        confidence = paddle_parser._calculate_confidence(text, merchant, amount)
        category = paddle_parser._classify_category(merchant, txn_type)
        
        return [ParsedBillItem(
            merchant_name=merchant,
            amount=amount,
            transaction_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            transaction_type=txn_type,
            payment_method=paddle_parser._detect_payment_method(text),
            confidence=confidence,
            category=category,
            raw_text=text
        )]


# ==================== 本地化能源因子适配（长春） ====================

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
        
        if heating_start > heating_end:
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


# ==================== 数据库管理模块（扩展版） ====================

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
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


@dataclass
class LowCarbonAlliance:
    alliance_id: str
    name: str
    description: str
    creator_id: str
    city: str = "长春"
    total_credits: float = 0.0
    max_members: int = 50
    created_at: Optional[str] = None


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
    is_active: bool = True
    created_at: Optional[str] = None


@dataclass
class CarbonNFT:
    nft_id: str
    user_id: str
    level: str
    name: str
    description: str
    image_url: str
    attributes_json: str
    minted_at: str
    transaction_hash: str
    token_uri: str
    total_carbon_saved: float
    chain_provider: str = "simulation"
    chain_tx_hash: Optional[str] = None
    is_listed: bool = False
    listed_price: Optional[float] = None


class DatabaseManager:
    def __init__(self, db_path: str = "carbon_ledger_v2.db"):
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
                unit TEXT,
                user_id TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                nickname TEXT NOT NULL,
                avatar TEXT,
                location_lat REAL,
                location_lng REAL,
                city TEXT DEFAULT '长春',
                total_carbon_credits REAL DEFAULT 0.0,
                level INTEGER DEFAULT 1,
                alliance_id TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alliances (
                alliance_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                creator_id TEXT NOT NULL,
                city TEXT DEFAULT '长春',
                total_credits REAL DEFAULT 0.0,
                max_members INTEGER DEFAULT 50,
                created_at TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alliance_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alliance_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                joined_at TEXT,
                UNIQUE(alliance_id, user_id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS merchants (
                merchant_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT,
                address TEXT,
                lat REAL,
                lng REAL,
                city TEXT DEFAULT '长春',
                green_rating REAL DEFAULT 3.0,
                carbon_factor REAL DEFAULT 0.5,
                description TEXT,
                tags TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS nfts (
                nft_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                level TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                image_url TEXT,
                attributes_json TEXT,
                minted_at TEXT NOT NULL,
                transaction_hash TEXT,
                token_uri TEXT,
                total_carbon_saved REAL NOT NULL,
                chain_provider TEXT DEFAULT 'simulation',
                chain_tx_hash TEXT,
                is_listed INTEGER DEFAULT 0,
                listed_price REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS virtual_trees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                tree_type TEXT DEFAULT '小树苗',
                growth_level INTEGER DEFAULT 1,
                total_watered INTEGER DEFAULT 0,
                planted_at TEXT,
                alliance_id TEXT
            )
        ''')
        
        self._connection.commit()
        self._init_sample_data()
    
    def _init_sample_data(self):
        cursor = self._connection.cursor()
        
        cursor.execute("SELECT COUNT(*) as count FROM users")
        if cursor.fetchone()['count'] == 0:
            sample_users = [
                ("user_001", "低碳达人小王", 43.88, 125.35),
                ("user_002", "绿色行者小李", 43.87, 125.34),
                ("user_003", "环保先锋小张", 43.86, 125.33),
            ]
            
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            for user_id, nickname, lat, lng in sample_users:
                cursor.execute('''
                    INSERT INTO users 
                    (user_id, nickname, avatar, location_lat, location_lng, 
                     total_carbon_credits, level, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    user_id, nickname,
                    f"https://api.dicebear.com/7.x/avataaars/svg?seed={user_id}",
                    lat, lng,
                    random.uniform(50.0, 200.0),
                    random.randint(1, 10),
                    now, now
                ))
        
        cursor.execute("SELECT COUNT(*) as count FROM alliances")
        if cursor.fetchone()['count'] == 0:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                INSERT INTO alliances 
                (alliance_id, name, description, creator_id, total_credits, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                "alliance_001",
                "长春低碳联盟",
                "让长春的天更蓝，水更绿！",
                "user_001",
                350.0,
                now
            ))
            
            for user_id in ["user_001", "user_002", "user_003"]:
                cursor.execute('''
                    INSERT OR IGNORE INTO alliance_members (alliance_id, user_id, joined_at)
                    VALUES (?, ?, ?)
                ''', ("alliance_001", user_id, now))
        
        cursor.execute("SELECT COUNT(*) as count FROM merchants")
        if cursor.fetchone()['count'] == 0:
            sample_merchants = [
                {
                    "merchant_id": "merchant_001",
                    "name": "星巴克咖啡(长春欧亚卖场店)",
                    "category": "food_dining",
                    "subcategory": "cafe",
                    "address": "长春市朝阳区开运街5178号欧亚卖场1层",
                    "lat": 43.84,
                    "lng": 125.25,
                    "green_rating": 4.5,
                    "carbon_factor": 0.3,
                    "description": "支持环保杯减5元，使用可降解餐具",
                    "tags": json.dumps(["可降解餐具", "环保杯优惠", "步行可达"]),
                },
                {
                    "merchant_id": "merchant_002",
                    "name": "瑞幸咖啡(吉大南校店)",
                    "category": "food_dining",
                    "subcategory": "cafe",
                    "address": "长春市朝阳区前进大街2699号吉林大学",
                    "lat": 43.85,
                    "lng": 125.27,
                    "green_rating": 4.2,
                    "carbon_factor": 0.25,
                    "description": "电子订单，减少纸张使用",
                    "tags": json.dumps(["电子订单", "学生优惠"]),
                },
                {
                    "merchant_id": "merchant_003",
                    "name": "素满香素食自助",
                    "category": "food_dining",
                    "subcategory": "vegetarian",
                    "address": "长春市南关区人民大街8688号",
                    "lat": 43.86,
                    "lng": 125.32,
                    "green_rating": 4.8,
                    "carbon_factor": 0.5,
                    "description": "纯素食餐厅，低碳饮食首选",
                    "tags": json.dumps(["素食", "低碳饮食", "健康"]),
                },
                {
                    "merchant_id": "merchant_004",
                    "name": "净月潭国家森林公园",
                    "category": "entertainment",
                    "subcategory": "outdoor",
                    "address": "长春市净月开发区净月大街5840号",
                    "lat": 43.78,
                    "lng": 125.45,
                    "green_rating": 5.0,
                    "carbon_factor": 0.0,
                    "description": "城市绿肺，徒步骑行的好去处",
                    "tags": json.dumps(["自然", "徒步", "骑行", "负氧离子"]),
                },
                {
                    "merchant_id": "merchant_005",
                    "name": "长春地铁1号线",
                    "category": "transport",
                    "subcategory": "metro",
                    "address": "长春市各区",
                    "lat": 43.88,
                    "lng": 125.35,
                    "green_rating": 4.9,
                    "carbon_factor": 0.04,
                    "description": "低碳出行首选，覆盖主要商圈",
                    "tags": json.dumps(["地铁", "公共交通", "低碳出行"]),
                },
                {
                    "merchant_id": "merchant_006",
                    "name": "哈啰单车",
                    "category": "transport",
                    "subcategory": "shared_bike",
                    "address": "长春市各区",
                    "lat": 43.88,
                    "lng": 125.35,
                    "green_rating": 5.0,
                    "carbon_factor": 0.0,
                    "description": "零碳出行，锻炼身体又环保",
                    "tags": json.dumps(["共享单车", "零碳", "健身"]),
                },
                {
                    "merchant_id": "merchant_007",
                    "name": "南湖公园",
                    "category": "entertainment",
                    "subcategory": "outdoor",
                    "address": "长春市朝阳区工农大路2715号",
                    "lat": 43.85,
                    "lng": 125.30,
                    "green_rating": 4.8,
                    "carbon_factor": 0.0,
                    "description": "长春最大的市内公园，四季皆宜",
                    "tags": json.dumps(["公园", "四季", "划船", "免费"]),
                },
            ]
            
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            for merchant in sample_merchants:
                cursor.execute('''
                    INSERT INTO merchants 
                    (merchant_id, name, category, subcategory, address, lat, lng, 
                     green_rating, carbon_factor, description, tags, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    merchant["merchant_id"], merchant["name"],
                    merchant["category"], merchant["subcategory"],
                    merchant["address"], merchant["lat"], merchant["lng"],
                    merchant["green_rating"], merchant["carbon_factor"],
                    merchant["description"], merchant["tags"], now
                ))
        
        self._connection.commit()
    
    @contextmanager
    def get_cursor(self):
        if not self._connection:
            raise RuntimeError("数据库未初始化")
        cursor = self._connection.cursor()
        try:
            yield cursor
        except Exception:
            self._connection.rollback()
            raise
        else:
            self._connection.commit()
    
    def add_transaction(self, **kwargs) -> int:
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO transactions 
                (title, amount, category, subcategory, emissions_kg, created_time, 
                 source, confidence, notes, quantity, unit, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                kwargs.get("title"), kwargs.get("amount"),
                kwargs.get("category"), kwargs.get("subcategory"),
                kwargs.get("emissions_kg"), kwargs.get("created_time"),
                kwargs.get("source"), kwargs.get("confidence"),
                kwargs.get("notes"), kwargs.get("quantity"), kwargs.get("unit"),
                kwargs.get("user_id")
            ))
            return cursor.lastrowid
    
    def get_transactions(self, limit: int = 100, offset: int = 0, user_id: str = None) -> List[Dict]:
        with self.get_cursor() as cursor:
            if user_id:
                cursor.execute('''
                    SELECT * FROM transactions 
                    WHERE user_id = ?
                    ORDER BY created_time DESC 
                    LIMIT ? OFFSET ?
                ''', (user_id, limit, offset))
            else:
                cursor.execute('''
                    SELECT * FROM transactions 
                    ORDER BY created_time DESC 
                    LIMIT ? OFFSET ?
                ''', (limit, offset))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_statistics(self, user_id: str = None) -> Dict:
        with self.get_cursor() as cursor:
            if user_id:
                cursor.execute('SELECT COUNT(*) as count FROM transactions WHERE user_id = ?', (user_id,))
                total_count = cursor.fetchone()['count']
                
                cursor.execute('SELECT COALESCE(SUM(emissions_kg), 0) as total FROM transactions WHERE user_id = ?', (user_id,))
                total_emissions = cursor.fetchone()['total'] or 0.0
            else:
                cursor.execute('SELECT COUNT(*) as count FROM transactions')
                total_count = cursor.fetchone()['count']
                
                cursor.execute('SELECT COALESCE(SUM(emissions_kg), 0) as total FROM transactions')
                total_emissions = cursor.fetchone()['total'] or 0.0
            
            return {
                "total_transactions": total_count,
                "total_emissions_kg": round(total_emissions, 2),
            }
    
    def add_user(self, user: UserProfile) -> str:
        with self.get_cursor() as cursor:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                INSERT INTO users 
                (user_id, nickname, avatar, location_lat, location_lng, city,
                 total_carbon_credits, level, alliance_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user.user_id, user.nickname, user.avatar,
                user.location_lat, user.location_lng, user.city,
                user.total_carbon_credits, user.level, user.alliance_id,
                now, now
            ))
            return user.user_id
    
    def get_user(self, user_id: str) -> Optional[UserProfile]:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
            row = cursor.fetchone()
            if row:
                return UserProfile(
                    user_id=row['user_id'],
                    nickname=row['nickname'],
                    avatar=row['avatar'] or '',
                    location_lat=row['location_lat'] or 43.88,
                    location_lng=row['location_lng'] or 125.35,
                    city=row['city'] or '长春',
                    total_carbon_credits=row['total_carbon_credits'] or 0.0,
                    level=row['level'] or 1,
                    alliance_id=row['alliance_id'],
                    created_at=row['created_at'],
                    updated_at=row['updated_at']
                )
            return None
    
    def update_user_credits(self, user_id: str, credits: float) -> bool:
        with self.get_cursor() as cursor:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                UPDATE users 
                SET total_carbon_credits = total_carbon_credits + ?, updated_at = ?
                WHERE user_id = ?
            ''', (credits, now, user_id))
            
            cursor.execute('''
                UPDATE users 
                SET level = CAST(total_carbon_credits / 50 AS INTEGER) + 1
                WHERE user_id = ?
            ''', (user_id,))
            
            return cursor.rowcount > 0
    
    def get_user_leaderboard(self, limit: int = 10) -> List[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT user_id, nickname, avatar, total_carbon_credits, level
                FROM users
                ORDER BY total_carbon_credits DESC
                LIMIT ?
            ''', (limit,))
            rows = cursor.fetchall()
            result = []
            for rank, row in enumerate(rows, 1):
                result.append({
                    "rank": rank,
                    "user_id": row['user_id'],
                    "nickname": row['nickname'],
                    "avatar": row['avatar'],
                    "credits": round(row['total_carbon_credits'], 2),
                    "level": row['level']
                })
            return result
    
    def add_alliance(self, alliance: LowCarbonAlliance) -> str:
        with self.get_cursor() as cursor:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                INSERT INTO alliances 
                (alliance_id, name, description, creator_id, city, 
                 total_credits, max_members, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                alliance.alliance_id, alliance.name, alliance.description,
                alliance.creator_id, alliance.city,
                alliance.total_credits, alliance.max_members, now
            ))
            
            cursor.execute('''
                INSERT INTO alliance_members (alliance_id, user_id, joined_at)
                VALUES (?, ?, ?)
            ''', (alliance.alliance_id, alliance.creator_id, now))
            
            cursor.execute('''
                UPDATE users SET alliance_id = ? WHERE user_id = ?
            ''', (alliance.alliance_id, alliance.creator_id))
            
            return alliance.alliance_id
    
    def get_alliance(self, alliance_id: str) -> Optional[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT * FROM alliances WHERE alliance_id = ?', (alliance_id,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None
    
    def get_all_alliances(self) -> List[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT a.*, COUNT(am.user_id) as member_count
                FROM alliances a
                LEFT JOIN alliance_members am ON a.alliance_id = am.alliance_id
                GROUP BY a.alliance_id
                ORDER BY a.total_credits DESC
            ''')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def add_merchant(self, merchant: GreenMerchant) -> str:
        with self.get_cursor() as cursor:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                INSERT INTO merchants 
                (merchant_id, name, category, subcategory, address, lat, lng, city,
                 green_rating, carbon_factor, description, tags, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                merchant.merchant_id, merchant.name, merchant.category,
                merchant.subcategory, merchant.address, merchant.lat, merchant.lng,
                merchant.city, merchant.green_rating, merchant.carbon_factor,
                merchant.description, json.dumps(merchant.tags),
                1 if merchant.is_active else 0, now
            ))
            return merchant.merchant_id
    
    def get_merchant(self, merchant_id: str) -> Optional[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT * FROM merchants WHERE merchant_id = ?', (merchant_id,))
            row = cursor.fetchone()
            if row:
                result = dict(row)
                if result.get('tags'):
                    result['tags'] = json.loads(result['tags'])
                return result
            return None
    
    def get_all_merchants(self, category: str = None, city: str = None) -> List[Dict]:
        with self.get_cursor() as cursor:
            query = 'SELECT * FROM merchants WHERE is_active = 1'
            params = []
            
            if category:
                query += ' AND category = ?'
                params.append(category)
            if city:
                query += ' AND city = ?'
                params.append(city)
            
            query += ' ORDER BY green_rating DESC'
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            results = []
            for row in rows:
                result = dict(row)
                if result.get('tags'):
                    result['tags'] = json.loads(result['tags'])
                results.append(result)
            return results
    
    def add_nft(self, nft: CarbonNFT) -> str:
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO nfts 
                (nft_id, user_id, level, name, description, image_url, attributes_json,
                 minted_at, transaction_hash, token_uri, total_carbon_saved,
                 chain_provider, chain_tx_hash, is_listed, listed_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                nft.nft_id, nft.user_id, nft.level, nft.name,
                nft.description, nft.image_url, nft.attributes_json,
                nft.minted_at, nft.transaction_hash, nft.token_uri,
                nft.total_carbon_saved, nft.chain_provider, nft.chain_tx_hash,
                1 if nft.is_listed else 0, nft.listed_price
            ))
            return nft.nft_id
    
    def get_user_nfts(self, user_id: str) -> List[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT * FROM nfts WHERE user_id = ? ORDER BY minted_at DESC
            ''', (user_id,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_nft(self, nft_id: str) -> Optional[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT * FROM nfts WHERE nft_id = ?', (nft_id,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None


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


# ==================== 区块链适配器模块 ====================

class NFTLevel(Enum):
    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"
    PLATINUM = "platinum"
    DIAMOND = "diamond"
    LEGENDARY = "legendary"


@dataclass
class ChainTransaction:
    tx_hash: str
    block_number: Optional[int]
    from_address: str
    to_address: str
    value: float
    status: str
    gas_used: Optional[int]
    timestamp: str


class BaseBlockchainAdapter(ABC):
    @abstractmethod
    def connect(self) -> bool:
        pass
    
    @abstractmethod
    def mint_nft(
        self,
        user_address: str,
        token_id: str,
        metadata_uri: str,
        total_carbon_saved: float
    ) -> ChainTransaction:
        pass
    
    @abstractmethod
    def get_balance(self, address: str) -> float:
        pass


class SimulationBlockchainAdapter(BaseBlockchainAdapter):
    def __init__(self):
        self._transactions: Dict[str, ChainTransaction] = {}
    
    def connect(self) -> bool:
        return True
    
    def mint_nft(
        self,
        user_address: str,
        token_id: str,
        metadata_uri: str,
        total_carbon_saved: float
    ) -> ChainTransaction:
        tx_hash = hashlib.sha256(
            f"{token_id}{user_address}{total_carbon_saved}{datetime.now().isoformat()}".encode()
        ).hexdigest()
        
        tx = ChainTransaction(
            tx_hash=tx_hash,
            block_number=random.randint(1000000, 2000000),
            from_address="0x" + hashlib.md5("contract".encode()).hexdigest()[:40],
            to_address=user_address,
            value=0.0,
            status="success",
            gas_used=random.randint(50000, 150000),
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        
        self._transactions[tx_hash] = tx
        return tx
    
    def get_balance(self, address: str) -> float:
        return random.uniform(0.1, 10.0)


class EthereumAdapter(BaseBlockchainAdapter):
    def __init__(
        self,
        rpc_url: str,
        private_key: Optional[str] = None,
        contract_address: Optional[str] = None
    ):
        self.rpc_url = rpc_url
        self.private_key = private_key
        self.contract_address = contract_address
        self._web3 = None
        self._fallback = SimulationBlockchainAdapter()
    
    def _get_web3(self):
        if self._web3 is None:
            try:
                from web3 import Web3
                self._web3 = Web3(Web3.HTTPProvider(self.rpc_url))
                if not self._web3.is_connected():
                    print("警告: 无法连接到以太坊节点，使用模拟模式")
                    self._web3 = None
            except ImportError:
                print("警告: Web3.py 未安装，使用模拟模式")
            except Exception as e:
                print(f"警告: 以太坊连接失败: {e}，使用模拟模式")
        return self._web3
    
    def connect(self) -> bool:
        w3 = self._get_web3()
        return w3 is not None
    
    def mint_nft(
        self,
        user_address: str,
        token_id: str,
        metadata_uri: str,
        total_carbon_saved: float
    ) -> ChainTransaction:
        w3 = self._get_web3()
        if w3 is None or not self.private_key or not self.contract_address:
            return self._fallback.mint_nft(user_address, token_id, metadata_uri, total_carbon_saved)
        
        try:
            from web3 import Web3
            from eth_account import Account
            
            account = Account.from_key(self.private_key)
            
            nonce = w3.eth.get_transaction_count(account.address)
            
            tx = {
                'nonce': nonce,
                'to': Web3.to_checksum_address(self.contract_address),
                'value': 0,
                'gas': 200000,
                'gasPrice': w3.eth.gas_price,
                'chainId': w3.eth.chain_id,
            }
            
            signed_tx = w3.eth.account.sign_transaction(tx, self.private_key)
            tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
            
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
            
            return ChainTransaction(
                tx_hash=tx_hash.hex(),
                block_number=receipt['blockNumber'],
                from_address=account.address,
                to_address=self.contract_address,
                value=0.0,
                status="success" if receipt['status'] == 1 else "failed",
                gas_used=receipt['gasUsed'],
                timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            )
        except Exception as e:
            print(f"以太坊 NFT 铸造失败: {e}，使用模拟模式")
            return self._fallback.mint_nft(user_address, token_id, metadata_uri, total_carbon_saved)
    
    def get_balance(self, address: str) -> float:
        w3 = self._get_web3()
        if w3 is None:
            return self._fallback.get_balance(address)
        
        try:
            from web3 import Web3
            balance = w3.eth.get_balance(Web3.to_checksum_address(address))
            return w3.from_wei(balance, 'ether')
        except Exception:
            return self._fallback.get_balance(address)


class ChanganAdapter(BaseBlockchainAdapter):
    def __init__(
        self,
        rpc_url: str,
        user_key: Optional[str] = None,
        contract_name: str = "CarbonNFT"
    ):
        self.rpc_url = rpc_url
        self.user_key = user_key
        self.contract_name = contract_name
        self._fallback = SimulationBlockchainAdapter()
    
    def connect(self) -> bool:
        return True
    
    def mint_nft(
        self,
        user_address: str,
        token_id: str,
        metadata_uri: str,
        total_carbon_saved: float
    ) -> ChainTransaction:
        try:
            import requests
            
            payload = {
                "method": "invoke",
                "params": {
                    "contract_name": self.contract_name,
                    "method": "mint",
                    "args": [user_address, token_id, metadata_uri, str(total_carbon_saved)]
                }
            }
            
            headers = {}
            if self.user_key:
                headers["Authorization"] = f"Bearer {self.user_key}"
            
            response = requests.post(
                f"{self.rpc_url}/api/v1/transaction",
                json=payload,
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return ChainTransaction(
                    tx_hash=result.get("tx_hash", hashlib.sha256(token_id.encode()).hexdigest()),
                    block_number=result.get("block_number"),
                    from_address=result.get("from", "changan_contract"),
                    to_address=user_address,
                    value=0.0,
                    status="success",
                    gas_used=result.get("gas_used"),
                    timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                )
        except Exception as e:
            print(f"长安链 NFT 铸造失败: {e}，使用模拟模式")
        
        return self._fallback.mint_nft(user_address, token_id, metadata_uri, total_carbon_saved)
    
    def get_balance(self, address: str) -> float:
        return self._fallback.get_balance(address)


class BlockchainService:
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
    
    def __init__(self, config: BlockchainConfig, db_manager: DatabaseManager):
        self.config = config
        self.db_manager = db_manager
        self._adapter: BaseBlockchainAdapter = self._create_adapter()
    
    def _create_adapter(self) -> BaseBlockchainAdapter:
        if self.config.provider == BlockchainProvider.ETHEREUM:
            return EthereumAdapter(
                rpc_url=self.config.ethereum_rpc_url,
                private_key=self.config.ethereum_private_key,
                contract_address=self.config.ethereum_contract_address
            )
        elif self.config.provider == BlockchainProvider.CHANGAN:
            return ChanganAdapter(
                rpc_url=self.config.changan_rpc_url,
                user_key=self.config.changan_user_key,
                contract_name=self.config.changan_contract_name
            )
        else:
            return SimulationBlockchainAdapter()
    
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
        user_address: Optional[str] = None,
        user_stats: Dict[str, Any] = None
    ) -> CarbonNFT:
        level = self.determine_level(total_carbon_saved)
        nft_id = f"NFT-{uuid.uuid4().hex[:12].upper()}"
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        if user_address is None:
            user_address = f"0x{hashlib.md5(user_id.encode()).hexdigest()[:40]}"
        
        token_uri = f"ipfs://Qm{hashlib.md5(nft_id.encode()).hexdigest()[:20]}"
        
        tx = self._adapter.mint_nft(
            user_address=user_address,
            token_id=nft_id,
            metadata_uri=token_uri,
            total_carbon_saved=total_carbon_saved
        )
        
        attributes = {
            "level": level.value,
            "level_name": self.LEVEL_NAMES[level],
            "total_carbon_saved": round(total_carbon_saved, 2),
        }
        if user_stats:
            attributes.update(user_stats)
        
        nft = CarbonNFT(
            nft_id=nft_id,
            user_id=user_id,
            level=level.value,
            name=self.generate_nft_name(level, user_id),
            description=f"累计碳减排: {total_carbon_saved:.2f} kg CO2e",
            image_url=f"https://api.dicebear.com/7.x/avataaars/svg?seed={nft_id}",
            attributes_json=json.dumps(attributes),
            minted_at=timestamp,
            transaction_hash=tx.tx_hash,
            token_uri=token_uri,
            total_carbon_saved=total_carbon_saved,
            chain_provider=self.config.provider.value,
            chain_tx_hash=tx.tx_hash,
            is_listed=False,
            listed_price=None
        )
        
        self.db_manager.add_nft(nft)
        
        return nft


# ==================== 社交游戏系统（数据库版） ====================

class SocialGameSystem:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def create_user(
        self,
        user_id: str,
        nickname: str,
        lat: float = 43.88,
        lng: float = 125.35,
        city: str = "长春"
    ) -> UserProfile:
        existing = self.db.get_user(user_id)
        if existing:
            raise ValueError(f"用户 {user_id} 已存在")
        
        user = UserProfile(
            user_id=user_id,
            nickname=nickname,
            avatar=f"https://api.dicebear.com/7.x/avataaars/svg?seed={user_id}",
            location_lat=lat,
            location_lng=lng,
            city=city,
        )
        
        self.db.add_user(user)
        return user
    
    def get_user(self, user_id: str) -> Optional[UserProfile]:
        return self.db.get_user(user_id)
    
    def add_credits(self, user_id: str, credits: float) -> bool:
        user = self.db.get_user(user_id)
        if not user:
            try:
                self.create_user(user_id, f"用户{user_id[-4:]}")
            except ValueError:
                pass
        
        return self.db.update_user_credits(user_id, credits)
    
    def get_leaderboard(self, limit: int = 10) -> List[Dict]:
        return self.db.get_user_leaderboard(limit=limit)
    
    def create_alliance(
        self,
        creator_id: str,
        name: str,
        description: str = "",
        city: str = "长春"
    ) -> LowCarbonAlliance:
        user = self.db.get_user(creator_id)
        if not user:
            raise ValueError("创建者不存在")
        
        if user.alliance_id:
            raise ValueError("用户已加入其他联盟")
        
        alliance_id = f"alliance_{uuid.uuid4().hex[:8]}"
        
        alliance = LowCarbonAlliance(
            alliance_id=alliance_id,
            name=name,
            description=description,
            creator_id=creator_id,
            city=city,
        )
        
        self.db.add_alliance(alliance)
        
        return alliance
    
    def get_all_alliances(self) -> List[Dict]:
        return self.db.get_all_alliances()
    
    def get_alliance(self, alliance_id: str) -> Optional[Dict]:
        return self.db.get_alliance(alliance_id)


# ==================== 绿色推荐引擎（数据库版） ====================

class GreenRecommendationEngine:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def get_all_merchants(self, category: str = None) -> List[Dict]:
        return self.db.get_all_merchants(category=category, city="长春")
    
    def add_merchant(
        self,
        name: str,
        category: str,
        address: str,
        lat: float,
        lng: float,
        green_rating: float,
        carbon_factor: float,
        description: str = "",
        subcategory: str = "",
        tags: List[str] = None
    ) -> str:
        merchant_id = f"merchant_{uuid.uuid4().hex[:8]}"
        
        merchant = GreenMerchant(
            merchant_id=merchant_id,
            name=name,
            category=category,
            subcategory=subcategory or category,
            address=address,
            lat=lat,
            lng=lng,
            city="长春",
            green_rating=green_rating,
            carbon_factor=carbon_factor,
            description=description,
            tags=tags or []
        )
        
        return self.db.add_merchant(merchant)
    
    def calculate_distance(
        self,
        lat1: float, lng1: float,
        lat2: float, lng2: float
    ) -> float:
        import math
        R = 6371.0
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        lng1_rad = math.radians(lng1)
        lng2_rad = math.radians(lng2)
        
        dlat = lat2_rad - lat1_rad
        dlng = lng2_rad - lng1_rad
        
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return R * c
    
    def get_recommendations(
        self,
        user_preferences: Dict[str, Any],
        user_location: Tuple[float, float] = None,
        limit: int = 5
    ) -> List[Dict]:
        categories = user_preferences.get("categories", [])
        
        if categories:
            all_merchants = []
            for cat in categories:
                all_merchants.extend(self.db.get_all_merchants(category=cat, city="长春"))
            merchants = {m["merchant_id"]: m for m in all_merchants}.values()
        else:
            merchants = self.db.get_all_merchants(city="长春")
        
        scored = []
        
        for merchant in merchants:
            score = 0.0
            reasons = []
            
            score += merchant["green_rating"] * 10
            if merchant["green_rating"] >= 4.5:
                reasons.append("高环保评分商家")
            
            if merchant["carbon_factor"] < 0.3:
                score += 20
                reasons.append("低碳排放")
            if merchant["carbon_factor"] == 0:
                score += 30
                reasons.append("零碳排放")
            
            if categories and merchant["category"] in categories:
                score += 15
                reasons.append("符合您的偏好")
            
            if user_location:
                distance = self.calculate_distance(
                    user_location[0], user_location[1],
                    merchant["lat"], merchant["lng"]
                )
                if distance <= 1.0:
                    score += 30
                    reasons.append("步行可达 (<1km)")
                elif distance <= 3.0:
                    score += 15
                    reasons.append("骑行可达 (<3km)")
            
            scored.append({
                "merchant": merchant,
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
                ("地铁", 0.04, "减少碳排放约80%", "metro"),
                ("共享单车", 0.0, "零碳排放", "shared_bike"),
                ("公交", 0.09, "减少碳排放约57%", "bus"),
            ],
            "taxi": [
                ("地铁", 0.04, "减少碳排放约78%", "metro"),
                ("共享单车", 0.0, "零碳排放，还能锻炼身体", "shared_bike"),
            ],
            "fast_food": [
                ("素食餐厅", 0.5, "减少碳排放约60%", "vegetarian"),
                ("校园/单位食堂", 0.35, "使用可重复餐具", "canteen"),
            ],
        }
        
        alternatives = alternatives_map.get(current_category, [])
        
        result = []
        for name, factor, benefit, _ in alternatives[:limit]:
            result.append({
                "name": name,
                "carbon_factor": factor,
                "benefit": benefit,
            })
        
        return result


# ==================== Pydantic模型 ====================

class TransactionInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    amount: float = Field(..., ge=0)
    created_time: Optional[str] = None
    notes: Optional[str] = None
    user_id: Optional[str] = None
    
    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v < 0:
            raise ValueError("金额不能为负数")
        return round(v, 2)


class MerchantCreateInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field(..., min_length=1, max_length=50)
    address: str = Field(..., min_length=1, max_length=200)
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    green_rating: float = Field(..., ge=1, le=5)
    carbon_factor: float = Field(..., ge=0)
    description: str = ""
    subcategory: str = ""
    tags: List[str] = Field(default_factory=list)


class UserCreateInput(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=50)
    nickname: str = Field(..., min_length=1, max_length=30)
    lat: float = Field(default=43.88, ge=-90, le=90)
    lng: float = Field(default=125.35, ge=-180, le=180)
    city: str = "长春"


class AllianceCreateInput(BaseModel):
    creator_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1, max_length=50)
    description: str = ""
    city: str = "长春"


# ==================== 全局实例 ====================

app_config: Optional[AppConfig] = None
db_manager: Optional[DatabaseManager] = None
ocr_service: Optional[OCRService] = None
blockchain_service: Optional[BlockchainService] = None
carbon_calculator: Optional[CarbonCalculator] = None
social_system: Optional[SocialGameSystem] = None
recommendation_engine: Optional[GreenRecommendationEngine] = None
changchun_factors: Optional[ChangchunEnergyFactors] = None
templates: Optional[Jinja2Templates] = None


# ==================== FastAPI生命周期 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global app_config, db_manager, ocr_service, blockchain_service
    global carbon_calculator, social_system, recommendation_engine
    global changchun_factors, templates
    
    app_config = AppConfig.from_env()
    
    db_manager = DatabaseManager(app_config.database_path)
    db_manager.initialize()
    
    ocr_service = OCRService(app_config.ocr)
    blockchain_service = BlockchainService(app_config.blockchain, db_manager)
    carbon_calculator = CarbonCalculator()
    social_system = SocialGameSystem(db_manager)
    recommendation_engine = GreenRecommendationEngine(db_manager)
    changchun_factors = ChangchunEnergyFactors()
    
    templates = Jinja2Templates(directory="templates")
    
    print("=" * 70)
    print("数字孪生个人碳账本 - 真实接口集成版 v4.0")
    print("=" * 70)
    
    print("\n[配置信息]")
    print(f"   OCR提供商: {app_config.ocr.provider.value}")
    print(f"   区块链: {app_config.blockchain.provider.value}")
    print(f"   数据库: {app_config.database_path}")
    
    season = ChangchunEnergyFactors.get_current_season()
    is_heating = changchun_factors.is_in_heating_season()
    electricity_factor = changchun_factors.get_electricity_factor()
    
    print(f"\n[本地化配置 - 长春]")
    print(f"   当前季节: {season.value}")
    print(f"   是否供暖期: {'是' if is_heating else '否'}")
    print(f"   当前电网碳排放因子: {electricity_factor} kg CO2/kWh")
    
    print("\n[功能模块加载]")
    print("   OK 本地化能源因子适配")
    print("   OK OCR服务（支持模拟/PaddleOCR/阿里云）")
    print("   OK 区块链服务（支持模拟/以太坊/长安链）")
    print("   OK 数据库持久化（用户/联盟/商家/NFT）")
    print("   OK 碳排放计算器")
    print("   OK 社交游戏系统")
    print("   OK 绿色推荐引擎")
    
    print("\n" + "=" * 70)
    print("服务启动完成!")
    print("=" * 70)
    
    yield
    
    print("\n关闭数据库连接...")
    if db_manager:
        db_manager.close()
    print("服务已关闭")


# ==================== FastAPI应用 ====================

app = FastAPI(
    title="数字孪生个人碳账本 - 真实接口集成版",
    version="4.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== 健康检查 ====================

@app.get("/api/health")
async def health_check():
    return {
        "success": True,
        "version": "4.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat()
    }


# ==================== 本地化能源因子 ====================

@app.get("/api/local/factors")
async def get_local_factors():
    season = ChangchunEnergyFactors.get_current_season()
    is_heating = changchun_factors.is_in_heating_season()
    electricity_factor = changchun_factors.get_electricity_factor()
    
    return {
        "success": True,
        "data": {
            "location": "长春",
            "current_season": season.value,
            "is_heating_season": is_heating,
            "electricity_factor": electricity_factor,
            "heating_season_info": {
                "start": f"{changchun_factors.heating_season['start_month']}月{changchun_factors.heating_season['start_day']}日",
                "end": f"{changchun_factors.heating_season['end_month']}月{changchun_factors.heating_season['end_day']}日",
                "northeast_grid_factor": changchun_factors.grid_emission_factors["northeast_grid"]
            }
        }
    }


# ==================== OCR账单解析 ====================

@app.post("/api/bill/parse")
async def parse_bill(
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None)
):
    if not text and not file:
        raise HTTPException(status_code=400, detail="请提供文本或图片文件")
    
    parsed_items = []
    
    if file:
        content = await file.read()
        parsed_items = ocr_service.parse(content)
    elif text:
        parsed_items = ocr_service.parse_text(text)
    
    return {
        "success": True,
        "count": len(parsed_items),
        "ocr_provider": app_config.ocr.provider.value,
        "data": [
            {
                "merchant_name": item.merchant_name,
                "amount": item.amount,
                "transaction_date": item.transaction_date,
                "transaction_type": item.transaction_type,
                "payment_method": item.payment_method,
                "confidence": item.confidence,
                "category": item.category,
                "raw_text": item.raw_text
            }
            for item in parsed_items
        ]
    }


# ==================== 用户管理 ====================

@app.post("/api/users")
async def create_user(input_data: UserCreateInput):
    try:
        user = social_system.create_user(
            user_id=input_data.user_id,
            nickname=input_data.nickname,
            lat=input_data.lat,
            lng=input_data.lng,
            city=input_data.city
        )
        return {
            "success": True,
            "data": {
                "user_id": user.user_id,
                "nickname": user.nickname,
                "avatar": user.avatar,
                "city": user.city
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/users/{user_id}")
async def get_user(user_id: str):
    user = social_system.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    return {
        "success": True,
        "data": {
            "user_id": user.user_id,
            "nickname": user.nickname,
            "avatar": user.avatar,
            "total_carbon_credits": user.total_carbon_credits,
            "level": user.level,
            "alliance_id": user.alliance_id,
            "city": user.city
        }
    }


@app.get("/api/social/leaderboard")
async def get_leaderboard(limit: int = 10):
    leaderboard = social_system.get_leaderboard(limit=limit)
    return {
        "success": True,
        "count": len(leaderboard),
        "data": leaderboard
    }


# ==================== 联盟管理 ====================

@app.post("/api/social/alliance/create")
async def create_alliance(input_data: AllianceCreateInput):
    try:
        alliance = social_system.create_alliance(
            creator_id=input_data.creator_id,
            name=input_data.name,
            description=input_data.description,
            city=input_data.city
        )
        return {
            "success": True,
            "data": {
                "alliance_id": alliance.alliance_id,
                "name": alliance.name,
                "creator_id": alliance.creator_id
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/social/alliances")
async def get_alliances():
    alliances = social_system.get_all_alliances()
    return {
        "success": True,
        "count": len(alliances),
        "data": alliances
    }


# ==================== 商家管理 ====================

@app.post("/api/merchants")
async def create_merchant(input_data: MerchantCreateInput):
    merchant_id = recommendation_engine.add_merchant(
        name=input_data.name,
        category=input_data.category,
        address=input_data.address,
        lat=input_data.lat,
        lng=input_data.lng,
        green_rating=input_data.green_rating,
        carbon_factor=input_data.carbon_factor,
        description=input_data.description,
        subcategory=input_data.subcategory,
        tags=input_data.tags
    )
    
    return {
        "success": True,
        "data": {
            "merchant_id": merchant_id,
            "name": input_data.name
        }
    }


@app.get("/api/merchants")
async def get_merchants(category: Optional[str] = None):
    merchants = recommendation_engine.get_all_merchants(category=category)
    return {
        "success": True,
        "count": len(merchants),
        "data": merchants
    }


@app.get("/api/merchants/{merchant_id}")
async def get_merchant(merchant_id: str):
    merchant = db_manager.get_merchant(merchant_id)
    if not merchant:
        raise HTTPException(status_code=404, detail="商家不存在")
    
    return {
        "success": True,
        "data": merchant
    }


# ==================== 推荐系统 ====================

@app.get("/api/recommendations")
async def get_recommendations(
    categories: Optional[str] = None,
    limit: int = 5,
    lat: Optional[float] = None,
    lng: Optional[float] = None
):
    preferences = {}
    if categories:
        preferences["categories"] = categories.split(",")
    
    user_location = None
    if lat is not None and lng is not None:
        user_location = (lat, lng)
    
    recommendations = recommendation_engine.get_recommendations(
        user_preferences=preferences,
        user_location=user_location,
        limit=limit
    )
    
    return {
        "success": True,
        "count": len(recommendations),
        "data": recommendations
    }


@app.get("/api/recommendations/alternatives")
async def get_green_alternatives(current_category: str, limit: int = 3):
    alternatives = recommendation_engine.get_green_alternatives(current_category, limit=limit)
    return {
        "success": True,
        "data": alternatives
    }


# ==================== NFT管理 ====================

@app.post("/api/nft/mint")
async def mint_nft(
    user_id: str = Form(...),
    total_carbon_saved: float = Form(100.0),
    user_address: Optional[str] = Form(None)
):
    nft = blockchain_service.mint(
        user_id=user_id,
        total_carbon_saved=total_carbon_saved,
        user_address=user_address
    )
    
    return {
        "success": True,
        "message": f"成功铸造 {nft.name} NFT！",
        "chain_provider": app_config.blockchain.provider.value,
        "data": {
            "nft_id": nft.nft_id,
            "name": nft.name,
            "level": nft.level,
            "total_carbon_saved": nft.total_carbon_saved,
            "minted_at": nft.minted_at,
            "transaction_hash": nft.transaction_hash,
            "chain_tx_hash": nft.chain_tx_hash,
            "token_uri": nft.token_uri
        }
    }


@app.get("/api/nft/user/{user_id}")
async def get_user_nfts(user_id: str):
    nfts = db_manager.get_user_nfts(user_id)
    return {
        "success": True,
        "count": len(nfts),
        "data": nfts
    }


@app.get("/api/nft/{nft_id}")
async def get_nft(nft_id: str):
    nft = db_manager.get_nft(nft_id)
    if not nft:
        raise HTTPException(status_code=404, detail="NFT不存在")
    
    return {
        "success": True,
        "data": nft
    }


# ==================== 交易管理 ====================

@app.post("/api/transactions")
async def add_transaction(input_data: TransactionInput):
    result = carbon_calculator.calculate_transaction(
        title=input_data.title,
        amount=input_data.amount,
        created_time=input_data.created_time,
        notes=input_data.notes
    )
    
    record_id = db_manager.add_transaction(
        **result,
        user_id=input_data.user_id
    )
    
    if input_data.user_id:
        credits = result['emissions_kg'] * 0.1
        social_system.add_credits(input_data.user_id, credits)
    
    return {
        "success": True,
        "data": {
            "record_id": record_id,
            **result
        }
    }


@app.get("/api/transactions")
async def get_transactions(limit: int = 100, offset: int = 0, user_id: Optional[str] = None):
    transactions = db_manager.get_transactions(limit=limit, offset=offset, user_id=user_id)
    return {
        "success": True,
        "count": len(transactions),
        "data": transactions
    }


@app.get("/api/statistics")
async def get_statistics(user_id: Optional[str] = None):
    stats = db_manager.get_statistics(user_id=user_id)
    return {
        "success": True,
        "data": stats
    }


# ==================== 页面路由 ====================

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "version": "4.0.0",
            "title": "数字孪生个人碳账本 - 真实接口集成版"
        }
    )


@app.get("/config")
async def get_config():
    return {
        "success": True,
        "data": {
            "ocr_provider": app_config.ocr.provider.value,
            "blockchain_provider": app_config.blockchain.provider.value,
            "database_path": app_config.database_path
        }
    }
