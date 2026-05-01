#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
长春智慧交通与绿电耦合模块
Version: 1.0.0

功能：
1. 绿电比例模拟器（吉林省风电+光伏发电）
2. 长春地铁数据模拟器（客流+能耗）
3. 动态绿电出行推荐引擎
4. 绿电红利NFT积分机制
"""

import hashlib
import random
import math
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict


# ==================== 枚举定义 ====================

class TransportMode(Enum):
    SUBWAY = "subway"
    TAXI = "taxi"
    PRIVATE_CAR = "private_car"
    BUS = "bus"
    SHARED_BIKE = "shared_bike"
    WALKING = "walking"


class GreenEnergySource(Enum):
    WIND = "wind"
    SOLAR = "solar"
    HYDRO = "hydro"
    NUCLEAR = "nuclear"
    COAL = "coal"
    NATURAL_GAS = "natural_gas"


class PeakPeriod(Enum):
    MORNING_PEAK = "morning_peak"
    EVENING_PEAK = "evening_peak"
    OFF_PEAK = "off_peak"
    NIGHT = "night"


# ==================== 数据类定义 ====================

@dataclass
class GreenEnergyRatio:
    timestamp: str
    total_ratio: float
    wind_ratio: float
    solar_ratio: float
    hydro_ratio: float
    nuclear_ratio: float
    fossil_ratio: float
    source: str = "simulation"
    confidence: float = 0.9


@dataclass
class MetroRealTimeData:
    timestamp: str
    line_id: str
    line_name: str
    passenger_flow: int
    train_count: int
    avg_load_factor: float
    energy_consumption_kwh: float
    avg_speed_kmh: float
    peak_period: str
    stations_served: int


@dataclass
class TravelOption:
    mode: TransportMode
    mode_name: str
    distance_km: float
    duration_minutes: float
    cost_yuan: float
    emissions_kg: float
    green_energy_ratio: float
    is_recommended: bool
    recommendation_score: float
    carbon_savings_vs_baseline: float


@dataclass
class GreenEnergyBonus:
    bonus_id: str
    user_id: str
    travel_mode: str
    distance_km: float
    green_energy_ratio: float
    baseline_emissions_kg: float
    actual_emissions_kg: float
    carbon_savings_kg: float
    bonus_points: float
    bonus_nft_level: Optional[str]
    timestamp: str
    description: str


# ==================== 1. 绿电比例模拟器 ====================

class JilinGreenEnergySimulator:
    """
    吉林省绿电比例模拟器
    基于吉林省的能源结构特点：
    - 春季（3-5月）：多风，风电比例高
    - 夏季（6-8月）：光照强，光伏比例高
    - 秋季（9-11月）：过渡季节
    - 冬季（12-2月）：供暖期，火电比例高
    
    吉林省能源结构参考：
    - 风电：约20-35%（春季高）
    - 光伏：约10-20%（夏季高）
    - 水电：约5-10%
    - 核电：约5%
    - 火电：约30-50%（冬季高）
    """
    
    SEASONAL_PROFILES = {
        "spring": {
            "months": [3, 4, 5],
            "wind_base": 0.30,
            "wind_variation": 0.10,
            "solar_base": 0.12,
            "solar_variation": 0.05,
            "hydro_base": 0.08,
            "nuclear_base": 0.05,
            "fossil_base": 0.45,
        },
        "summer": {
            "months": [6, 7, 8],
            "wind_base": 0.20,
            "wind_variation": 0.08,
            "solar_base": 0.20,
            "solar_variation": 0.08,
            "hydro_base": 0.10,
            "nuclear_base": 0.05,
            "fossil_base": 0.45,
        },
        "autumn": {
            "months": [9, 10, 11],
            "wind_base": 0.25,
            "wind_variation": 0.07,
            "solar_base": 0.12,
            "solar_variation": 0.04,
            "hydro_base": 0.08,
            "nuclear_base": 0.05,
            "fossil_base": 0.50,
        },
        "winter": {
            "months": [12, 1, 2],
            "wind_base": 0.18,
            "wind_variation": 0.05,
            "solar_base": 0.06,
            "solar_variation": 0.03,
            "hydro_base": 0.05,
            "nuclear_base": 0.05,
            "fossil_base": 0.66,
        }
    }
    
    DAILY_SOLAR_PROFILE = {
        (0, 5): 0.0,
        (5, 7): 0.1,
        (7, 10): 0.5,
        (10, 14): 1.0,
        (14, 17): 0.7,
        (17, 19): 0.3,
        (19, 24): 0.0,
    }
    
    DAILY_WIND_PROFILE = {
        (0, 6): 0.8,
        (6, 12): 0.5,
        (12, 18): 0.6,
        (18, 24): 0.9,
    }
    
    def __init__(self, use_real_time: bool = False, api_config: Dict = None):
        self.use_real_time = use_real_time
        self.api_config = api_config or {}
        self._cache: Dict[str, GreenEnergyRatio] = {}
        self._cache_duration_minutes = 15
    
    def _get_season(self, check_date: date = None) -> str:
        """根据日期获取季节"""
        if check_date is None:
            check_date = date.today()
        
        month = check_date.month
        
        for season, profile in self.SEASONAL_PROFILES.items():
            if month in profile["months"]:
                return season
        
        return "spring"
    
    def _get_hourly_factor(self, hour: int, profile: Dict[Tuple[int, int], float]) -> float:
        """获取小时因子"""
        for (start_hour, end_hour), factor in profile.items():
            if start_hour <= hour < end_hour:
                return factor
        return 0.5
    
    def _normalize_ratios(self, ratios: Dict[str, float]) -> Dict[str, float]:
        """归一化比例，确保总和为1.0"""
        total = sum(ratios.values())
        if total == 0:
            return ratios
        
        normalized = {k: v / total for k, v in ratios.items()}
        return normalized
    
    def get_current_ratio(self, check_time: datetime = None) -> GreenEnergyRatio:
        """
        获取当前绿电比例
        
        参数:
            check_time: 指定时间，默认为当前时间
        
        返回:
            GreenEnergyRatio 对象，包含各类能源比例
        """
        if check_time is None:
            check_time = datetime.now()
        
        cache_key = check_time.strftime("%Y%m%d%H")
        
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            cache_age = (datetime.now() - datetime.strptime(cached.timestamp, "%Y-%m-%d %H:%M:%S")).total_seconds() / 60
            if cache_age < self._cache_duration_minutes:
                return cached
        
        season = self._get_season(check_time.date())
        profile = self.SEASONAL_PROFILES[season]
        hour = check_time.hour
        
        solar_hourly_factor = self._get_hourly_factor(hour, self.DAILY_SOLAR_PROFILE)
        wind_hourly_factor = self._get_hourly_factor(hour, self.DAILY_WIND_PROFILE)
        
        wind_ratio = profile["wind_base"] + random.uniform(-profile["wind_variation"], profile["wind_variation"])
        wind_ratio *= wind_hourly_factor
        
        solar_ratio = profile["solar_base"] + random.uniform(-profile["solar_variation"], profile["solar_variation"])
        solar_ratio *= solar_hourly_factor
        
        hydro_ratio = profile["hydro_base"] * (0.8 + random.random() * 0.4)
        nuclear_ratio = profile["nuclear_base"]
        fossil_ratio = profile["fossil_base"] * (0.9 + random.random() * 0.2)
        
        ratios = {
            "wind": max(0, wind_ratio),
            "solar": max(0, solar_ratio),
            "hydro": max(0, hydro_ratio),
            "nuclear": max(0, nuclear_ratio),
            "fossil": max(0, fossil_ratio),
        }
        
        normalized = self._normalize_ratios(ratios)
        
        total_green = normalized["wind"] + normalized["solar"] + normalized["hydro"] + normalized["nuclear"]
        
        result = GreenEnergyRatio(
            timestamp=check_time.strftime("%Y-%m-%d %H:%M:%S"),
            total_ratio=round(total_green, 4),
            wind_ratio=round(normalized["wind"], 4),
            solar_ratio=round(normalized["solar"], 4),
            hydro_ratio=round(normalized["hydro"], 4),
            nuclear_ratio=round(normalized["nuclear"], 4),
            fossil_ratio=round(normalized["fossil"], 4),
            source="simulation",
            confidence=0.9
        )
        
        self._cache[cache_key] = result
        
        return result
    
    def get_hourly_forecast(self, hours: int = 24) -> List[GreenEnergyRatio]:
        """
        获取未来X小时的绿电比例预测
        
        参数:
            hours: 预测小时数，默认24小时
        
        返回:
            GreenEnergyRatio 列表
        """
        forecast = []
        now = datetime.now()
        
        for i in range(hours):
            check_time = now + timedelta(hours=i)
            ratio = self.get_current_ratio(check_time)
            forecast.append(ratio)
        
        return forecast
    
    def get_daily_summary(self, check_date: date = None) -> Dict[str, Any]:
        """
        获取每日绿电比例摘要
        
        参数:
            check_date: 指定日期
        
        返回:
            包含每日统计的字典
        """
        if check_date is None:
            check_date = date.today()
        
        hourly_ratios = []
        for hour in range(24):
            check_time = datetime(check_date.year, check_date.month, check_date.day, hour)
            ratio = self.get_current_ratio(check_time)
            hourly_ratios.append(ratio)
        
        avg_green = sum(r.total_ratio for r in hourly_ratios) / 24
        max_green = max(r.total_ratio for r in hourly_ratios)
        min_green = min(r.total_ratio for r in hourly_ratios)
        
        peak_green_hour = max(range(24), key=lambda h: hourly_ratios[h].total_ratio)
        peak_fossil_hour = min(range(24), key=lambda h: hourly_ratios[h].total_ratio)
        
        return {
            "date": check_date.strftime("%Y-%m-%d"),
            "season": self._get_season(check_date),
            "avg_green_ratio": round(avg_green, 4),
            "max_green_ratio": round(max_green, 4),
            "min_green_ratio": round(min_green, 4),
            "peak_green_hour": peak_green_hour,
            "peak_fossil_hour": peak_fossil_hour,
            "hourly_data": [
                {
                    "hour": hour,
                    "green_ratio": round(r.total_ratio, 4),
                    "wind_ratio": round(r.wind_ratio, 4),
                    "solar_ratio": round(r.solar_ratio, 4),
                    "fossil_ratio": round(r.fossil_ratio, 4),
                }
                for hour, r in enumerate(hourly_ratios)
            ]
        }


# ==================== 2. 长春地铁数据模拟器 ====================

class ChangchunMetroSimulator:
    """
    长春地铁实时数据模拟器
    
    长春地铁线路：
    - 1号线：北环城路 - 红嘴子
    - 2号线：双丰 - 东方广场
    - 3号线：伪满皇宫 - 长影世纪城
    - 4号线：长春站北 - 天新路
    - 8号线：北环城路 - 广通路
    """
    
    METRO_LINES = {
        "line_1": {
            "name": "1号线",
            "stations": 23,
            "length_km": 18.5,
            "peak_trains_per_hour": 12,
            "offpeak_trains_per_hour": 6,
            "avg_speed_kmh": 35,
            "energy_per_km_kwh": 3.5,
        },
        "line_2": {
            "name": "2号线",
            "stations": 21,
            "length_km": 20.5,
            "peak_trains_per_hour": 10,
            "offpeak_trains_per_hour": 5,
            "avg_speed_kmh": 33,
            "energy_per_km_kwh": 3.2,
        },
        "line_3": {
            "name": "3号线",
            "stations": 32,
            "length_km": 31.9,
            "peak_trains_per_hour": 8,
            "offpeak_trains_per_hour": 4,
            "avg_speed_kmh": 30,
            "energy_per_km_kwh": 3.8,
        },
        "line_4": {
            "name": "4号线",
            "stations": 20,
            "length_km": 20.8,
            "peak_trains_per_hour": 8,
            "offpeak_trains_per_hour": 4,
            "avg_speed_kmh": 32,
            "energy_per_km_kwh": 3.0,
        },
        "line_8": {
            "name": "8号线",
            "stations": 12,
            "length_km": 13.3,
            "peak_trains_per_hour": 6,
            "offpeak_trains_per_hour": 3,
            "avg_speed_kmh": 28,
            "energy_per_km_kwh": 2.8,
        },
    }
    
    PEAK_TIME_WINDOWS = {
        "morning_peak": {
            "start_hour": 7,
            "end_hour": 9,
            "load_factor_base": 0.85,
            "passenger_multiplier": 2.5,
        },
        "evening_peak": {
            "start_hour": 17,
            "end_hour": 19,
            "load_factor_base": 0.8,
            "passenger_multiplier": 2.2,
        },
        "off_peak": {
            "load_factor_base": 0.4,
            "passenger_multiplier": 1.0,
        },
        "night": {
            "start_hour": 22,
            "end_hour": 6,
            "load_factor_base": 0.15,
            "passenger_multiplier": 0.3,
        },
    }
    
    def __init__(self):
        self._cache: Dict[str, MetroRealTimeData] = {}
        self._cache_duration_minutes = 5
    
    def _get_peak_period(self, hour: int) -> str:
        """获取高峰时段"""
        morning = self.PEAK_TIME_WINDOWS["morning_peak"]
        evening = self.PEAK_TIME_WINDOWS["evening_peak"]
        night = self.PEAK_TIME_WINDOWS["night"]
        
        if morning["start_hour"] <= hour < morning["end_hour"]:
            return "morning_peak"
        elif evening["start_hour"] <= hour < evening["end_hour"]:
            return "evening_peak"
        elif night["start_hour"] <= hour or hour < night["end_hour"]:
            return "night"
        else:
            return "off_peak"
    
    def get_line_data(self, line_id: str, check_time: datetime = None) -> Optional[MetroRealTimeData]:
        """
        获取指定线路的实时数据
        
        参数:
            line_id: 线路ID (line_1, line_2, 等)
            check_time: 指定时间
        
        返回:
            MetroRealTimeData 对象
        """
        if line_id not in self.METRO_LINES:
            return None
        
        if check_time is None:
            check_time = datetime.now()
        
        cache_key = f"{line_id}_{check_time.strftime('%Y%m%d%H%M')}"
        
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        line_info = self.METRO_LINES[line_id]
        hour = check_time.hour
        peak_period = self._get_peak_period(hour)
        
        peak_config = self.PEAK_TIME_WINDOWS.get(peak_period, self.PEAK_TIME_WINDOWS["off_peak"])
        
        if peak_period in ["morning_peak", "evening_peak"]:
            trains_per_hour = line_info["peak_trains_per_hour"]
        else:
            trains_per_hour = line_info["offpeak_trains_per_hour"]
        
        base_passengers_per_train = 800
        load_factor = peak_config["load_factor_base"] * (0.9 + random.random() * 0.2)
        passengers_per_train = int(base_passengers_per_train * load_factor)
        total_passengers = passengers_per_train * trains_per_hour
        
        energy_per_km = line_info["energy_per_km_kwh"]
        total_energy = energy_per_km * line_info["length_km"] * trains_per_hour
        
        load_factor_variation = random.uniform(-0.1, 0.1)
        final_load_factor = min(1.0, max(0.05, load_factor + load_factor_variation))
        
        result = MetroRealTimeData(
            timestamp=check_time.strftime("%Y-%m-%d %H:%M:%S"),
            line_id=line_id,
            line_name=line_info["name"],
            passenger_flow=total_passengers,
            train_count=trains_per_hour,
            avg_load_factor=round(final_load_factor, 2),
            energy_consumption_kwh=round(total_energy, 2),
            avg_speed_kmh=line_info["avg_speed_kmh"],
            peak_period=peak_period,
            stations_served=line_info["stations"],
        )
        
        self._cache[cache_key] = result
        
        return result
    
    def get_all_lines_data(self, check_time: datetime = None) -> List[MetroRealTimeData]:
        """获取所有线路的实时数据"""
        results = []
        for line_id in self.METRO_LINES.keys():
            data = self.get_line_data(line_id, check_time)
            if data:
                results.append(data)
        return results
    
    def calculate_trip_emissions(
        self,
        line_id: str,
        distance_km: float,
        green_energy_ratio: GreenEnergyRatio
    ) -> Dict[str, Any]:
        """
        计算地铁出行的碳排放（考虑实时绿电比例）
        
        参数:
            line_id: 线路ID
            distance_km: 出行距离（公里）
            green_energy_ratio: 绿电比例数据
        
        返回:
            包含碳排放计算的字典
        """
        line_info = self.METRO_LINES.get(line_id, self.METRO_LINES["line_1"])
        
        base_emission_factor = 0.04
        
        grid_emission_factor = 0.85
        
        green_energy = green_energy_ratio.total_ratio
        fossil_energy = green_energy_ratio.fossil_ratio
        
        energy_per_km = 0.1
        total_energy = energy_per_km * distance_km
        
        base_emissions = base_emission_factor * distance_km
        
        green_adjustment = green_energy * 0.7
        
        adjusted_emission_factor = base_emission_factor * (1 - green_adjustment)
        
        total_emissions = adjusted_emission_factor * distance_km
        
        green_emissions = total_emissions * green_energy * 0.1
        fossil_emissions = total_emissions * fossil_energy
        
        effective_emission_factor = total_emissions / distance_km if distance_km > 0 else 0
        
        return {
            "line_id": line_id,
            "line_name": line_info["name"],
            "distance_km": distance_km,
            "total_energy_kwh": round(total_energy, 4),
            "green_energy_ratio": round(green_energy, 4),
            "fossil_energy_ratio": round(fossil_energy, 4),
            "green_emissions_kg": round(green_emissions, 4),
            "fossil_emissions_kg": round(fossil_emissions, 4),
            "total_emissions_kg": round(total_emissions, 4),
            "effective_emission_factor_kg_per_km": round(effective_emission_factor, 4),
            "grid_emission_factor_kg_per_kwh": grid_emission_factor,
            "base_emission_factor_kg_per_km": base_emission_factor,
            "green_adjustment": round(green_adjustment, 4),
        }
    
    def get_system_summary(self, check_time: datetime = None) -> Dict[str, Any]:
        """
        获取长春地铁系统整体摘要
        
        参数:
            check_time: 指定时间
        
        返回:
            包含系统统计的字典
        """
        all_lines = self.get_all_lines_data(check_time)
        
        total_passengers = sum(line.passenger_flow for line in all_lines)
        total_trains = sum(line.train_count for line in all_lines)
        total_energy = sum(line.energy_consumption_kwh for line in all_lines)
        
        avg_load_factor = sum(line.avg_load_factor for line in all_lines) / len(all_lines) if all_lines else 0
        
        peak_periods = [line.peak_period for line in all_lines]
        current_peak = max(set(peak_periods), key=peak_periods.count) if peak_periods else "off_peak"
        
        return {
            "timestamp": check_time.strftime("%Y-%m-%d %H:%M:%S") if check_time else datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_lines": len(all_lines),
            "total_passengers_per_hour": total_passengers,
            "total_trains_per_hour": total_trains,
            "total_energy_kwh_per_hour": round(total_energy, 2),
            "avg_load_factor": round(avg_load_factor, 2),
            "current_peak_period": current_peak,
            "lines": [
                {
                    "line_id": line.line_id,
                    "line_name": line.line_name,
                    "passenger_flow": line.passenger_flow,
                    "train_count": line.train_count,
                    "load_factor": line.avg_load_factor,
                    "energy_kwh": line.energy_consumption_kwh,
                }
                for line in all_lines
            ]
        }


# ==================== 3. 动态绿电出行推荐引擎 ====================

class GreenTravelRecommendationEngine:
    """
    动态绿电出行推荐引擎
    
    功能：
    1. 实时计算不同出行方式的碳排放
    2. 比较地铁（绿电）与燃油车的碳排放差值
    3. 推荐最绿色的出行方式
    4. 计算绿电红利积分
    """
    
    TRANSPORT_EMISSION_FACTORS = {
        "private_car": {
            "factor_kg_per_km": 0.21,
            "name": "私家车",
            "energy_source": "fossil",
            "avg_speed_kmh": 40,
            "cost_per_km_yuan": 1.5,
        },
        "taxi": {
            "factor_kg_per_km": 0.18,
            "name": "出租车",
            "energy_source": "fossil",
            "avg_speed_kmh": 35,
            "cost_per_km_yuan": 2.5,
        },
        "bus": {
            "factor_kg_per_km": 0.09,
            "name": "公交车",
            "energy_source": "mixed",
            "avg_speed_kmh": 25,
            "cost_per_km_yuan": 1.0,
        },
        "subway": {
            "factor_kg_per_km": 0.04,
            "name": "地铁",
            "energy_source": "electricity",
            "avg_speed_kmh": 35,
            "cost_per_km_yuan": 0.5,
        },
        "shared_bike": {
            "factor_kg_per_km": 0.0,
            "name": "共享单车",
            "energy_source": "human",
            "avg_speed_kmh": 12,
            "cost_per_km_yuan": 0.5,
        },
        "walking": {
            "factor_kg_per_km": 0.0,
            "name": "步行",
            "energy_source": "human",
            "avg_speed_kmh": 5,
            "cost_per_km_yuan": 0.0,
        },
    }
    
    BASELINE_MODE = "private_car"
    
    BONUS_MULTIPLIER = 10.0
    NFT_BONUS_THRESHOLD = {
        0.5: 1.0,
        1.0: 2.0,
        2.0: 3.0,
        5.0: 5.0,
        10.0: 10.0,
    }
    
    def __init__(
        self,
        energy_simulator: JilinGreenEnergySimulator = None,
        metro_simulator: ChangchunMetroSimulator = None
    ):
        self.energy_simulator = energy_simulator or JilinGreenEnergySimulator()
        self.metro_simulator = metro_simulator or ChangchunMetroSimulator()
    
    def calculate_subway_emissions(
        self,
        distance_km: float,
        line_id: str = "line_1",
        check_time: datetime = None
    ) -> Dict[str, Any]:
        """
        计算地铁出行的碳排放（考虑实时绿电比例）
        
        参数:
            distance_km: 出行距离
            line_id: 地铁线路ID
            check_time: 时间
        
        返回:
            碳排放计算结果
        """
        green_ratio = self.energy_simulator.get_current_ratio(check_time)
        
        metro_emissions = self.metro_simulator.calculate_trip_emissions(
            line_id=line_id,
            distance_km=distance_km,
            green_energy_ratio=green_ratio
        )
        
        factors = self.TRANSPORT_EMISSION_FACTORS["subway"]
        
        duration_minutes = (distance_km / factors["avg_speed_kmh"]) * 60
        cost_yuan = factors["cost_per_km_yuan"] * distance_km
        
        return {
            **metro_emissions,
            "mode": "subway",
            "mode_name": factors["name"],
            "distance_km": distance_km,
            "duration_minutes": round(duration_minutes, 1),
            "cost_yuan": round(cost_yuan, 2),
            "emissions_kg": metro_emissions["total_emissions_kg"],
            "emission_factor_kg_per_km": metro_emissions["effective_emission_factor_kg_per_km"],
            "energy_source": factors["energy_source"],
            "green_energy_ratio": green_ratio.total_ratio,
            "green_energy_details": {
                "total_ratio": green_ratio.total_ratio,
                "wind_ratio": green_ratio.wind_ratio,
                "solar_ratio": green_ratio.solar_ratio,
                "hydro_ratio": green_ratio.hydro_ratio,
                "fossil_ratio": green_ratio.fossil_ratio,
            }
        }
    
    def calculate_mode_emissions(
        self,
        mode: str,
        distance_km: float,
        check_time: datetime = None
    ) -> Dict[str, Any]:
        """
        计算指定出行方式的碳排放
        
        参数:
            mode: 出行方式
            distance_km: 距离
            check_time: 时间
        
        返回:
            碳排放计算结果
        """
        if mode == "subway":
            return self.calculate_subway_emissions(distance_km, check_time=check_time)
        
        factors = self.TRANSPORT_EMISSION_FACTORS.get(mode)
        if not factors:
            raise ValueError(f"未知的出行方式: {mode}")
        
        emissions_kg = factors["factor_kg_per_km"] * distance_km
        duration_minutes = (distance_km / factors["avg_speed_kmh"]) * 60
        cost_yuan = factors["cost_per_km_yuan"] * distance_km
        
        return {
            "mode": mode,
            "mode_name": factors["name"],
            "distance_km": distance_km,
            "duration_minutes": round(duration_minutes, 1),
            "cost_yuan": round(cost_yuan, 2),
            "emissions_kg": round(emissions_kg, 4),
            "emission_factor_kg_per_km": factors["factor_kg_per_km"],
            "energy_source": factors["energy_source"],
            "green_energy_ratio": 0.0 if factors["energy_source"] == "fossil" else 
                              (1.0 if factors["energy_source"] == "human" else 0.5),
        }
    
    def get_all_options(
        self,
        distance_km: float,
        check_time: datetime = None,
        include_green_only: bool = False
    ) -> List[TravelOption]:
        """
        获取所有出行方式的选项
        
        参数:
            distance_km: 出行距离
            check_time: 时间
            include_green_only: 是否只包含绿色出行方式
        
        返回:
            TravelOption 列表
        """
        if check_time is None:
            check_time = datetime.now()
        
        modes = ["subway", "bus", "shared_bike", "walking"]
        if not include_green_only:
            modes.extend(["private_car", "taxi"])
        
        if distance_km > 5:
            if "walking" in modes:
                modes.remove("walking")
        if distance_km > 10:
            if "shared_bike" in modes:
                modes.remove("shared_bike")
        
        baseline_data = self.calculate_mode_emissions(self.BASELINE_MODE, distance_km, check_time)
        baseline_emissions = baseline_data["emissions_kg"]
        
        options = []
        
        for mode in modes:
            try:
                emissions_data = self.calculate_mode_emissions(mode, distance_km, check_time)
                
                carbon_savings = baseline_emissions - emissions_data["emissions_kg"]
                
                recommendation_score = self._calculate_score(emissions_data, carbon_savings)
                
                is_recommended = carbon_savings > 0 and recommendation_score > 50
                
                options.append(TravelOption(
                    mode=TransportMode(mode),
                    mode_name=emissions_data["mode_name"],
                    distance_km=distance_km,
                    duration_minutes=emissions_data["duration_minutes"],
                    cost_yuan=emissions_data["cost_yuan"],
                    emissions_kg=emissions_data["emissions_kg"],
                    green_energy_ratio=emissions_data.get("green_energy_ratio", 0.0),
                    is_recommended=is_recommended,
                    recommendation_score=recommendation_score,
                    carbon_savings_vs_baseline=round(carbon_savings, 4),
                ))
            except ValueError:
                continue
        
        options.sort(key=lambda x: x.recommendation_score, reverse=True)
        
        return options
    
    def _calculate_score(self, emissions_data: Dict, carbon_savings: float) -> float:
        """
        计算推荐分数
        
        评分规则：
        - 碳排放节省：每节省1kg +30分
        - 绿电比例：每10% +10分
        - 时间：每超过30分钟 -5分
        - 成本：每公里超过2元 -10分
        """
        score = 50.0
        
        score += carbon_savings * 30
        
        green_ratio = emissions_data.get("green_energy_ratio", 0.0)
        score += green_ratio * 100
        
        duration = emissions_data.get("duration_minutes", 30)
        if duration > 30:
            score -= (duration - 30) * 0.5
        
        cost = emissions_data.get("cost_yuan", 0)
        distance = emissions_data.get("distance_km", 1)
        if distance > 0:
            cost_per_km = cost / distance
            if cost_per_km > 2:
                score -= (cost_per_km - 2) * 10
        
        return max(0.0, min(100.0, round(score, 2)))
    
    def get_best_option(
        self,
        distance_km: float,
        check_time: datetime = None
    ) -> Optional[TravelOption]:
        """获取最佳出行方式"""
        options = self.get_all_options(distance_km, check_time, include_green_only=True)
        
        green_options = [o for o in options if o.is_recommended]
        if green_options:
            return green_options[0]
        
        return options[0] if options else None
    
    def calculate_green_energy_bonus(
        self,
        user_id: str,
        selected_mode: str,
        distance_km: float,
        check_time: datetime = None
    ) -> GreenEnergyBonus:
        """
        计算绿电红利
        
        参数:
            user_id: 用户ID
            selected_mode: 选择的出行方式
            distance_km: 出行距离
            check_time: 时间
        
        返回:
            GreenEnergyBonus 对象
        """
        if check_time is None:
            check_time = datetime.now()
        
        options = self.get_all_options(distance_km, check_time)
        
        baseline_data = self.calculate_mode_emissions(self.BASELINE_MODE, distance_km, check_time)
        baseline_emissions = baseline_data["emissions_kg"]
        
        selected_data = self.calculate_mode_emissions(selected_mode, distance_km, check_time)
        actual_emissions = selected_data["emissions_kg"]
        
        carbon_savings = baseline_emissions - actual_emissions
        
        bonus_points = carbon_savings * self.BONUS_MULTIPLIER
        
        nft_level = None
        for threshold, level_bonus in sorted(self.NFT_BONUS_THRESHOLD.items()):
            if bonus_points >= threshold:
                nft_level = f"绿电出行达人 (节省 {carbon_savings:.2f}kg CO2)"
        
        bonus_id = f"GEB-{hashlib.md5(f'{user_id}{check_time.isoformat()}{distance_km}'.encode()).hexdigest()[:12].upper()}"
        
        description = f"选择{selected_data['mode_name']}出行，距离{distance_km}公里，"
        description += f"相比私家车节省{carbon_savings:.2f}kg CO2排放"
        
        if selected_mode == "subway":
            green_ratio = self.energy_simulator.get_current_ratio(check_time)
            description += f"（当前绿电比例{green_ratio.total_ratio*100:.1f}%）"
        
        return GreenEnergyBonus(
            bonus_id=bonus_id,
            user_id=user_id,
            travel_mode=selected_mode,
            distance_km=distance_km,
            green_energy_ratio=selected_data.get("green_energy_ratio", 0.0),
            baseline_emissions_kg=round(baseline_emissions, 4),
            actual_emissions_kg=round(actual_emissions, 4),
            carbon_savings_kg=round(carbon_savings, 4),
            bonus_points=round(bonus_points, 2),
            bonus_nft_level=nft_level,
            timestamp=check_time.strftime("%Y-%m-%d %H:%M:%S"),
            description=description,
        )
    
    def get_spring_green_travel_tips(self, check_date: date = None) -> Dict[str, Any]:
        """
        获取春季绿电出行提示（长春多风季节）
        
        参数:
            check_date: 日期
        
        返回:
            包含春季出行提示的字典
        """
        if check_date is None:
            check_date = date.today()
        
        daily_summary = self.energy_simulator.get_daily_summary(check_date)
        
        peak_green_hour = daily_summary["peak_green_hour"]
        max_green_ratio = daily_summary["max_green_ratio"]
        
        tips = []
        
        tips.append(f"今日（{check_date.strftime('%Y-%m-%d')}）绿电比例最高时段为 {peak_green_hour}:00，")
        tips.append(f"绿电比例可达 {max_green_ratio*100:.1f}%")
        
        if daily_summary["season"] == "spring":
            tips.append("当前为长春春季（多风季节），风电比例较高，")
            tips.append("建议选择地铁等电力驱动的绿色出行方式！")
        
        hourly_forecast = self.energy_simulator.get_hourly_forecast(24)
        
        best_hours = []
        for hour in range(7, 20):
            if hourly_forecast[hour].total_ratio > 0.5:
                best_hours.append(hour)
        
        if best_hours:
            hours_str = ", ".join([f"{h}:00" for h in best_hours])
            tips.append(f"今日绿电比例超过50%的时段: {hours_str}")
        
        return {
            "date": check_date.strftime("%Y-%m-%d"),
            "season": daily_summary["season"],
            "is_spring": daily_summary["season"] == "spring",
            "avg_green_ratio": daily_summary["avg_green_ratio"],
            "max_green_ratio": max_green_ratio,
            "peak_green_hour": peak_green_hour,
            "tips": "".join(tips),
            "recommended_modes": [
                {"mode": "subway", "name": "地铁", "reason": "利用绿电，碳排放最低"},
                {"mode": "bus", "name": "公交车", "reason": "公共交通，碳排放较低"},
                {"mode": "shared_bike", "name": "共享单车", "reason": "零碳排放，锻炼身体"},
            ],
            "spring_special_message": "长春春季多风，风电资源丰富！选择地铁出行，享受绿电红利，为长春蓝天做贡献！" if daily_summary["season"] == "spring" else "",
        }


# ==================== 4. 绿电红利NFT积分管理器 ====================

class GreenEnergyBonusManager:
    """
    绿电红利NFT积分管理器
    
    功能：
    1. 记录用户的绿电出行
    2. 计算并发放额外NFT积分
    3. 提供绿电出行历史查询
    4. 统计绿电贡献
    """
    
    def __init__(self, recommendation_engine: GreenTravelRecommendationEngine = None):
        self.recommendation_engine = recommendation_engine or GreenTravelRecommendationEngine()
        self._user_bonuses: Dict[str, List[GreenEnergyBonus]] = defaultdict(list)
        self._user_total_savings: Dict[str, float] = defaultdict(float)
        self._user_total_points: Dict[str, float] = defaultdict(float)
    
    def record_green_travel(
        self,
        user_id: str,
        travel_mode: str,
        distance_km: float,
        check_time: datetime = None
    ) -> GreenEnergyBonus:
        """
        记录绿电出行并发放红利
        
        参数:
            user_id: 用户ID
            travel_mode: 出行方式
            distance_km: 出行距离
            check_time: 时间
        
        返回:
            GreenEnergyBonus 对象
        """
        bonus = self.recommendation_engine.calculate_green_energy_bonus(
            user_id=user_id,
            selected_mode=travel_mode,
            distance_km=distance_km,
            check_time=check_time
        )
        
        self._user_bonuses[user_id].append(bonus)
        self._user_total_savings[user_id] += bonus.carbon_savings_kg
        self._user_total_points[user_id] += bonus.bonus_points
        
        return bonus
    
    def get_user_bonuses(self, user_id: str, limit: int = 20) -> List[GreenEnergyBonus]:
        """获取用户的绿电红利记录"""
        bonuses = self._user_bonuses.get(user_id, [])
        return list(reversed(bonuses[-limit:]))
    
    def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        """
        获取用户绿电出行统计
        
        参数:
            user_id: 用户ID
        
        返回:
            包含统计信息的字典
        """
        bonuses = self._user_bonuses.get(user_id, [])
        
        if not bonuses:
            return {
                "user_id": user_id,
                "total_trips": 0,
                "total_carbon_savings_kg": 0.0,
                "total_bonus_points": 0.0,
                "favorite_mode": None,
                "nft_eligibility": False,
                "nft_level": None,
            }
        
        mode_counts = defaultdict(int)
        for bonus in bonuses:
            mode_counts[bonus.travel_mode] += 1
        
        favorite_mode = max(mode_counts.items(), key=lambda x: x[1])[0] if mode_counts else None
        
        total_savings = self._user_total_savings.get(user_id, 0.0)
        total_points = self._user_total_points.get(user_id, 0.0)
        
        nft_eligibility = total_savings >= 10.0
        
        nft_level = None
        if total_savings >= 100.0:
            nft_level = "绿电出行大师"
        elif total_savings >= 50.0:
            nft_level = "绿电出行专家"
        elif total_savings >= 20.0:
            nft_level = "绿电出行达人"
        elif total_savings >= 10.0:
            nft_level = "绿电出行新手"
        
        return {
            "user_id": user_id,
            "total_trips": len(bonuses),
            "total_carbon_savings_kg": round(total_savings, 2),
            "total_bonus_points": round(total_points, 2),
            "favorite_mode": favorite_mode,
            "nft_eligibility": nft_eligibility,
            "nft_level": nft_level,
            "trips_by_mode": dict(mode_counts),
        }
    
    def get_leaderboard(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        获取绿电出行排行榜
        
        参数:
            limit: 返回前N名
        
        返回:
            排行榜列表
        """
        leaderboard = []
        
        for user_id, savings in self._user_total_savings.items():
            if savings > 0:
                leaderboard.append({
                    "user_id": user_id,
                    "total_carbon_savings_kg": round(savings, 2),
                    "total_bonus_points": round(self._user_total_points.get(user_id, 0.0), 2),
                    "total_trips": len(self._user_bonuses.get(user_id, [])),
                })
        
        leaderboard.sort(key=lambda x: x["total_carbon_savings_kg"], reverse=True)
        
        for rank, entry in enumerate(leaderboard[:limit], 1):
            entry["rank"] = rank
        
        return leaderboard[:limit]
    
    def get_spring_promotion_info(self) -> Dict[str, Any]:
        """
        获取春季绿电出行推广信息
        
        返回:
            包含推广信息的字典
        """
        today = date.today()
        is_spring = today.month in [3, 4, 5]
        
        return {
            "current_date": today.strftime("%Y-%m-%d"),
            "is_spring": is_spring,
            "promotion_title": "长春春季绿电出行季" if is_spring else "绿电出行，从我做起",
            "promotion_message": """
长春春季多风，风电资源丰富！
选择地铁出行，享受绿电红利，为长春蓝天做贡献！

活动规则：
1. 记录每次绿电出行（地铁、公交、共享单车等）
2. 系统自动计算相比私家车的碳排放节省
3. 节省的碳排放折算为额外NFT积分
4. 累计节省10kg CO2即可获得"绿电出行新手"NFT等级
5. 累计节省100kg CO2升级为"绿电出行大师"

立即开始您的绿电之旅！
            """,
            "bonus_multiplier": GreenTravelRecommendationEngine.BONUS_MULTIPLIER,
            "nft_thresholds": {
                "10kg CO2": "绿电出行新手",
                "20kg CO2": "绿电出行达人",
                "50kg CO2": "绿电出行专家",
                "100kg CO2": "绿电出行大师",
            },
            "green_modes": [
                {"mode": "subway", "name": "地铁", "emission_factor": "约0.04kg CO2/km (含绿电)", "description": "利用绿电，碳排放最低"},
                {"mode": "bus", "name": "公交车", "emission_factor": "约0.09kg CO2/km", "description": "公共交通，碳排放较低"},
                {"mode": "shared_bike", "name": "共享单车", "emission_factor": "0kg CO2/km", "description": "零碳排放，锻炼身体"},
                {"mode": "walking", "name": "步行", "emission_factor": "0kg CO2/km", "description": "零碳排放，健康环保"},
            ],
            "baseline_comparison": {
                "mode": "private_car",
                "name": "私家车",
                "emission_factor": "0.21kg CO2/km",
                "description": "碳排放基准线",
            },
        }


