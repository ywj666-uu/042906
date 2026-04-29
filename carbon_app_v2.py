#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数字孪生个人碳账本 - 优化版
Digital Twin Personal Carbon Ledger - Optimized Version

优化特性：
1. FastAPI生命周期管理数据库连接
2. Pydantic模型严格数据校验
3. 连接复用，避免多线程问题
4. 前后端分离，独立模板文件
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.cors import CORSMiddleware


# ==================== 碳排放因子库 ====================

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


# ==================== Pydantic数据模型 ====================

class TransactionInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="消费名称/描述")
    amount: float = Field(..., ge=0, description="消费金额（元）")
    created_time: Optional[str] = Field(None, description="创建时间，格式：YYYY-MM-DD HH:MM:SS")
    notes: Optional[str] = Field(None, max_length=500, description="备注")
    source: str = Field(default="manual", description="数据来源")

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v < 0:
            raise ValueError("金额不能为负数")
        return round(v, 2)


class TravelInput(BaseModel):
    transport_type: str = Field(..., min_length=1, max_length=50, description="出行方式")
    distance_km: float = Field(..., gt=0, description="出行距离（公里）")
    created_time: Optional[str] = Field(None, description="创建时间")
    notes: Optional[str] = Field(None, max_length=500, description="备注")


class EnergyInput(BaseModel):
    energy_type: str = Field(..., min_length=1, max_length=50, description="能源类型")
    consumption: float = Field(..., gt=0, description="消耗量")
    created_time: Optional[str] = Field(None, description="创建时间")
    notes: Optional[str] = Field(None, max_length=500, description="备注")


class TransactionResponse(BaseModel):
    id: int
    title: str
    amount: float
    category: str
    subcategory: str
    emissions_kg: float
    created_time: str
    source: str
    confidence: float
    notes: Optional[str]
    quantity: Optional[float]
    unit: Optional[str]


class StatisticsResponse(BaseModel):
    total_transactions: int
    total_emissions_kg: float
    today_emissions_kg: float
    week_emissions_kg: float
    category_breakdown: Dict[str, float]
    total_credits: float


class DailySummaryItem(BaseModel):
    date: str
    total_emissions: float
    count: int
    categories: Dict[str, float]


class ApiResponse(BaseModel):
    success: bool
    message: Optional[str] = None
    data: Optional[Any] = None
    count: Optional[int] = None


# ==================== 数据库管理（连接池化） ====================

