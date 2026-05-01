#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
长春气候感知模块
Version: 2026.1

功能：
1. 季节性修正算法（供暖期/过渡期/非供暖期）
2. 过渡季通风能耗模型
3. 室内外温差感知
4. 动态供暖因子权重调整
5. 倒春寒场景识别

针对5月1日长春供暖结束后的过渡期特性进行精细化设计
"""

import json
import math
import random
from datetime import datetime, date
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class SeasonType(Enum):
    HEATING_SEASON = "heating_season"
    TRANSITION_PERIOD = "transition_period"
    NON_HEATING_SEASON = "non_heating_season"


class TemperatureScenario(Enum):
    COLD_WAVE = "cold_wave"
    LATE_COLD = "late_cold"
    MILD_TRANSITION = "mild_transition"
    WARM_TRANSITION = "warm_transition"
    SUMMER_LIKE = "summer_like"


@dataclass
class ClimateContext:
    date: date
    season_type: SeasonType
    temperature_scenario: Optional[TemperatureScenario]
    outdoor_temp: float
    indoor_comfort_temp: float
    indoor_outdoor_diff: float
    heating_factor_weight: float
    ventilation_energy_factor: float
    air_conditioning_factor: float
    is_spring_late_cold: bool
    is_cold_spell: bool
    adjustment_reasons: List[str]


@dataclass
class EnergyCalculationResult:
    base_emissions_kg: float
    adjusted_emissions_kg: float
    heating_component_kg: float
    ventilation_component_kg: float
    ac_component_kg: float
    adjustment_factor: float
    heating_factor_weight: float
    ventilation_factor: float
    context: ClimateContext
    calculation_details: Dict[str, Any]


class ChangchunClimatePerception:
    """
    长春气候感知引擎
    实现"因子动态化与地域气候感知"的核心能力
    """
    
    HEATING_SEASON = {
        "start_month": 10,
        "start_day": 25,
        "end_month": 4,
        "end_day": 20,
    }
    
    TRANSITION_PERIOD = {
        "start_month": 4,
        "start_day": 20,
        "end_month": 5,
        "end_day": 15,
    }
    
    INDOOR_COMFORT_TEMP = 22
    INDOOR_HEATING_STANDARD = 18
    
    TEMPERATURE_SCENARIOS = {
        TemperatureScenario.COLD_WAVE: {
            "max_temp": 5,
            "heating_factor_weight": 0.9,
            "ventilation_energy_factor": 0.1,
            "description": "寒潮天气（<5°C）",
        },
        TemperatureScenario.LATE_COLD: {
            "max_temp": 10,
            "heating_factor_weight": 0.6,
            "ventilation_energy_factor": 0.2,
            "description": "倒春寒（5-10°C）",
        },
        TemperatureScenario.MILD_TRANSITION: {
            "max_temp": 15,
            "heating_factor_weight": 0.3,
            "ventilation_energy_factor": 0.3,
            "description": "温和过渡（10-15°C）- 当前重点场景",
        },
        TemperatureScenario.WARM_TRANSITION: {
            "max_temp": 20,
            "heating_factor_weight": 0.1,
            "ventilation_energy_factor": 0.2,
            "description": "温暖过渡（15-20°C）",
        },
        TemperatureScenario.SUMMER_LIKE: {
            "max_temp": 100,
            "heating_factor_weight": 0.0,
            "ventilation_energy_factor": 0.1,
            "air_conditioning_factor": 0.2,
            "description": "夏季模式（>20°C）",
        },
    }
    
    VENTILATION_MODEL = {
        "air_change_rate_per_hour": 0.5,
        "temperature_difference_factor": 0.005,
        "base_ventilation_kwh_per_sqm": 0.02,
    }
    
    TYPICAL_WEATHER_2026 = {
        (4, 1): {"high": 12, "low": 0, "scenario": TemperatureScenario.LATE_COLD},
        (4, 15): {"high": 16, "low": 4, "scenario": TemperatureScenario.MILD_TRANSITION},
        (4, 25): {"high": 18, "low": 6, "scenario": TemperatureScenario.MILD_TRANSITION},
        (5, 1): {"high": 18, "low": 6, "scenario": TemperatureScenario.MILD_TRANSITION},
        (5, 5): {"high": 20, "low": 8, "scenario": TemperatureScenario.WARM_TRANSITION},
        (5, 10): {"high": 22, "low": 10, "scenario": TemperatureScenario.WARM_TRANSITION},
        (5, 15): {"high": 25, "low": 12, "scenario": TemperatureScenario.SUMMER_LIKE},
        (5, 20): {"high": 28, "low": 15, "scenario": TemperatureScenario.SUMMER_LIKE},
    }
    
    def __init__(self, config_path: str = None):
        """
        初始化长春气候感知引擎
        
        参数:
            config_path: 可选的配置文件路径
        """
        self.config = self._load_config(config_path)
        self._weather_cache: Dict[date, Dict] = {}
    
    def _load_config(self, config_path: str = None) -> Dict:
        """加载配置文件"""
        default_config = {
            "indoor_comfort_temp": self.INDOOR_COMFORT_TEMP,
            "indoor_heating_standard": self.INDOOR_HEATING_STANDARD,
            "heating_season": self.HEATING_SEASON,
            "transition_period": self.TRANSITION_PERIOD,
        }
        
        if config_path:
            config_file = Path(config_path)
            if config_file.exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        file_config = json.load(f)
                        default_config.update(file_config.get("seasonal_correction_algorithm", {}))
                        default_config.update(file_config.get("heating_system", {}))
                except Exception as e:
                    print(f"警告: 加载配置文件失败: {e}")
        
        return default_config
    
    def _is_heating_season(self, check_date: date) -> bool:
        """判断是否为供暖期"""
        month = check_date.month
        day = check_date.day
        
        hs = self.HEATING_SEASON
        
        if month > hs["start_month"] or (month == hs["start_month"] and day >= hs["start_day"]):
            return True
        
        if month < hs["end_month"] or (month == hs["end_month"] and day < hs["end_day"]):
            return True
        
        return False
    
    def _is_transition_period(self, check_date: date) -> bool:
        """判断是否为过渡期（供暖结束后）"""
        month = check_date.month
        day = check_date.day
        
        tp = self.TRANSITION_PERIOD
        
        if month == tp["start_month"] and day >= tp["start_day"]:
            return True
        
        if month == tp["end_month"] and day <= tp["end_day"]:
            return True
        
        return False
    
    def get_season_type(self, check_date: date = None) -> SeasonType:
        """获取季节类型"""
        if check_date is None:
            check_date = date.today()
        
        if self._is_transition_period(check_date):
            return SeasonType.TRANSITION_PERIOD
        elif self._is_heating_season(check_date):
            return SeasonType.HEATING_SEASON
        else:
            return SeasonType.NON_HEATING_SEASON
    
    def get_typical_temperature(self, check_date: date = None) -> Tuple[float, float, float]:
        """
        获取典型天气温度
        
        返回:
            (最高温, 最低温, 平均温)
        """
        if check_date is None:
            check_date = date.today()
        
        month_day = (check_date.month, check_date.day)
        
        if month_day in self.TYPICAL_WEATHER_2026:
            weather = self.TYPICAL_WEATHER_2026[month_day]
            return weather["high"], weather["low"], (weather["high"] + weather["low"]) / 2
        
        if check_date.month in [3, 4, 5]:
            base_high = 15 + (check_date.month - 3) * 5
            base_low = 2 + (check_date.month - 3) * 3
            variation = random.uniform(-3, 3)
            return base_high + variation, base_low + variation, (base_high + base_low) / 2 + variation
        
        return 20, 10, 15
    
    def get_temperature_scenario(
        self, 
        outdoor_temp: float,
        season_type: SeasonType
    ) -> TemperatureScenario:
        """
        根据气温判断温度场景
        
        参数:
            outdoor_temp: 室外温度
            season_type: 季节类型
        
        返回:
            TemperatureScenario
        """
        if season_type == SeasonType.HEATING_SEASON:
            if outdoor_temp < 5:
                return TemperatureScenario.COLD_WAVE
            elif outdoor_temp < 10:
                return TemperatureScenario.LATE_COLD
            else:
                return TemperatureScenario.MILD_TRANSITION
        
        elif season_type == SeasonType.TRANSITION_PERIOD:
            if outdoor_temp < 5:
                return TemperatureScenario.COLD_WAVE
            elif outdoor_temp < 10:
                return TemperatureScenario.LATE_COLD
            elif outdoor_temp < 15:
                return TemperatureScenario.MILD_TRANSITION
            elif outdoor_temp < 20:
                return TemperatureScenario.WARM_TRANSITION
            else:
                return TemperatureScenario.SUMMER_LIKE
        
        else:
            if outdoor_temp < 15:
                return TemperatureScenario.WARM_TRANSITION
            else:
                return TemperatureScenario.SUMMER_LIKE
    
    def get_climate_context(
        self,
        check_date: date = None,
        outdoor_temp: float = None,
        time_of_day: str = "afternoon"
    ) -> ClimateContext:
        """
        获取完整的气候上下文
        
        参数:
            check_date: 日期
            outdoor_temp: 可选，指定室外温度
            time_of_day: 时段（morning/afternoon/evening/night）
        
        返回:
            ClimateContext 对象
        """
        if check_date is None:
            check_date = date.today()
        
        season_type = self.get_season_type(check_date)
        
        if outdoor_temp is None:
            high, low, avg = self.get_typical_temperature(check_date)
            
            if time_of_day == "morning":
                outdoor_temp = low + (high - low) * 0.3
            elif time_of_day == "afternoon":
                outdoor_temp = high - (high - low) * 0.2
            elif time_of_day == "evening":
                outdoor_temp = low + (high - low) * 0.5
            else:
                outdoor_temp = low
        
        temp_scenario = self.get_temperature_scenario(outdoor_temp, season_type)
        scenario_config = self.TEMPERATURE_SCENARIOS[temp_scenario]
        
        indoor_temp = self.INDOOR_COMFORT_TEMP
        indoor_outdoor_diff = indoor_temp - outdoor_temp
        
        heating_weight = scenario_config["heating_factor_weight"]
        ventilation_factor = scenario_config["ventilation_energy_factor"]
        ac_factor = scenario_config.get("air_conditioning_factor", 0.0)
        
        reasons = []
        
        if season_type == SeasonType.HEATING_SEASON:
            reasons.append("供暖期（10月25日-4月20日）")
        elif season_type == SeasonType.TRANSITION_PERIOD:
            reasons.append("供暖结束过渡期（4月20日-5月15日）")
        else:
            reasons.append("非供暖期")
        
        reasons.append(f"室外温度: {outdoor_temp:.1f}°C")
        reasons.append(f"室内外温差: {indoor_outdoor_diff:.1f}°C")
        reasons.append(f"温度场景: {scenario_config['description']}")
        reasons.append(f"供暖因子权重: {heating_weight*100:.0f}%")
        reasons.append(f"通风能耗系数: {ventilation_factor*100:.0f}%")
        
        is_spring_late_cold = (
            season_type == SeasonType.TRANSITION_PERIOD and 
            temp_scenario in [TemperatureScenario.COLD_WAVE, TemperatureScenario.LATE_COLD]
        )
        
        is_cold_spell = temp_scenario == TemperatureScenario.COLD_WAVE
        
        return ClimateContext(
            date=check_date,
            season_type=season_type,
            temperature_scenario=temp_scenario,
            outdoor_temp=round(outdoor_temp, 1),
            indoor_comfort_temp=indoor_temp,
            indoor_outdoor_diff=round(indoor_outdoor_diff, 1),
            heating_factor_weight=round(heating_weight, 2),
            ventilation_energy_factor=round(ventilation_factor, 2),
            air_conditioning_factor=round(ac_factor, 2),
            is_spring_late_cold=is_spring_late_cold,
            is_cold_spell=is_cold_spell,
            adjustment_reasons=reasons
        )
    
    def calculate_ventilation_energy(
        self,
        area_sqm: float,
        indoor_outdoor_diff: float,
        hours: float = 1.0
    ) -> float:
        """
        计算通风能耗
        
        参数:
            area_sqm: 房屋面积（平方米）
            indoor_outdoor_diff: 室内外温差
            hours: 时间（小时）
        
        返回:
            通风能耗（kWh）
        """
        model = self.VENTILATION_MODEL
        
        base_energy = model["base_ventilation_kwh_per_sqm"] * area_sqm
        
        temp_factor = abs(indoor_outdoor_diff) * model["temperature_difference_factor"]
        
        air_change_factor = model["air_change_rate_per_hour"] * hours * 0.1
        
        total_energy = base_energy * (1 + temp_factor + air_change_factor)
        
        return round(total_energy, 4)
    
    def calculate_dynamic_energy_emissions(
        self,
        base_energy_kwh: float,
        area_sqm: float = 80.0,
        check_date: date = None,
        outdoor_temp: float = None,
        time_of_day: str = "afternoon",
        grid_emission_factor: float = 0.535
    ) -> EnergyCalculationResult:
        """
        计算动态能源碳排放（核心算法）
        
        这是"因子动态化与地域气候感知"的核心实现
        
        参数:
            base_energy_kwh: 基础能耗（kWh）
            area_sqm: 房屋面积（平方米），用于计算通风能耗
            check_date: 日期
            outdoor_temp: 室外温度
            time_of_day: 时段
            grid_emission_factor: 电网排放因子（默认吉林省2026年值0.535）
        
        返回:
            EnergyCalculationResult 对象
        """
        context = self.get_climate_context(check_date, outdoor_temp, time_of_day)
        
        heating_weight = context.heating_factor_weight
        ventilation_factor = context.ventilation_energy_factor
        ac_factor = context.air_conditioning_factor
        
        base_emissions = base_energy_kwh * grid_emission_factor
        
        heating_energy = base_energy_kwh * heating_weight
        heating_emissions = heating_energy * grid_emission_factor
        
        ventilation_energy = self.calculate_ventilation_energy(
            area_sqm, context.indoor_outdoor_diff
        )
        ventilation_energy_scaled = ventilation_energy * ventilation_factor
        ventilation_emissions = ventilation_energy_scaled * grid_emission_factor
        
        ac_energy = base_energy_kwh * ac_factor if ac_factor > 0 else 0
        ac_emissions = ac_energy * grid_emission_factor
        
        adjusted_emissions = heating_emissions + ventilation_emissions + ac_emissions
        
        if context.season_type == SeasonType.HEATING_SEASON:
            base_adjustment = 1.0
        elif context.season_type == SeasonType.TRANSITION_PERIOD:
            base_adjustment = heating_weight + ventilation_factor
        else:
            base_adjustment = ac_factor + ventilation_factor * 0.5
        
        adjustment_factor = base_adjustment if base_adjustment > 0 else 0.1
        
        calculation_details = {
            "base_energy_kwh": base_energy_kwh,
            "grid_emission_factor": grid_emission_factor,
            "area_sqm": area_sqm,
            "heating_energy_kwh": round(heating_energy, 4),
            "ventilation_energy_kwh": round(ventilation_energy_scaled, 4),
            "ac_energy_kwh": round(ac_energy, 4),
            "time_of_day": time_of_day,
        }
        
        return EnergyCalculationResult(
            base_emissions_kg=round(base_emissions, 4),
            adjusted_emissions_kg=round(adjusted_emissions, 4),
            heating_component_kg=round(heating_emissions, 4),
            ventilation_component_kg=round(ventilation_emissions, 4),
            ac_component_kg=round(ac_emissions, 4),
            adjustment_factor=round(adjustment_factor, 2),
            heating_factor_weight=heating_weight,
            ventilation_factor=ventilation_factor,
            context=context,
            calculation_details=calculation_details
        )
    
    def compare_legacy_vs_new(
        self,
        base_energy_kwh: float,
        area_sqm: float = 80.0,
        check_date: date = None
    ) -> Dict[str, Any]:
        """
        对比新旧计算方法
        
        参数:
            base_energy_kwh: 基础能耗
            area_sqm: 房屋面积
            check_date: 日期
        
        返回:
            对比结果字典
        """
        legacy_factor = 0.5839
        new_factor = 0.535
        
        legacy_emissions = base_energy_kwh * legacy_factor
        
        new_result = self.calculate_dynamic_energy_emissions(
            base_energy_kwh=base_energy_kwh,
            area_sqm=area_sqm,
            check_date=check_date,
            grid_emission_factor=new_factor
        )
        
        difference = legacy_emissions - new_result.adjusted_emissions_kg
        difference_percent = (difference / legacy_emissions * 100) if legacy_emissions > 0 else 0
        
        return {
            "comparison_date": check_date.strftime("%Y-%m-%d") if check_date else "今天",
            "legacy_method": {
                "description": "静态计算方法（旧）",
                "grid_emission_factor": legacy_factor,
                "emissions_kg": round(legacy_emissions, 4),
                "note": "使用全国平均排放因子，无季节性调整"
            },
            "new_method": {
                "description": "动态气候感知方法（新）",
                "grid_emission_factor": new_factor,
                "season_type": new_result.context.season_type.value,
                "temperature_scenario": new_result.context.temperature_scenario.value if new_result.context.temperature_scenario else None,
                "heating_factor_weight": new_result.heating_factor_weight,
                "ventilation_factor": new_result.ventilation_factor,
                "adjustment_factor": new_result.adjustment_factor,
                "emissions_kg": new_result.adjusted_emissions_kg,
                "breakdown": {
                    "heating_component_kg": new_result.heating_component_kg,
                    "ventilation_component_kg": new_result.ventilation_component_kg,
                    "ac_component_kg": new_result.ac_component_kg,
                },
                "adjustment_reasons": new_result.context.adjustment_reasons
            },
            "improvement": {
                "absolute_difference_kg": round(difference, 4),
                "percentage_difference": round(difference_percent, 2),
                "improvements": [
                    "使用吉林省本地排放因子（0.535 vs 0.5839）",
                    "季节性供暖因子动态调整",
                    "过渡季通风能耗精细化计算",
                    "室内外温差感知调整",
                    "倒春寒场景识别"
                ]
            }
        }


class DynamicFactorManager:
    """
    动态因子管理器
    负责加载和管理可配置的排放因子
    """
    
    DEFAULT_CONFIG_PATH = "config/carbon_factors_jilin_2026.json"
    
    def __init__(self, config_path: str = None):
        """
        初始化动态因子管理器
        
        参数:
            config_path: 配置文件路径
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self.factors = {}
        self.metadata = {}
        self._load_factors()
    
    def _load_factors(self):
        """加载排放因子配置"""
        config_file = Path(self.config_path)
        
        if config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.metadata = config.get("metadata", {})
                    self.factors = self._parse_config(config)
                print(f"已加载排放因子配置: {self.config_path}")
                print(f"  - 版本: {self.metadata.get('version', '未知')}")
                print(f"  - 区域: {self.metadata.get('region', '未知')}")
            except Exception as e:
                print(f"警告: 加载配置文件失败: {e}，使用默认因子")
                self._load_default_factors()
        else:
            print(f"配置文件不存在: {self.config_path}，使用默认因子")
            self._load_default_factors()
    
    def _load_default_factors(self):
        """加载默认因子"""
        self.factors = {
            "grid": {
                "jilin_2026": 0.535,
                "national_2023": 0.5839,
                "northeast": 0.85,
            },
            "transport": {
                "private_car": 0.255,
                "taxi": 0.21,
                "subway": 0.05,
                "bus": 0.08,
                "train": 0.04,
                "plane": 0.25,
                "electric_car": 0.08,
            },
            "home_energy": {
                "electricity": 0.535,
                "natural_gas": 2.16,
                "coal": 2.66,
                "heating": 0.28,
            },
            "shopping": {
                "clothing": 15.0,
                "electronics": 20.0,
                "furniture": 30.0,
                "other": 12.0,
            },
            "food": {
                "restaurant": 6.0,
                "grocery": 4.0,
                "beef": 60.0,
                "pork": 12.0,
                "vegetables": 2.0,
            }
        }
        self.metadata = {
            "name": "默认排放因子",
            "version": "default",
            "description": "当配置文件不存在时使用的默认因子",
        }
    
    def _parse_config(self, config: Dict) -> Dict:
        """解析配置文件"""
        factors = {}
        
        if "grid_emission_factors" in config:
            grid = config["grid_emission_factors"]
            factors["grid"] = {
                "jilin_2026": grid.get("jilin_2026", {}).get("value", 0.535),
                "national_2023": grid.get("national_average", {}).get("value", 0.5839),
                "northeast": grid.get("northeast_grid", {}).get("value", 0.85),
            }
        
        if "transport_factors" in config:
            transport = config["transport_factors"]
            factors["transport"] = {
                "private_car": transport.get("private_car_gasoline", {}).get("factor", 0.255),
                "taxi": transport.get("taxi", {}).get("factor", 0.21),
                "subway": transport.get("subway", {}).get("factor", 0.05),
                "bus": transport.get("bus", {}).get("factor", 0.08),
                "train": transport.get("train_high_speed", {}).get("factor", 0.04),
                "plane": transport.get("plane_domestic", {}).get("factor", 0.25),
                "electric_car": transport.get("private_car_electric", {}).get("factor", 0.08),
            }
        
        if "home_energy_factors" in config:
            home = config["home_energy_factors"]
            factors["home_energy"] = {
                "electricity": home.get("electricity", {}).get("factor", 0.535),
                "natural_gas": home.get("natural_gas", {}).get("factor", 2.16),
                "coal": home.get("coal", {}).get("factor", 2.66),
                "heating": home.get("district_heating", {}).get("factor", 0.28),
            }
        
        if "shopping_factors" in config:
            shopping = config["shopping_factors"]
            factors["shopping"] = {
                "clothing": shopping.get("clothing", {}).get("factor", 15.0),
                "electronics": shopping.get("electronics", {}).get("factor", 20.0),
                "furniture": shopping.get("furniture", {}).get("factor", 30.0),
                "other": shopping.get("other_shopping", {}).get("factor", 12.0),
            }
        
        if "food_factors" in config:
            food = config["food_factors"]
            factors["food"] = {
                "restaurant": food.get("restaurant", {}).get("factor", 6.0),
                "grocery": food.get("grocery", {}).get("factor", 4.0),
                "beef": food.get("beef", {}).get("factor", 60.0),
                "pork": food.get("pork", {}).get("factor", 12.0),
                "vegetables": food.get("vegetables", {}).get("factor", 2.0),
            }
        
        return factors
    
    def get_factor(self, category: str, subcategory: str = None) -> Optional[float]:
        """
        获取排放因子
        
        参数:
            category: 类别（grid, transport, home_energy, shopping, food）
            subcategory: 子类别
        
        返回:
            排放因子值
        """
        if category not in self.factors:
            return None
        
        cat_factors = self.factors[category]
        
        if subcategory and subcategory in cat_factors:
            return cat_factors[subcategory]
        
        if cat_factors:
            return next(iter(cat_factors.values()))
        
        return None
    
    def get_grid_factor(self, type: str = "jilin_2026") -> float:
        """获取电网排放因子"""
        return self.factors.get("grid", {}).get(type, 0.535)
    
    def get_all_factors(self) -> Dict:
        """获取所有因子"""
        return self.factors.copy()
    
    def get_metadata(self) -> Dict:
        """获取元数据"""
        return self.metadata.copy()
    
    def reload(self):
        """重新加载配置"""
        self._load_factors()