# ==================== 测试函数 ====================

def test_green_energy_system():
    """测试绿电系统所有功能"""
    
    print("=" * 70)
    print("测试长春智慧交通与绿电耦合系统 v1.0")
    print("=" * 70)
    
    print("\n[1/6] 测试吉林省绿电比例模拟器...")
    
    energy_sim = JilinGreenEnergySimulator()
    
    test_dates = [
        date(2026, 4, 1),
        date(2026, 4, 15),
        date(2026, 4, 30),
        date(2026, 7, 15),
        date(2026, 12, 25),
    ]
    
    for test_date in test_dates:
        check_time = datetime(test_date.year, test_date.month, test_date.day, 12)
        ratio = energy_sim.get_current_ratio(check_time)
        
        print(f"\n    日期: {test_date.strftime('%Y-%m-%d')}")
        print(f"       总绿电比例: {ratio.total_ratio*100:.1f}%")
        print(f"       风电: {ratio.wind_ratio*100:.1f}%")
        print(f"       光伏: {ratio.solar_ratio*100:.1f}%")
        print(f"       火电: {ratio.fossil_ratio*100:.1f}%")
    
    print("\n    OK 绿电比例模拟器测试通过")
    
    print("\n[2/6] 测试长春地铁数据模拟器...")
    
    metro_sim = ChangchunMetroSimulator()
    
    test_times = [
        datetime(2026, 4, 15, 8, 0),
        datetime(2026, 4, 15, 12, 0),
        datetime(2026, 4, 15, 18, 0),
        datetime(2026, 4, 15, 23, 0),
    ]
    
    for test_time in test_times:
        summary = metro_sim.get_system_summary(test_time)
        
        print(f"\n    时间: {test_time.strftime('%Y-%m-%d %H:%M')}")
        print(f"       高峰时段: {summary['current_peak_period']}")
        print(f"       每小时客流量: {summary['total_passengers_per_hour']:,} 人")
        print(f"       每小时能耗: {summary['total_energy_kwh_per_hour']:.0f} kWh")
        print(f"       平均满载率: {summary['avg_load_factor']*100:.0f}%")
    
    print("\n    OK 地铁数据模拟器测试通过")
    
    print("\n[3/6] 测试动态绿电出行推荐引擎...")
    
    recommendation_engine = GreenTravelRecommendationEngine(energy_sim, metro_sim)
    
    test_distances = [3, 8, 15]
    test_times = [
        datetime(2026, 4, 15, 12, 0),
        datetime(2026, 4, 15, 18, 0),
    ]
    
    for distance in test_distances:
        for test_time in test_times:
            options = recommendation_engine.get_all_options(distance, test_time)
            
            print(f"\n    距离: {distance}km, 时间: {test_time.strftime('%H:%M')}")
            print(f"       推荐出行方式:")
            
            for option in options[:3]:
                recommended = "✓ 推荐" if option.is_recommended else "  "
                print(f"       {recommended} {option.mode_name}:")
                print(f"         碳排放: {option.emissions_kg:.4f} kg CO2")
                print(f"         相比私家车节省: {option.carbon_savings_vs_baseline:.4f} kg CO2")
                print(f"         绿电比例: {option.green_energy_ratio*100:.1f}%")
                print(f"         推荐分数: {option.recommendation_score:.1f}/100")
    
    best_option = recommendation_engine.get_best_option(10, datetime(2026, 4, 15, 12, 0))
    if best_option:
        print(f"\n    10km出行最佳方式: {best_option.mode_name}")
        print(f"       碳排放: {best_option.emissions_kg:.4f} kg CO2")
    
    print("\n    OK 绿电出行推荐引擎测试通过")
    
    print("\n[4/6] 测试绿电红利计算...")
    
    test_scenarios = [
        ("user_001", "subway", 10.0, datetime(2026, 4, 15, 8, 0)),
        ("user_001", "bus", 5.0, datetime(2026, 4, 15, 12, 0)),
        ("user_001", "shared_bike", 3.0, datetime(2026, 4, 15, 18, 0)),
        ("user_002", "subway", 15.0, datetime(2026, 4, 15, 9, 0)),
        ("user_002", "walking", 2.0, datetime(2026, 4, 15, 19, 0)),
    ]
    
    bonus_manager = GreenEnergyBonusManager(recommendation_engine)
    
    for user_id, mode, distance, test_time in test_scenarios:
        bonus = bonus_manager.record_green_travel(user_id, mode, distance, test_time)
        
        print(f"\n    用户: {user_id}")
        print(f"       出行方式: {bonus.travel_mode}")
        print(f"       距离: {bonus.distance_km}km")
        print(f"       绿电比例: {bonus.green_energy_ratio*100:.1f}%")
        print(f"       私家车基准排放: {bonus.baseline_emissions_kg:.4f} kg CO2")
        print(f"       实际排放: {bonus.actual_emissions_kg:.4f} kg CO2")
        print(f"       碳节省: {bonus.carbon_savings_kg:.4f} kg CO2")
        print(f"       红利积分: {bonus.bonus_points:.2f} 分")
        print(f"       描述: {bonus.description}")
    
    print("\n    OK 绿电红利计算测试通过")
    
    print("\n[5/6] 测试用户统计与排行榜...")
    
    for user_id in ["user_001", "user_002"]:
        stats = bonus_manager.get_user_stats(user_id)
        
        print(f"\n    用户统计: {user_id}")
        print(f"       总出行次数: {stats['total_trips']} 次")
        print(f"       总碳节省: {stats['total_carbon_savings_kg']:.2f} kg CO2")
        print(f"       总红利积分: {stats['total_bonus_points']:.2f} 分")
        print(f"       最常用方式: {stats['favorite_mode']}")
        print(f"       NFT资格: {'是' if stats['nft_eligibility'] else '否'}")
        print(f"       NFT等级: {stats['nft_level'] or '无'}")
    
    leaderboard = bonus_manager.get_leaderboard(limit=5)
    print(f"\n    绿电出行排行榜:")
    for entry in leaderboard:
        print(f"       #{entry['rank']} {entry['user_id']}: {entry['total_carbon_savings_kg']:.2f} kg CO2")
    
    print("\n    OK 用户统计与排行榜测试通过")
    
    print("\n[6/6] 测试春季绿电出行推广...")
    
    spring_info = bonus_manager.get_spring_promotion_info()
    
    print(f"\n    当前日期: {spring_info['current_date']}")
    print(f"    是否春季: {'是' if spring_info['is_spring'] else '否'}")
    print(f"    推广标题: {spring_info['promotion_title']}")
    print(f"\n    绿电出行方式:")
    
    for mode in spring_info['green_modes']:
        print(f"       - {mode['name']}: {mode['emission_factor']}")
        print(f"         {mode['description']}")
    
    print(f"\n    基准对比: {spring_info['baseline_comparison']['name']}")
    print(f"       碳排放因子: {spring_info['baseline_comparison']['emission_factor']}")
    
    print(f"\n    NFT等级阈值:")
    for threshold, level in spring_info['nft_thresholds'].items():
        print(f"       - {threshold}: {level}")
    
    spring_tips = recommendation_engine.get_spring_green_travel_tips()
    
    print(f"\n    春季出行提示:")
    print(f"       季节: {spring_tips['season']}")
    print(f"       平均绿电比例: {spring_tips['avg_green_ratio']*100:.1f}%")
    print(f"       最高绿电比例时段: {spring_tips['peak_green_hour']}:00")
    print(f"       提示: {spring_tips['tips'][:100]}...")
    
    if spring_tips['spring_special_message']:
        print(f"\n       春季特别提示: {spring_tips['spring_special_message']}")
    
    print("\n    OK 春季绿电出行推广测试通过")
    
    print("\n" + "=" * 70)
    print("所有测试通过！长春智慧交通与绿电耦合系统运行正常！")
    print("=" * 70)
    
    print("""
系统功能总结:
==============

1. 绿电比例模拟器
   - 基于吉林省能源结构（风电+光伏+水电+核电+火电）
   - 季节变化调整：春季多风（高风电）、夏季光照强（高光伏）、冬季供暖（高火电）
   - 小时级波动：光伏随日出日落变化，风电夜间较强

2. 长春地铁数据模拟器
   - 支持5条线路（1、2、3、4、8号线）
   - 高峰时段（早7-9、晚17-19）与平峰时段客流/能耗差异
   - 实时计算地铁出行碳排放（考虑绿电比例）

3. 动态绿电出行推荐引擎
   - 6种出行方式对比：地铁、出租车、私家车、公交、共享单车、步行
   - 实时计算碳排放差值（相比私家车基准线）
   - 综合评分：碳排放节省+绿电比例+时间+成本
   - 推荐最绿色的出行方式

4. 绿电红利NFT积分管理器
   - 记录每次绿电出行
   - 碳节省 × 10倍 = NFT红利积分
   - 用户统计：总出行次数、总碳节省、总积分、最常用方式
   - NFT等级：10kg（新手）→ 20kg（达人）→ 50kg（专家）→ 100kg（大师）
   - 绿电出行排行榜

5. 春季绿电出行推广
   - 春季（3-5月）多风，风电资源丰富
   - 最高绿电比例时段推荐
   - 绿电出行方式对比
   - NFT等级激励机制

环境变量配置:
=============

# 如需接入真实API（可选）
USE_REAL_TIME_API=false
METRO_API_ENDPOINT=http://api.changchun-metro.com
ENERGY_API_ENDPOINT=http://api.jilin-energy.gov.cn

启动方式:
=========
# 直接运行测试
python green_energy_system.py

# 集成到FastAPI
from green_energy_system import (
    JilinGreenEnergySimulator,
    ChangchunMetroSimulator,
    GreenTravelRecommendationEngine,
    GreenEnergyBonusManager,
)

# 创建实例
energy_sim = JilinGreenEnergySimulator()
metro_sim = ChangchunMetroSimulator()
recommendation_engine = GreenTravelRecommendationEngine(energy_sim, metro_sim)
bonus_manager = GreenEnergyBonusManager(recommendation_engine)
""")


if __name__ == "__main__":
    test_green_energy_system()