class DatabaseManager:
    def __init__(self, db_path: str = "carbon_ledger.db"):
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
    
    def add_transaction(
        self,
        title: str,
        amount: float,
        category: str,
        subcategory: str,
        emissions_kg: float,
        created_time: str,
        source: str,
        confidence: float,
        notes: Optional[str] = None,
        quantity: Optional[float] = None,
        unit: Optional[str] = None
    ) -> int:
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO transactions 
                (title, amount, category, subcategory, emissions_kg, created_time, 
                 source, confidence, notes, quantity, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                title, amount, category, subcategory,
                emissions_kg, created_time, source,
                confidence, notes, quantity, unit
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
    
    def get_transaction_by_id(self, record_id: int) -> Optional[Dict]:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT * FROM transactions WHERE id = ?', (record_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def delete_transaction(self, record_id: int) -> bool:
        with self.get_cursor() as cursor:
            cursor.execute('DELETE FROM transactions WHERE id = ?', (record_id,))
            return cursor.rowcount > 0
    
    def get_statistics(self) -> StatisticsResponse:
        with self.get_cursor() as cursor:
            cursor.execute('SELECT COUNT(*) as count FROM transactions')
            total_count = cursor.fetchone()['count']
            
            cursor.execute('SELECT COALESCE(SUM(emissions_kg), 0) as total FROM transactions')
            total_emissions = cursor.fetchone()['total'] or 0.0
            
            cursor.execute('''
                SELECT category, COALESCE(SUM(emissions_kg), 0) as total
                FROM transactions
                GROUP BY category
                ORDER BY total DESC
            ''')
            category_stats = {row['category']: row['total'] or 0.0 for row in cursor.fetchall()}
            
            today = date.today().isoformat()
            cursor.execute('''
                SELECT COALESCE(SUM(emissions_kg), 0) as total
                FROM transactions
                WHERE DATE(created_time) = ?
            ''', (today,))
            today_emissions = cursor.fetchone()['total'] or 0.0
            
            week_ago = (date.today() - timedelta(days=7)).isoformat()
            cursor.execute('''
                SELECT COALESCE(SUM(emissions_kg), 0) as total
                FROM transactions
                WHERE DATE(created_time) >= ?
            ''', (week_ago,))
            week_emissions = cursor.fetchone()['total'] or 0.0
            
            cursor.execute('''
                SELECT COALESCE(SUM(amount), 0) as total 
                FROM carbon_credits 
                WHERE is_used = 0
            ''')
            total_credits = cursor.fetchone()['total'] or 0.0
            
            return StatisticsResponse(
                total_transactions=total_count,
                total_emissions_kg=round(total_emissions, 2),
                today_emissions_kg=round(today_emissions, 2),
                week_emissions_kg=round(week_emissions, 2),
                category_breakdown={k: round(v, 2) for k, v in category_stats.items()},
                total_credits=round(total_credits, 2)
            )
    
    def get_daily_summary(self, days: int = 30) -> List[DailySummaryItem]:
        start_date = (date.today() - timedelta(days=days)).isoformat()
        
        with self.get_cursor() as cursor:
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
        
        category_by_date = defaultdict(dict)
        for row in category_rows:
            category_by_date[row['date_str']][row['category']] = row['emissions'] or 0.0
        
        summaries = []
        for row in daily_rows:
            date_str = row['date_str']
            summaries.append(DailySummaryItem(
                date=date_str,
                total_emissions=round(row['total_emissions'] or 0.0, 2),
                count=row['transaction_count'],
                categories={k: round(v, 2) for k, v in category_by_date.get(date_str, {}).items()}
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


# ==================== 全局实例 ====================

db_manager: Optional[DatabaseManager] = None
calculator: Optional[CarbonCalculator] = None
templates: Optional[Jinja2Templates] = None


# ==================== FastAPI生命周期管理 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_manager, calculator, templates
    
    db_manager = DatabaseManager("carbon_ledger.db")
    db_manager.initialize()
    
    calculator = CarbonCalculator()
    
    templates = Jinja2Templates(directory="templates")
    
    print("=" * 60)
    print("🌍 数字孪生个人碳账本 - 优化版")
    print("=" * 60)
    print(f"\n📂 数据库已初始化: carbon_ledger.db")
    print("✅ 连接池已就绪")
    print("\n🚀 服务启动中...")
    
    yield
    
    print("\n🛑 关闭数据库连接...")
    if db_manager:
        db_manager.close()
    print("✅ 服务已关闭")


# ==================== FastAPI应用 ====================

app = FastAPI(
    title="数字孪生个人碳账本",
    description="优化版 - 连接池化、Pydantic校验、前后端分离",
    version="2.1.0",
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


# ==================== API接口 ====================

@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.get("/api/transactions", response_model=ApiResponse)
async def get_transactions(
    limit: int = 100,
    offset: int = 0,
    db: DatabaseManager = Depends(get_db)
):
    try:
        transactions = db.get_transactions(limit=limit, offset=offset)
        return ApiResponse(
            success=True,
            count=len(transactions),
            data=transactions
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.post("/api/transactions", response_model=ApiResponse)
async def add_transaction(
    data: TransactionInput,
    db: DatabaseManager = Depends(get_db),
    calc: CarbonCalculator = Depends(get_calculator)
):
    try:
        result = calc.calculate_transaction(
            title=data.title,
            amount=data.amount,
            created_time=data.created_time,
            notes=data.notes,
            source=data.source
        )
        
        record_id = db.add_transaction(**result)
        result["id"] = record_id
        
        return ApiResponse(
            success=True,
            message=f"记录已添加，产生 {result['emissions_kg']:.4f} kg CO2e",
            data=result
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"添加失败: {str(e)}")


@app.post("/api/transactions/travel", response_model=ApiResponse)
async def add_travel(
    data: TravelInput,
    db: DatabaseManager = Depends(get_db),
    calc: CarbonCalculator = Depends(get_calculator)
):
    try:
        result = calc.calculate_travel(
            transport_type=data.transport_type,
            distance_km=data.distance_km,
            created_time=data.created_time,
            notes=data.notes
        )
        
        record_id = db.add_transaction(**result)
        result["id"] = record_id
        
        return ApiResponse(
            success=True,
            message=f"出行记录已添加，产生 {result['emissions_kg']:.4f} kg CO2e",
            data=result
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"添加失败: {str(e)}")


@app.post("/api/transactions/energy", response_model=ApiResponse)
async def add_energy(
    data: EnergyInput,
    db: DatabaseManager = Depends(get_db),
    calc: CarbonCalculator = Depends(get_calculator)
):
    try:
        result = calc.calculate_energy(
            energy_type=data.energy_type,
            consumption=data.consumption,
            created_time=data.created_time,
            notes=data.notes
        )
        
        record_id = db.add_transaction(**result)
        result["id"] = record_id
        
        return ApiResponse(
            success=True,
            message=f"能源记录已添加，产生 {result['emissions_kg']:.4f} kg CO2e",
            data=result
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"添加失败: {str(e)}")


@app.delete("/api/transactions/{record_id}", response_model=ApiResponse)
async def delete_transaction(
    record_id: int,
    db: DatabaseManager = Depends(get_db)
):
    try:
        success = db.delete_transaction(record_id)
        if success:
            return ApiResponse(success=True, message="记录已删除")
        else:
            raise HTTPException(status_code=404, detail="记录不存在")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@app.get("/api/statistics", response_model=ApiResponse)
async def get_statistics(db: DatabaseManager = Depends(get_db)):
    try:
        stats = db.get_statistics()
        daily_summary = db.get_daily_summary(days=30)
        
        return ApiResponse(
            success=True,
            data={
                "summary": stats.model_dump(),
                "daily_trend": [item.model_dump() for item in daily_summary]
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.get("/api/categories", response_model=ApiResponse)
async def get_categories(calc: CarbonCalculator = Depends(get_calculator)):
    try:
        categories = calc.get_categories()
        return ApiResponse(success=True, data=categories)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


# ==================== 主入口 ====================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "carbon_app_v2:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