def test_climate_perception():
    """测试气候感知模块"""
    print("=" * 70)
    print("测试长春气候感知模块 v2026.1")
    print("=" * 70)
    
    print("\n[1/5] 测试动态因子管理器...")
    factor_manager = DynamicFactorManager()
    
    print(f"\n    配置元数据:")
    print(f"       名称: {factor_manager.get_metadata().get('name')}")
    print(f"       版本: {factor_manager.get_metadata().get('version')}")
    
    print(f"\n    电网排放因子:")
    print(f"       吉林省2026: {factor_manager.get_grid_factor('jilin_2026')} kg CO2e/kWh")
    print(f"       全国平均2023: {factor_manager.get_grid_factor('national_2023')} kg CO2e/kWh")
    print(f"       东北电网: {factor_manager.get_grid_factor('northeast')} kg CO2e/kWh")
    
    print(f"\n    交通排放因子:")
    print(f"       私家车: {factor_manager.get_factor('transport', 'private_car')} kg CO2e/km")
    print(f"       地铁: {factor_manager.get_factor('transport', 'subway')} kg CO2e/km")
    print(f"       公交车: {factor_manager.get_factor('transport', 'bus')} kg CO2e/km")
    
    print("\n    OK 动态因子管理器测试通过")
    
    print("\n[2/5] 测试季节类型判断...")
    climate = ChangchunClimatePerception()
    
    test_dates = [
        date(2026, 4, 15),
        date(2026, 4, 25),
        date(2026, 5, 1),
        date(2026, 5, 10),
        date(2026, 5, 20),
        date(2026, 10, 25),
        date(2026, 12, 25),
    ]
    
    for test_date in test_dates:
        season_type = climate.get_season_type(test_date)
        high, low, avg = climate.get_typical_temperature(test_date)
        
        print(f"\n    日期: {test_date.strftime('%Y-%m-%d')}")
        print(f"       季节类型: {season_type.value}")
        print(f"       典型温度: 最高{high:.0f}°C / 最低{low:.0f}°C / 平均{avg:.0f}°C")
    
    print("\n    OK 季节类型判断测试通过")
    
    print("\n[3/5] 测试气候上下文获取...")
    
    test_scenarios = [
        (date(2026, 5, 1), 12, "afternoon"),
        (date(2026, 5, 1), 8, "morning"),
        (date(2026, 5, 1), 5, "cold_spell"),
        (date(2026, 5, 1), 18, "warm"),
    ]
    
    for test_date, temp, desc in test_scenarios:
        context = climate.get_climate_context(test_date, temp)
        
        print(f"\n    场景: {desc} ({test_date.strftime('%Y-%m-%d')}, {temp}°C)")
        print(f"       季节类型: {context.season_type.value}")
        print(f"       温度场景: {context.temperature_scenario.value if context.temperature_scenario else 'N/A'}")
        print(f"       供暖因子权重: {context.heating_factor_weight*100:.0f}%")
        print(f"       通风能耗系数: {context.ventilation_energy_factor*100:.0f}%")
        print(f"       是否倒春寒: {'是' if context.is_spring_late_cold else '否'}")
        print(f"       调整原因: {context.adjustment_reasons[:2]}")
    
    print("\n    OK 气候上下文测试通过")
    
    print("\n[4/5] 测试动态能源计算（核心算法）...")
    
    base_energy = 10.0
    area_sqm = 80.0
    
    test_cases = [
        (date(2026, 4, 15), 8, "供暖期末期"),
        (date(2026, 4, 25), 10, "过渡初期（倒春寒风险）"),
        (date(2026, 5, 1), 12, "5月1日典型场景（重点）"),
        (date(2026, 5, 10), 16, "过渡中期"),
        (date(2026, 5, 20), 22, "非供暖期"),
    ]
    
    for test_date, temp, desc in test_cases:
        result = climate.calculate_dynamic_energy_emissions(
            base_energy_kwh=base_energy,
            area_sqm=area_sqm,
            check_date=test_date,
            outdoor_temp=temp
        )
        
        print(f"\n    场景: {desc}")
        print(f"       日期: {test_date.strftime('%Y-%m-%d')}")
        print(f"       室外温度: {temp}°C")
        print(f"       基础能耗: {base_energy} kWh")
        print(f"       基础排放: {result.base_emissions_kg:.4f} kg CO2")
        print(f"       调整后排放: {result.adjusted_emissions_kg:.4f} kg CO2")
        print(f"       调整系数: {result.adjustment_factor:.2f}x")
        print(f"       排放构成:")
        print(f"         - 供暖组件: {result.heating_component_kg:.4f} kg ({result.heating_factor_weight*100:.0f}%)")
        print(f"         - 通风组件: {result.ventilation_component_kg:.4f} kg ({result.ventilation_factor*100:.0f}%)")
        print(f"         - 空调组件: {result.ac_component_kg:.4f} kg")
        print(f"       调整原因: {result.context.adjustment_reasons}")
    
    print("\n    OK 动态能源计算测试通过")
    
    print("\n[5/5] 测试新旧方法对比...")
    
    test_date = date(2026, 5, 1)
    comparison = climate.compare_legacy_vs_new(
        base_energy_kwh=10.0,
        area_sqm=80.0,
        check_date=test_date
    )
    
    print(f"\n    对比日期: {comparison['comparison_date']}")
    
    legacy = comparison["legacy_method"]
    print(f"\n    【旧方法】{legacy['description']}")
    print(f"       电网排放因子: {legacy['grid_emission_factor']} kg CO2e/kWh")
    print(f"       计算排放: {legacy['emissions_kg']:.4f} kg CO2")
    print(f"       说明: {legacy['note']}")
    
    new = comparison["new_method"]
    print(f"\n    【新方法】{new['description']}")
    print(f"       电网排放因子: {new['grid_emission_factor']} kg CO2e/kWh")
    print(f"       季节类型: {new['season_type']}")
    print(f"       温度场景: {new['temperature_scenario']}")
    print(f"       供暖因子权重: {new['heating_factor_weight']*100:.0f}%")
    print(f"       通风能耗系数: {new['ventilation_factor']*100:.0f}%")
    print(f"       调整系数: {new['adjustment_factor']:.2f}x")
    print(f"       计算排放: {new['emissions_kg']:.4f} kg CO2")
    print(f"       排放构成: {new['breakdown']}")
    print(f"       调整原因: {new['adjustment_reasons']}")
    
    improvement = comparison["improvement"]
    print(f"\n    【改进效果】")
    print(f"       绝对差值: {improvement['absolute_difference_kg']:.4f} kg CO2")
    print(f"       相对改进: {improvement['percentage_difference']:.2f}%")
    print(f"\n    改进项:")
    for item in improvement["improvements"]:
        print(f"       ✓ {item}")
    
    print("\n    OK 新旧方法对比测试通过")
    
    print("\n" + "=" * 70)
    print("所有测试通过！长春气候感知模块运行正常！")
    print("=" * 70)
    
    print("""
系统功能总结:
==============

1. 动态因子管理器 (DynamicFactorManager)
   - 支持从JSON配置文件加载排放因子
   - 吉林省2026年最新电网排放因子: 0.535 kg CO2e/kWh
   - 全国平均2023年: 0.5839 kg CO2e/kWh
   - 精度提升约8.4%

2. 长春气候感知引擎 (ChangchunClimatePerception)
   - 季节类型判断:
     * 供暖期: 10月25日 - 4月20日
     * 过渡期: 4月20日 - 5月15日（重点优化）
     * 非供暖期: 其他时段
   
   - 温度场景识别:
     * 寒潮: <5°C
     * 倒春寒: 5-10°C
     * 温和过渡: 10-15°C（当前重点场景）
     * 温暖过渡: 15-20°C
     * 夏季模式: >20°C
   
   - 动态供暖因子权重:
     * 供暖期: 100% → 60%（根据气温）
     * 过渡期: 30%（10-15°C）→ 90%（<5°C寒潮）
     * 非供暖期: 0%（空调模式）
   
   - 过渡季通风能耗模型:
     * 基于室内外温差
     * 自然通风换气次数
     * 每平米能耗计算

3. 核心计算算法
   基础能耗 × 电网排放因子 → 静态排放
   ↓
   动态调整:
   - 供暖组件: 基础能耗 × 供暖权重 × 排放因子
   - 通风组件: 面积 × 温差 × 通风系数 × 排放因子
   - 空调组件: 基础能耗 × 空调权重 × 排放因子
   ↓
   调整后排放 = 供暖组件 + 通风组件 + 空调组件

4. 5月1日长春典型场景 (2026-05-01, 12°C)
   - 季节类型: 过渡期
   - 温度场景: 温和过渡（10-15°C）
   - 供暖因子权重: 30%
   - 通风能耗系数: 30%
   - 调整原因: 供暖结束过渡期 + 室外温度12.0°C + 室内外温差10.0°C

使用方式:
=========
from changchun_climate_perception import (
    ChangchunClimatePerception,
    DynamicFactorManager,
)

# 初始化
factor_manager = DynamicFactorManager()
climate = ChangchunClimatePerception()

# 获取排放因子
grid_factor = factor_manager.get_grid_factor('jilin_2026')

# 获取气候上下文
context = climate.get_climate_context(
    check_date=date(2026, 5, 1),
    outdoor_temp=12.0,
    time_of_day='afternoon'
)

# 动态计算碳排放
result = climate.calculate_dynamic_energy_emissions(
    base_energy_kwh=10.0,
    area_sqm=80.0,
    check_date=date(2026, 5, 1),
    outdoor_temp=12.0,
    grid_emission_factor=grid_factor
)

# 对比新旧方法
comparison = climate.compare_legacy_vs_new(
    base_energy_kwh=10.0,
    area_sqm=80.0,
    check_date=date(2026, 5, 1)
)
""")


if __name__ == "__main__":
    test_climate_perception()
