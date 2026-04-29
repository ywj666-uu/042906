#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数字孪生个人碳账本 - 简化可运行原型
Digital Twin Personal Carbon Ledger - Simplified Runable Prototype

核心功能：
1. 数据录入 - 支持手动输入消费/出行/能源数据
2. 碳排放计算 - 内嵌碳排放因子库
3. 数据存储 - SQLite数据库持久化
4. 可视化展示 - Web界面展示数据
"""

import sqlite3
import json
import os
from datetime import datetime, date, timedelta
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict

from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware


# ==================== 碳排放因子库（内嵌） ====================

CARBON_FACTORS = {
    "transport": {
        "gasoline_car": {"factor": 0.21, "unit": "kg CO2/km", "description": "汽油轿车", "uncertainty": 0.15},
        "electric_car": {"factor": 0.05, "unit": "kg CO2/km", "description": "电动汽车", "uncertainty": 0.2},
        "taxi": {"factor": 0.18, "unit": "kg CO2/km", "description": "出租车", "uncertainty": 0.12},
        "bus": {"factor": 0.08, "unit": "kg CO2/km", "description": "公共汽车", "uncertainty": 0.1},
        "metro": {"factor": 0.04, "unit": "kg CO2/km", "description": "地铁/轻轨", "uncertainty": 0.08},
        "high_speed_train": {"factor": 0.03, "unit": "kg CO2/km", "description": "高铁", "uncertainty": 0.06},
        "train": {"factor": 0.06, "unit": "kg CO2/km", "description": "普通火车", "uncertainty": 0.1},
        "flight_domestic": {"factor": 0.255, "unit": "kg CO2/km", "description": "国内航班", "uncertainty": 0.2},
        "flight_international": {"factor": 0.195, "unit": "kg CO2/km", "description": "国际航班", "uncertainty": 0.25},
        "bicycle": {"factor": 0.0, "unit": "kg CO2/km", "description": "自行车", "uncertainty": 0.0},
        "walking": {"factor": 0.0, "unit": "kg CO2/km", "description": "步行", "uncertainty": 0.0},
    },
    
    "shopping": {
        "clothing": {"factor": 12.0, "unit": "kg CO2/100元", "description": "服装", "uncertainty": 0.2},
        "electronics": {"factor": 15.0, "unit": "kg CO2/100元", "description": "电子产品", "uncertainty": 0.25},
        "food_groceries": {"factor": 8.0, "unit": "kg CO2/100元", "description": "食品杂货", "uncertainty": 0.15},
        "household": {"factor": 10.0, "unit": "kg CO2/100元", "description": "家居用品", "uncertainty": 0.18},
        "books": {"factor": 5.0, "unit": "kg CO2/100元", "description": "书籍文具", "uncertainty": 0.1},
        "beauty": {"factor": 18.0, "unit": "kg CO2/100元", "description": "美妆个护", "uncertainty": 0.22},
        "sports": {"factor": 9.0, "unit": "kg CO2/100元", "description": "运动户外", "uncertainty": 0.15},
    },
    
    "food_dining": {
        "restaurant": {"factor": 2.5, "unit": "kg CO2/餐", "description": "餐厅用餐", "uncertainty": 0.2},
        "fast_food": {"factor": 1.8, "unit": "kg CO2/餐", "description": "快餐", "uncertainty": 0.15},
        "cafe": {"factor": 0.5, "unit": "kg CO2/杯", "description": "咖啡店", "uncertainty": 0.12},
        "takeout": {"factor": 2.2, "unit": "kg CO2/餐", "description": "外卖", "uncertainty": 0.18},
        "meat_heavy": {"factor": 6.0, "unit": "kg CO2/餐", "description": "肉类为主", "uncertainty": 0.25},
        "vegetarian": {"factor": 2.0, "unit": "kg CO2/餐", "description": "素食", "uncertainty": 0.15},
    },
    
    "home_energy": {
        "electricity": {"factor": 0.5839, "unit": "kg CO2/kWh", "description": "电力消耗", "uncertainty": 0.15},
        "natural_gas": {"factor": 2.0, "unit": "kg CO2/m³", "description": "天然气", "uncertainty": 0.1},
        "heating": {"factor": 0.8, "unit": "kg CO2/kWh", "description": "供暖", "uncertainty": 0.15},
        "water": {"factor": 0.3, "unit": "kg CO2/吨", "description": "用水", "uncertainty": 0.12},
        "air_conditioner": {"factor": 0.8, "unit": "kg CO2/小时", "description": "空调", "uncertainty": 0.2},
        "refrigerator": {"factor": 0.1, "unit": "kg CO2/天", "description": "冰箱", "uncertainty": 0.1},
        "lighting": {"factor": 0.05, "unit": "kg CO2/小时", "description": "照明", "uncertainty": 0.08},
        "washing_machine": {"factor": 0.5, "unit": "kg CO2/次", "description": "洗衣机", "uncertainty": 0.15},
    },
    
    "entertainment": {
        "movie": {"factor": 1.5, "unit": "kg CO2/次", "description": "电影院", "uncertainty": 0.15},
        "gym": {"factor": 0.8, "unit": "kg CO2/次", "description": "健身房", "uncertainty": 0.12},
        "travel_leisure": {"factor": 10.0, "unit": "kg CO2/次", "description": "休闲旅游", "uncertainty": 0.3},
        "online_streaming": {"factor": 0.05, "unit": "kg CO2/小时", "description": "在线流媒体", "uncertainty": 0.1},
    },
}

# 关键词映射表（用于自动识别分类）
KEYWORD_MAPPING = {
    "transport": {
        "gasoline_car": ["加油", "汽油", "汽车加油", "中石油", "中石化"],
        "taxi": ["滴滴", "出租车", "打车", "出行服务", "专车"],
        "bus": ["公交", "巴士", "公交车"],
        "metro": ["地铁", "轻轨", "轨道交通"],
        "high_speed_train": ["高铁", "动车", "G字头", "D字头"],
        "train": ["火车", "普快", "K字头", "T字头"],
        "flight_domestic": ["机票", "航班", "南航", "国航", "东航", "海航", "国内航班"],
        "bicycle": ["共享单车", "哈啰", "美团单车", "骑车"],
    },
    "shopping": {
        "clothing": ["服装", "衣服", "裤子", "鞋子", "外套", "优衣库", "海澜之家", "耐克", "阿迪"],
        "electronics": ["手机", "电脑", "耳机", "相机", "京东", "苏宁", "国美", "数码"],
        "food_groceries": ["超市", "沃尔玛", "家乐福", "永辉", "买菜", "生鲜", "水果", "蔬菜"],
        "books": ["书店", "当当", "图书", "文具", "教材"],
        "beauty": ["化妆品", "护肤品", "口红", "面膜", "屈臣氏", "丝芙兰"],
        "sports": ["运动", "健身器材", "耐克", "安踏", "李宁"],
    },
    "food_dining": {
        "restaurant": ["餐厅", "饭店", "酒楼", "海底捞", "外婆家", "西贝"],
        "fast_food": ["麦当劳", "肯德基", "汉堡王", "必胜客", "华莱士", "德克士"],
        "cafe": ["星巴克", "瑞幸", "咖啡", "COSTA", "奶茶", "喜茶", "奈雪"],
        "takeout": ["外卖", "饿了么", "美团外卖", "订餐"],
        "meat_heavy": ["烤肉", "火锅", "牛排", "羊肉", "猪肉"],
        "vegetarian": ["素食", "蔬菜沙拉", "轻食", "沙拉"],
    },
    "home_energy": {
        "electricity": ["电费", "电力", "交电费", "电网"],
        "natural_gas": ["燃气", "天然气", "煤气"],
        "water": ["水费", "水务"],
    },
}


# ==================== 数据模型 ====================

@dataclass
class TransactionRecord:
    id: Optional[int]
    title: str
    amount: float
    category: str
    subcategory: str
    emissions_kg: float
    created_time: str
    source: str
    confidence: float
    notes: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None


@dataclass
class CarbonCredit:
    id: Optional[int]
    amount: float
    source: str
    description: str
    created_time: str
    is_used: bool = False


@dataclass
class DailySummary:
    date_str: str
    total_emissions: float
    category_breakdown: Dict[str, float]
    transaction_count: int


# ==================== 数据库管理 ====================

class DatabaseManager:
    def __init__(self, db_path: str = "carbon_ledger.db"):
        self.db_path = db_path
        self._is_memory = db_path == ':memory:'
        self._conn = None
        self._init_db()
    
    def _get_connection(self):
        if self._is_memory:
            if self._conn is None:
                self._conn = sqlite3.connect(self.db_path)
                self._conn.row_factory = sqlite3.Row
            return self._conn
        else:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
    
    def _close_connection(self, conn):
        if not self._is_memory:
            conn.close()
    
    def _init_db(self):
        conn = self._get_connection()
        cursor = conn.cursor()
        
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
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS carbon_credits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                source TEXT NOT NULL,
                description TEXT NOT NULL,
                created_time TEXT NOT NULL,
                is_used INTEGER DEFAULT 0
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_transactions_date 
            ON transactions(created_time)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_transactions_category 
            ON transactions(category)
        ''')
        
        conn.commit()
        self._close_connection(conn)
    
    def add_transaction(self, record: TransactionRecord) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO transactions 
            (title, amount, category, subcategory, emissions_kg, created_time, 
             source, confidence, notes, quantity, unit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            record.title, record.amount, record.category, record.subcategory,
            record.emissions_kg, record.created_time, record.source,
            record.confidence, record.notes, record.quantity, record.unit
        ))
        
        record_id = cursor.lastrowid
        conn.commit()
        self._close_connection(conn)
        return record_id
    
    def get_transactions(self, limit: int = 100, offset: int = 0) -> List[TransactionRecord]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM transactions 
            ORDER BY created_time DESC 
            LIMIT ? OFFSET ?
        ''', (limit, offset))
        
        rows = cursor.fetchall()
        self._close_connection(conn)
        
        return [self._row_to_transaction(row) for row in rows]
    
    def get_transactions_by_date_range(self, start_date: str, end_date: str) -> List[TransactionRecord]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM transactions 
            WHERE created_time >= ? AND created_time <= ?
            ORDER BY created_time ASC
        ''', (start_date, end_date))
        
        rows = cursor.fetchall()
        self._close_connection(conn)
        
        return [self._row_to_transaction(row) for row in rows]
    
    def get_transaction_by_id(self, record_id: int) -> Optional[TransactionRecord]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM transactions WHERE id = ?', (record_id,))
        row = cursor.fetchone()
        self._close_connection(conn)
        
        if row:
            return self._row_to_transaction(row)
        return None
    
    def delete_transaction(self, record_id: int) -> bool:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM transactions WHERE id = ?', (record_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        self._close_connection(conn)
        return deleted
    
    def _row_to_transaction(self, row) -> TransactionRecord:
        return TransactionRecord(
            id=row['id'],
            title=row['title'],
            amount=row['amount'],
            category=row['category'],
            subcategory=row['subcategory'],
            emissions_kg=row['emissions_kg'],
            created_time=row['created_time'],
            source=row['source'],
            confidence=row['confidence'],
            notes=row['notes'],
            quantity=row['quantity'],
            unit=row['unit']
        )
    
    def add_credit(self, credit: CarbonCredit) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO carbon_credits (amount, source, description, created_time, is_used)
            VALUES (?, ?, ?, ?, ?)
        ''', (credit.amount, credit.source, credit.description, credit.created_time, 1 if credit.is_used else 0))
        
        credit_id = cursor.lastrowid
        conn.commit()
        self._close_connection(conn)
        return credit_id
    
    def get_total_credits(self) -> float:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COALESCE(SUM(amount), 0) as total 
            FROM carbon_credits 
            WHERE is_used = 0
        ''')
        result = cursor.fetchone()
        self._close_connection(conn)
        
        return result['total'] if result else 0.0
    
    def get_statistics(self) -> Dict:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) as count FROM transactions')
        total_count = cursor.fetchone()['count']
        
        cursor.execute('SELECT COALESCE(SUM(emissions_kg), 0) as total FROM transactions')
        total_emissions = cursor.fetchone()['total']
        
        cursor.execute('''
            SELECT category, COALESCE(SUM(emissions_kg), 0) as total
            FROM transactions
            GROUP BY category
            ORDER BY total DESC
        ''')
        category_stats = {row['category']: row['total'] for row in cursor.fetchall()}
        
        today = date.today().isoformat()
        cursor.execute('''
            SELECT COALESCE(SUM(emissions_kg), 0) as total
            FROM transactions
            WHERE DATE(created_time) = ?
        ''', (today,))
        today_emissions = cursor.fetchone()['total']
        
        week_ago = (date.today() - timedelta(days=7)).isoformat()
        cursor.execute('''
            SELECT COALESCE(SUM(emissions_kg), 0) as total
            FROM transactions
            WHERE DATE(created_time) >= ?
        ''', (week_ago,))
        week_emissions = cursor.fetchone()['total']
        
        self._close_connection(conn)
        
        return {
            "total_transactions": total_count,
            "total_emissions_kg": round(total_emissions, 2),
            "today_emissions_kg": round(today_emissions, 2),
            "week_emissions_kg": round(week_emissions, 2),
            "category_breakdown": {k: round(v, 2) for k, v in category_stats.items()},
            "total_credits": round(self.get_total_credits(), 2)
        }
    
    def get_daily_summary(self, days: int = 30) -> List[DailySummary]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        start_date = (date.today() - timedelta(days=days)).isoformat()
        
        cursor.execute('''
            SELECT 
                DATE(created_time) as date_str,
                SUM(emissions_kg) as total_emissions,
                COUNT(*) as transaction_count
            FROM transactions
            WHERE DATE(created_time) >= ?
            GROUP BY DATE(created_time)
            ORDER BY date_str ASC
        ''', (start_date,))
        
        daily_rows = cursor.fetchall()
        
        cursor.execute('''
            SELECT 
                DATE(created_time) as date_str,
                category,
                SUM(emissions_kg) as emissions
            FROM transactions
            WHERE DATE(created_time) >= ?
            GROUP BY DATE(created_time), category
            ORDER BY date_str ASC
        ''', (start_date,))
        
        category_rows = cursor.fetchall()
        self._close_connection(conn)
        
        category_by_date = defaultdict(dict)
        for row in category_rows:
            category_by_date[row['date_str']][row['category']] = row['emissions']
        
        summaries = []
        for row in daily_rows:
            date_str = row['date_str']
            summaries.append(DailySummary(
                date_str=date_str,
                total_emissions=row['total_emissions'],
                category_breakdown=category_by_date.get(date_str, {}),
                transaction_count=row['transaction_count']
            ))
        
        return summaries


# ==================== 碳排放计算器 ====================

class CarbonCalculator:
    def __init__(self):
        self.factors = CARBON_FACTORS
        self.keyword_mapping = KEYWORD_MAPPING
    
    def recognize_category(self, text: str) -> Tuple[str, str, float]:
        text_lower = text.lower()
        
        for main_category, subcategories in self.keyword_mapping.items():
            for subcategory, keywords in subcategories.items():
                for keyword in keywords:
                    if keyword.lower() in text_lower or keyword in text:
                        return main_category, subcategory, 0.9
        
        if any(word in text for word in ["咖啡", "奶茶", "星巴克", "瑞幸"]):
            return "food_dining", "cafe", 0.8
        if any(word in text for word in ["外卖", "饿了么", "美团"]):
            return "food_dining", "takeout", 0.85
        if any(word in text for word in ["超市", "购物", "商场"]):
            return "shopping", "food_groceries", 0.7
        if any(word in text for word in ["滴滴", "打车", "出行"]):
            return "transport", "taxi", 0.85
        if any(word in text for word in ["地铁", "公交"]):
            return "transport", "metro", 0.85
        if any(word in text for word in ["电费", "燃气", "水费"]):
            return "home_energy", "electricity", 0.9
        
        return "shopping", "food_groceries", 0.5
    
    def calculate_transaction(self, title: str, amount: float, 
                               created_time: str = None,
                               notes: str = None,
                               source: str = "manual") -> TransactionRecord:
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
                if subcategory in ["taxi", "gasoline_car"]:
                    distance_km = max(1, int(amount / 3))
                    factor = self.factors["transport"].get(subcategory, {}).get("factor", 0.18)
                    emissions_kg = distance_km * factor
                    quantity = distance_km
                    unit = "km"
                else:
                    emissions_kg = amount * 0.02
                    quantity = amount
                    unit = "元"
            else:
                emissions_kg = amount * 0.08
                quantity = amount
                unit = "元"
        
        if created_time is None:
            created_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return TransactionRecord(
            id=None,
            title=title,
            amount=amount,
            category=category,
            subcategory=subcategory,
            emissions_kg=round(emissions_kg, 4),
            created_time=created_time,
            source=source,
            confidence=round(confidence, 2),
            notes=notes,
            quantity=quantity,
            unit=unit
        )
    
    def calculate_travel(self, transport_type: str, distance_km: float,
                         created_time: str = None,
                         notes: str = None) -> TransactionRecord:
        transport_map = {
            "taxi": "taxi",
            "滴滴": "taxi",
            "打车": "taxi",
            "公交": "bus",
            "巴士": "bus",
            "地铁": "metro",
            "轻轨": "metro",
            "高铁": "high_speed_train",
            "动车": "high_speed_train",
            "火车": "train",
            "飞机": "flight_domestic",
            "航班": "flight_domestic",
            "骑车": "bicycle",
            "共享单车": "bicycle",
            "步行": "walking",
        }
        
        subcategory = transport_map.get(transport_type, "taxi")
        factor_info = self.factors["transport"].get(subcategory, self.factors["transport"]["taxi"])
        
        emissions_kg = distance_km * factor_info["factor"]
        
        if created_time is None:
            created_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return TransactionRecord(
            id=None,
            title=f"{transport_type}出行",
            amount=0,
            category="transport",
            subcategory=subcategory,
            emissions_kg=round(emissions_kg, 4),
            created_time=created_time,
            source="travel",
            confidence=0.9,
            notes=notes,
            quantity=distance_km,
            unit="km"
        )
    
    def calculate_energy(self, energy_type: str, consumption: float,
                         created_time: str = None,
                         notes: str = None) -> TransactionRecord:
        energy_map = {
            "电": "electricity",
            "电力": "electricity",
            "电费": "electricity",
            "空调": "air_conditioner",
            "冰箱": "refrigerator",
            "照明": "lighting",
            "洗衣机": "washing_machine",
            "燃气": "natural_gas",
            "天然气": "natural_gas",
            "水": "water",
            "水费": "water",
        }
        
        subcategory = energy_map.get(energy_type, "electricity")
        factor_info = self.factors["home_energy"].get(subcategory, self.factors["home_energy"]["electricity"])
        
        emissions_kg = consumption * factor_info["factor"]
        
        if created_time is None:
            created_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return TransactionRecord(
            id=None,
            title=f"{energy_type}消耗",
            amount=0,
            category="home_energy",
            subcategory=subcategory,
            emissions_kg=round(emissions_kg, 4),
            created_time=created_time,
            source="smart_home",
            confidence=0.85,
            notes=notes,
            quantity=consumption,
            unit=factor_info.get("unit", "单位")
        )
    
    def get_categories(self) -> Dict[str, Dict]:
        result = {}
        for category, subcategories in self.factors.items():
            result[category] = {}
            for subcat, info in subcategories.items():
                result[category][subcat] = {
                    "factor": info["factor"],
                    "unit": info["unit"],
                    "description": info["description"]
                }
        return result


# ==================== API数据模型 ====================

class TransactionInput(BaseModel):
    title: str
    amount: float
    created_time: Optional[str] = None
    notes: Optional[str] = None
    source: str = "manual"


class TravelInput(BaseModel):
    transport_type: str
    distance_km: float
    created_time: Optional[str] = None
    notes: Optional[str] = None


class EnergyInput(BaseModel):
    energy_type: str
    consumption: float
    created_time: Optional[str] = None
    notes: Optional[str] = None


# ==================== 应用初始化 ====================

app = FastAPI(
    title="数字孪生个人碳账本",
    description="简化可运行原型 - 数据录入、计算、存储、可视化",
    version="2.0.0-simplified"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = DatabaseManager()
calculator = CarbonCalculator()

# 创建静态文件目录
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir, exist_ok=True)


# ==================== API接口 ====================

@app.get("/")
async def root():
    return {
        "name": "数字孪生个人碳账本",
        "version": "2.0.0-simplified",
        "status": "running",
        "endpoints": {
            "transactions": "/api/transactions",
            "statistics": "/api/statistics",
            "categories": "/api/categories",
            "web_ui": "/web/"
        }
    }


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.get("/api/transactions")
async def get_transactions(limit: int = 100, offset: int = 0):
    transactions = db.get_transactions(limit=limit, offset=offset)
    return {
        "success": True,
        "count": len(transactions),
        "data": [asdict(t) for t in transactions]
    }


@app.post("/api/transactions")
async def add_transaction(data: TransactionInput):
    record = calculator.calculate_transaction(
        title=data.title,
        amount=data.amount,
        created_time=data.created_time,
        notes=data.notes,
        source=data.source
    )
    
    record_id = db.add_transaction(record)
    record.id = record_id
    
    return {
        "success": True,
        "message": "交易记录已添加",
        "data": asdict(record)
    }


@app.post("/api/transactions/travel")
async def add_travel(data: TravelInput):
    record = calculator.calculate_travel(
        transport_type=data.transport_type,
        distance_km=data.distance_km,
        created_time=data.created_time,
        notes=data.notes
    )
    
    record_id = db.add_transaction(record)
    record.id = record_id
    
    return {
        "success": True,
        "message": "出行记录已添加",
        "data": asdict(record)
    }


@app.post("/api/transactions/energy")
async def add_energy(data: EnergyInput):
    record = calculator.calculate_energy(
        energy_type=data.energy_type,
        consumption=data.consumption,
        created_time=data.created_time,
        notes=data.notes
    )
    
    record_id = db.add_transaction(record)
    record.id = record_id
    
    return {
        "success": True,
        "message": "能源记录已添加",
        "data": asdict(record)
    }


@app.delete("/api/transactions/{record_id}")
async def delete_transaction(record_id: int):
    success = db.delete_transaction(record_id)
    if success:
        return {"success": True, "message": "记录已删除"}
    else:
        raise HTTPException(status_code=404, detail="记录不存在")


@app.get("/api/statistics")
async def get_statistics():
    stats = db.get_statistics()
    daily_summaries = db.get_daily_summary(days=30)
    
    return {
        "success": True,
        "data": {
            "summary": stats,
            "daily_trend": [
                {
                    "date": s.date_str,
                    "total_emissions": round(s.total_emissions, 2),
                    "count": s.transaction_count,
                    "categories": {k: round(v, 2) for k, v in s.category_breakdown.items()}
                }
                for s in daily_summaries
            ]
        }
    }


@app.get("/api/categories")
async def get_categories():
    return {
        "success": True,
        "data": calculator.get_categories()
    }


@app.get("/api/credits")
async def get_credits():
    total = db.get_total_credits()
    return {
        "success": True,
        "data": {
            "total_credits": round(total, 2),
            "equivalent": {
                "trees": int(total / 21.77),
                "car_km": int(total / 0.21)
            }
        }
    }


# ==================== Web界面 ====================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>数字孪生个人碳账本</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        .header { text-align: center; color: white; padding: 30px 0; }
        .header h1 { font-size: 2.5em; margin-bottom: 10px; text-shadow: 2px 2px 4px rgba(0,0,0,0.2); }
        .header p { opacity: 0.9; font-size: 1.1em; }
        
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
        .stat-card { background: white; border-radius: 16px; padding: 24px; box-shadow: 0 10px 40px rgba(0,0,0,0.1); transition: transform 0.3s; }
        .stat-card:hover { transform: translateY(-5px); }
        .stat-value { font-size: 2.5em; font-weight: bold; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
        .stat-label { color: #666; margin-top: 8px; font-size: 0.95em; }
        
        .content-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
        @media (max-width: 768px) { .content-grid { grid-template-columns: 1fr; } }
        
        .card { background: white; border-radius: 16px; padding: 24px; box-shadow: 0 10px 40px rgba(0,0,0,0.1); }
        .card-title { font-size: 1.3em; font-weight: 600; color: #333; margin-bottom: 20px; padding-bottom: 12px; border-bottom: 2px solid #f0f0f0; }
        
        .form-group { margin-bottom: 16px; }
        .form-group label { display: block; margin-bottom: 6px; color: #555; font-weight: 500; }
        .form-group input, .form-group select, .form-group textarea {
            width: 100%; padding: 12px 16px; border: 2px solid #e0e0e0; border-radius: 10px; font-size: 1em;
            transition: border-color 0.3s, box-shadow 0.3s;
        }
        .form-group input:focus, .form-group select:focus, .form-group textarea:focus {
            outline: none; border-color: #667eea; box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
        }
        
        .tabs { display: flex; gap: 10px; margin-bottom: 20px; }
        .tab { padding: 10px 20px; background: #f0f0f0; border: none; border-radius: 8px; cursor: pointer; font-size: 0.95em; transition: all 0.3s; }
        .tab.active { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; }
        
        .btn {
            padding: 14px 28px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white; border: none; border-radius: 10px; font-size: 1em; font-weight: 600;
            cursor: pointer; transition: transform 0.2s, box-shadow 0.2s;
        }
        .btn:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4); }
        .btn:active { transform: translateY(0); }
        
        .transaction-list { max-height: 400px; overflow-y: auto; }
        .transaction-item {
            padding: 16px; border-bottom: 1px solid #f0f0f0; display: flex; justify-content: space-between; align-items: center;
            transition: background 0.2s;
        }
        .transaction-item:hover { background: #f9f9f9; }
        .transaction-item:last-child { border-bottom: none; }
        .transaction-info h4 { color: #333; margin-bottom: 4px; }
        .transaction-info p { color: #888; font-size: 0.85em; }
        .transaction-emissions { text-align: right; }
        .emissions-value { font-weight: bold; color: #e74c3c; font-size: 1.1em; }
        .emissions-unit { color: #888; font-size: 0.85em; }
        
        .category-badge {
            display: inline-block; padding: 4px 10px; border-radius: 12px; font-size: 0.75em; font-weight: 500;
        }
        .cat-transport { background: #fff3e0; color: #e65100; }
        .cat-shopping { background: #e3f2fd; color: #1565c0; }
        .cat-food_dining { background: #fce4ec; color: #c2185b; }
        .cat-home_energy { background: #e8f5e9; color: #2e7d32; }
        .cat-entertainment { background: #f3e5f5; color: #7b1fa2; }
        
        .chart-container { position: relative; height: 300px; }
        .empty-state { text-align: center; padding: 60px 20px; color: #888; }
        .empty-state svg { width: 80px; height: 80px; margin-bottom: 16px; opacity: 0.5; }
        
        .toast {
            position: fixed; top: 20px; right: 20px; padding: 16px 24px; background: #2ecc71;
            color: white; border-radius: 10px; box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            transform: translateX(400px); transition: transform 0.3s; z-index: 1000;
        }
        .toast.show { transform: translateX(0); }
        .toast.error { background: #e74c3c; }
    </style>
</head>
<body>
    <div class="toast" id="toast"></div>
    
    <div class="container">
        <div class="header">
            <h1>🌍 数字孪生个人碳账本</h1>
            <p>追踪你的每一次消费，计算碳足迹，共建绿色未来</p>
        </div>
        
        <div class="stats-grid" id="statsGrid">
            <div class="stat-card">
                <div class="stat-value" id="totalEmissions">--</div>
                <div class="stat-label">总碳排放量 (kg CO2e)</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" id="todayEmissions">--</div>
                <div class="stat-label">今日碳排放量 (kg CO2e)</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" id="weekEmissions">--</div>
                <div class="stat-label">本周碳排放量 (kg CO2e)</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" id="totalTransactions">--</div>
                <div class="stat-label">记录总数</div>
            </div>
        </div>
        
        <div class="content-grid">
            <div class="card">
                <h2 class="card-title">📝 添加记录</h2>
                
                <div class="tabs">
                    <button class="tab active" data-tab="transaction">消费/交易</button>
                    <button class="tab" data-tab="travel">出行</button>
                    <button class="tab" data-tab="energy">能源</button>
                </div>
                
                <div id="transactionForm">
                    <div class="form-group">
                        <label>消费名称 / 描述</label>
                        <input type="text" id="txnTitle" placeholder="例如：星巴克咖啡、滴滴打车、超市购物...">
                    </div>
                    <div class="form-group">
                        <label>消费金额 (元)</label>
                        <input type="number" id="txnAmount" placeholder="0.00" step="0.01" min="0">
                    </div>
                    <div class="form-group">
                        <label>备注 (可选)</label>
                        <textarea id="txnNotes" rows="2" placeholder="添加备注..."></textarea>
                    </div>
                    <button class="btn" onclick="addTransaction()">添加消费记录</button>
                </div>
                
                <div id="travelForm" style="display:none;">
                    <div class="form-group">
                        <label>出行方式</label>
                        <select id="travelType">
                            <option value="taxi">出租车/滴滴</option>
                            <option value="地铁">地铁</option>
                            <option value="公交">公交</option>
                            <option value="高铁">高铁</option>
                            <option value="火车">火车</option>
                            <option value="飞机">飞机</option>
                            <option value="骑车">骑车/共享单车</option>
                            <option value="步行">步行</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>出行距离 (公里)</label>
                        <input type="number" id="travelDistance" placeholder="0.0" step="0.1" min="0">
                    </div>
                    <div class="form-group">
                        <label>备注 (可选)</label>
                        <textarea id="travelNotes" rows="2" placeholder="添加备注..."></textarea>
                    </div>
                    <button class="btn" onclick="addTravel()">添加出行记录</button>
                </div>
                
                <div id="energyForm" style="display:none;">
                    <div class="form-group">
                        <label>能源类型</label>
                        <select id="energyType">
                            <option value="电">电力消耗</option>
                            <option value="空调">空调使用</option>
                            <option value="冰箱">冰箱</option>
                            <option value="照明">照明</option>
                            <option value="洗衣机">洗衣机</option>
                            <option value="燃气">天然气</option>
                            <option value="水">用水</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>消耗量</label>
                        <input type="number" id="energyConsumption" placeholder="0.0" step="0.1" min="0">
                        <p style="color:#888;font-size:0.85em;margin-top:4px;">
                            电力/燃气：度数(kWh)；空调/照明/洗衣机：小时；水：吨
                        </p>
                    </div>
                    <div class="form-group">
                        <label>备注 (可选)</label>
                        <textarea id="energyNotes" rows="2" placeholder="添加备注..."></textarea>
                    </div>
                    <button class="btn" onclick="addEnergy()">添加能源记录</button>
                </div>
            </div>
            
            <div class="card">
                <h2 class="card-title">📊 碳排放趋势</h2>
                <div class="chart-container">
                    <canvas id="trendChart"></canvas>
                </div>
            </div>
            
            <div class="card">
                <h2 class="card-title">🥧 分类统计</h2>
                <div class="chart-container">
                    <canvas id="categoryChart"></canvas>
                </div>
            </div>
            
            <div class="card">
                <h2 class="card-title">📋 最近记录</h2>
                <div class="transaction-list" id="transactionList">
                    <div class="empty-state">
                        <p>暂无记录，添加你的第一笔消费记录吧！</p>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        const API_BASE = '';
        let trendChart, categoryChart;
        
        function showToast(message, isError = false) {
            const toast = document.getElementById('toast');
            toast.textContent = message;
            toast.className = isError ? 'toast error show' : 'toast show';
            setTimeout(() => toast.classList.remove('show'), 3000);
        }
        
        function getCategoryClass(category) {
            const map = {
                'transport': 'cat-transport',
                'shopping': 'cat-shopping',
                'food_dining': 'cat-food_dining',
                'home_energy': 'cat-home_energy',
                'entertainment': 'cat-entertainment'
            };
            return map[category] || '';
        }
        
        function getCategoryName(category) {
            const map = {
                'transport': '交通出行',
                'shopping': '购物消费',
                'food_dining': '餐饮美食',
                'home_energy': '家庭能源',
                'entertainment': '休闲娱乐'
            };
            return map[category] || category;
        }
        
        async function loadStatistics() {
            try {
                const response = await fetch(API_BASE + '/api/statistics');
                const result = await response.json();
                
                if (result.success) {
                    const stats = result.data.summary;
                    document.getElementById('totalEmissions').textContent = stats.total_emissions_kg;
                    document.getElementById('todayEmissions').textContent = stats.today_emissions_kg;
                    document.getElementById('weekEmissions').textContent = stats.week_emissions_kg;
                    document.getElementById('totalTransactions').textContent = stats.total_transactions;
                    
                    updateCharts(result.data);
                }
            } catch (error) {
                console.error('加载统计数据失败:', error);
            }
        }
        
        async function loadTransactions() {
            try {
                const response = await fetch(API_BASE + '/api/transactions?limit=20');
                const result = await response.json();
                
                const container = document.getElementById('transactionList');
                
                if (result.count === 0) {
                    container.innerHTML = '<div class="empty-state"><p>暂无记录，添加你的第一笔消费记录吧！</p></div>';
                    return;
                }
                
                container.innerHTML = result.data.map(t => `
                    <div class="transaction-item">
                        <div class="transaction-info">
                            <h4>${t.title}</h4>
                            <p>
                                <span class="category-badge ${getCategoryClass(t.category)}">${getCategoryName(t.category)}</span>
                                ${t.created_time}
                                ${t.amount > 0 ? ' | ￥' + t.amount.toFixed(2) : ''}
                            </p>
                        </div>
                        <div class="transaction-emissions">
                            <div class="emissions-value">${t.emissions_kg.toFixed(2)}</div>
                            <div class="emissions-unit">kg CO2e</div>
                        </div>
                    </div>
                `).join('');
            } catch (error) {
                console.error('加载记录失败:', error);
            }
        }
        
        function updateCharts(data) {
            const dailyTrend = data.daily_trend || [];
            
            if (trendChart) trendChart.destroy();
            const trendCtx = document.getElementById('trendChart').getContext('2d');
            trendChart = new Chart(trendCtx, {
                type: 'line',
                data: {
                    labels: dailyTrend.map(d => d.date.slice(5)),
                    datasets: [{
                        label: '碳排放量 (kg CO2e)',
                        data: dailyTrend.map(d => d.total_emissions),
                        borderColor: '#667eea',
                        backgroundColor: 'rgba(102, 126, 234, 0.1)',
                        fill: true,
                        tension: 0.4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } }
                }
            });
            
            const categories = data.summary.category_breakdown || {};
            const categoryLabels = Object.keys(categories).map(getCategoryName);
            const categoryData = Object.values(categories);
            
            if (categoryChart) categoryChart.destroy();
            const categoryCtx = document.getElementById('categoryChart').getContext('2d');
            categoryChart = new Chart(categoryCtx, {
                type: 'doughnut',
                data: {
                    labels: categoryLabels,
                    datasets: [{
                        data: categoryData.length > 0 ? categoryData : [1],
                        backgroundColor: ['#667eea', '#764ba2', '#f093fb', '#4facfe', '#43e97b'],
                        borderWidth: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: 'bottom' } }
                }
            });
        }
        
        async function addTransaction() {
            const title = document.getElementById('txnTitle').value.trim();
            const amount = parseFloat(document.getElementById('txnAmount').value) || 0;
            const notes = document.getElementById('txnNotes').value.trim();
            
            if (!title) {
                showToast('请输入消费名称', true);
                return;
            }
            
            try {
                const response = await fetch(API_BASE + '/api/transactions', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ title, amount, notes })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    showToast(`记录已添加！产生 ${result.data.emissions_kg.toFixed(2)} kg CO2e`);
                    document.getElementById('txnTitle').value = '';
                    document.getElementById('txnAmount').value = '';
                    document.getElementById('txnNotes').value = '';
                    loadStatistics();
                    loadTransactions();
                }
            } catch (error) {
                showToast('添加失败，请重试', true);
                console.error(error);
            }
        }
        
        async function addTravel() {
            const transportType = document.getElementById('travelType').value;
            const distance = parseFloat(document.getElementById('travelDistance').value) || 0;
            const notes = document.getElementById('travelNotes').value.trim();
            
            if (distance <= 0) {
                showToast('请输入出行距离', true);
                return;
            }
            
            try {
                const response = await fetch(API_BASE + '/api/transactions/travel', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ transport_type: transportType, distance_km: distance, notes })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    showToast(`出行记录已添加！产生 ${result.data.emissions_kg.toFixed(2)} kg CO2e`);
                    document.getElementById('travelDistance').value = '';
                    document.getElementById('travelNotes').value = '';
                    loadStatistics();
                    loadTransactions();
                }
            } catch (error) {
                showToast('添加失败，请重试', true);
                console.error(error);
            }
        }
        
        async function addEnergy() {
            const energyType = document.getElementById('energyType').value;
            const consumption = parseFloat(document.getElementById('energyConsumption').value) || 0;
            const notes = document.getElementById('energyNotes').value.trim();
            
            if (consumption <= 0) {
                showToast('请输入消耗量', true);
                return;
            }
            
            try {
                const response = await fetch(API_BASE + '/api/transactions/energy', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ energy_type: energyType, consumption, notes })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    showToast(`能源记录已添加！产生 ${result.data.emissions_kg.toFixed(2)} kg CO2e`);
                    document.getElementById('energyConsumption').value = '';
                    document.getElementById('energyNotes').value = '';
                    loadStatistics();
                    loadTransactions();
                }
            } catch (error) {
                showToast('添加失败，请重试', true);
                console.error(error);
            }
        }
        
        document.querySelectorAll('.tab').forEach(tab => {
            tab.addEventListener('click', function() {
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                this.classList.add('active');
                
                document.getElementById('transactionForm').style.display = 'none';
                document.getElementById('travelForm').style.display = 'none';
                document.getElementById('energyForm').style.display = 'none';
                
                const tabName = this.dataset.tab;
                document.getElementById(tabName + 'Form').style.display = 'block';
            });
        });
        
        loadStatistics();
        loadTransactions();
    </script>
</body>
</html>
"""

@app.get("/web/", response_class=HTMLResponse)
async def web_interface():
    return HTML_TEMPLATE


@app.get("/web/{path:path}", response_class=HTMLResponse)
async def web_interface_catchall(path: str):
    return HTML_TEMPLATE


# ==================== 主入口 ====================

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("🌍 数字孪生个人碳账本 - 简化可运行原型")
    print("=" * 60)
    print(f"\n📂 数据库位置: {os.path.abspath(db.db_path)}")
    print("\n🚀 启动服务...")
    print("   - Web界面: http://localhost:8000/web/")
    print("   - API文档:  http://localhost:8000/docs")
    print("   - 健康检查: http://localhost:8000/api/health")
    print("\n" + "=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
