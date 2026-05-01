from typing import Dict, List, Optional
from dataclasses import dataclass
import json


@dataclass
class CarbonFactor:
    """
    碳排放因子数据类
    Carbon Factor Data Class
    """
    category: str
    subcategory: str
    factor: float
    unit: str
    description: str
    source: str
    uncertainty: float = 0.1


class CarbonFactorLibrary:
    """
    碳排放因子库
    Carbon Factor Library
    """
    
    def __init__(self, custom_factors: Dict = None):
        """
        初始化碳排放因子库
        """
        self.factors = self._load_default_factors()
        
        if custom_factors:
            self.factors.update(custom_factors)
    
    def _load_default_factors(self) -> Dict:
        """
        加载默认碳排放因子
        数据来源：IPCC第六次评估报告、中国国家温室气体清单
        """
        return {
            'transport': {
                'taxi': CarbonFactor(
                    category='transport', subcategory='taxi',
                    factor=0.21, unit='kg CO2e/km',
                    description='出租车出行碳排放因子',
                    source='IPCC AR6', uncertainty=0.15
                ),
                'express': CarbonFactor(
                    category='transport', subcategory='express',
                    factor=0.18, unit='kg CO2e/km',
                    description='快车出行碳排放因子',
                    source='IPCC AR6', uncertainty=0.12
                ),
                'subway': CarbonFactor(
                    category='transport', subcategory='subway',
                    factor=0.05, unit='kg CO2e/km',
                    description='地铁出行碳排放因子',
                    source='中国城市轨道交通协会', uncertainty=0.10
                ),
                'bus': CarbonFactor(
                    category='transport', subcategory='bus',
                    factor=0.08, unit='kg CO2e/km',
                    description='公交车出行碳排放因子',
                    source='IPCC AR6', uncertainty=0.12
                ),
                'train': CarbonFactor(
                    category='transport', subcategory='train',
                    factor=0.04, unit='kg CO2e/km',
                    description='高铁/火车出行碳排放因子',
                    source='中国铁路总公司', uncertainty=0.08
                ),
                'plane': CarbonFactor(
                    category='transport', subcategory='plane',
                    factor=0.25, unit='kg CO2e/km',
                    description='飞机出行碳排放因子（国内航线）',
                    source='IPCC AR6', uncertainty=0.18
                ),
                'bike': CarbonFactor(
                    category='transport', subcategory='bike',
                    factor=0.00, unit='kg CO2e/km',
                    description='共享单车出行碳排放因子（几乎为零）',
                    source='假设', uncertainty=0.01
                ),
                'walk': CarbonFactor(
                    category='transport', subcategory='walk',
                    factor=0.00, unit='kg CO2e/km',
                    description='步行出行碳排放因子',
                    source='假设', uncertainty=0.00
                ),
                'private_car': CarbonFactor(
                    category='transport', subcategory='private_car',
                    factor=0.255, unit='kg CO2e/km',
                    description='私家车出行碳排放因子（汽油车）',
                    source='IPCC AR6', uncertainty=0.15
                ),
                'electric_car': CarbonFactor(
                    category='transport', subcategory='electric_car',
                    factor=0.08, unit='kg CO2e/km',
                    description='电动汽车出行碳排放因子（考虑电网排放）',
                    source='中国电网平均排放因子', uncertainty=0.12
                )
            },
            
            'shopping': {
                'clothing': CarbonFactor(
                    category='shopping', subcategory='clothing',
                    factor=15.0, unit='kg CO2e/千元',
                    description='服装消费碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.20
                ),
                'electronics': CarbonFactor(
                    category='shopping', subcategory='electronics',
                    factor=20.0, unit='kg CO2e/千元',
                    description='电子产品消费碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.25
                ),
                'furniture': CarbonFactor(
                    category='shopping', subcategory='furniture',
                    factor=30.0, unit='kg CO2e/千元',
                    description='家具消费碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.20
                ),
                'books': CarbonFactor(
                    category='shopping', subcategory='books',
                    factor=8.0, unit='kg CO2e/千元',
                    description='图书消费碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.15
                ),
                'other_shopping': CarbonFactor(
                    category='shopping', subcategory='other_shopping',
                    factor=12.0, unit='kg CO2e/千元',
                    description='其他购物消费碳排放因子',
                    source='综合估算', uncertainty=0.20
                )
            },
            
            'food': {
                'restaurant': CarbonFactor(
                    category='food', subcategory='restaurant',
                    factor=6.0, unit='kg CO2e/千元',
                    description='餐饮消费碳排放因子',
                    source='中国餐饮业碳足迹研究', uncertainty=0.18
                ),
                'grocery': CarbonFactor(
                    category='food', subcategory='grocery',
                    factor=4.0, unit='kg CO2e/千元',
                    description='超市/生鲜购物碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.15
                ),
                'beef': CarbonFactor(
                    category='food', subcategory='beef',
                    factor=60.0, unit='kg CO2e/kg',
                    description='牛肉生产碳排放因子',
                    source='IPCC AR6', uncertainty=0.25
                ),
                'pork': CarbonFactor(
                    category='food', subcategory='pork',
                    factor=12.0, unit='kg CO2e/kg',
                    description='猪肉生产碳排放因子',
                    source='IPCC AR6', uncertainty=0.18
                ),
                'chicken': CarbonFactor(
                    category='food', subcategory='chicken',
                    factor=6.9, unit='kg CO2e/kg',
                    description='鸡肉生产碳排放因子',
                    source='IPCC AR6', uncertainty=0.15
                ),
                'fish': CarbonFactor(
                    category='food', subcategory='fish',
                    factor=5.0, unit='kg CO2e/kg',
                    description='鱼类生产碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.20
                ),
                'vegetables': CarbonFactor(
                    category='food', subcategory='vegetables',
                    factor=2.0, unit='kg CO2e/kg',
                    description='蔬菜生产碳排放因子',
                    source='IPCC AR6', uncertainty=0.12
                ),
                'rice': CarbonFactor(
                    category='food', subcategory='rice',
                    factor=2.7, unit='kg CO2e/kg',
                    description='大米生产碳排放因子',
                    source='中国农业温室气体清单', uncertainty=0.15
                )
            },
            
            'home_energy': {
                'electricity': CarbonFactor(
                    category='home_energy', subcategory='electricity',
                    factor=0.5839, unit='kg CO2e/kWh',
                    description='中国电网平均碳排放因子（2023年）',
                    source='生态环境部', uncertainty=0.08
                ),
                'natural_gas': CarbonFactor(
                    category='home_energy', subcategory='natural_gas',
                    factor=2.16, unit='kg CO2e/m³',
                    description='天然气燃烧碳排放因子',
                    source='IPCC AR6', uncertainty=0.05
                ),
                'coal': CarbonFactor(
                    category='home_energy', subcategory='coal',
                    factor=2.66, unit='kg CO2e/kg',
                    description='煤炭燃烧碳排放因子',
                    source='IPCC AR6', uncertainty=0.08
                ),
                'heating': CarbonFactor(
                    category='home_energy', subcategory='heating',
                    factor=0.28, unit='kg CO2e/kWh',
                    description='集中供热碳排放因子',
                    source='中国城市供热统计', uncertainty=0.12
                ),
                'water_heating': CarbonFactor(
                    category='home_energy', subcategory='water_heating',
                    factor=0.05, unit='kg CO2e/L',
                    description='热水使用碳排放因子（基于天然气加热）',
                    source='综合估算', uncertainty=0.15
                )
            },
            
            'entertainment': {
                'movie': CarbonFactor(
                    category='entertainment', subcategory='movie',
                    factor=3.0, unit='kg CO2e/次',
                    description='电影观看碳排放因子',
                    source='综合估算', uncertainty=0.20
                ),
                'gaming': CarbonFactor(
                    category='entertainment', subcategory='gaming',
                    factor=0.1, unit='kg CO2e/小时',
                    description='电子游戏碳排放因子',
                    source='设备能耗估算', uncertainty=0.15
                ),
                'travel_entertainment': CarbonFactor(
                    category='entertainment', subcategory='travel_entertainment',
                    factor=50.0, unit='kg CO2e/千元',
                    description='旅游娱乐消费碳排放因子',
                    source='旅游业碳足迹研究', uncertainty=0.25
                )
            },
            
            'healthcare': {
                'hospital': CarbonFactor(
                    category='healthcare', subcategory='hospital',
                    factor=8.0, unit='kg CO2e/千元',
                    description='医疗服务碳排放因子',
                    source='医疗行业碳足迹研究', uncertainty=0.20
                ),
                'pharmacy': CarbonFactor(
                    category='healthcare', subcategory='pharmacy',
                    factor=15.0, unit='kg CO2e/千元',
                    description='药品消费碳排放因子',
                    source='制药行业碳足迹研究', uncertainty=0.25
                )
            },
            
            'education': {
                'tuition': CarbonFactor(
                    category='education', subcategory='tuition',
                    factor=3.0, unit='kg CO2e/千元',
                    description='教育费用碳排放因子',
                    source='综合估算', uncertainty=0.20
                ),
                'books_stationery': CarbonFactor(
                    category='education', subcategory='books_stationery',
                    factor=6.0, unit='kg CO2e/千元',
                    description='文具书本碳排放因子',
                    source='Ecoinvent数据库', uncertainty=0.18
                )
            }
        }
    
    def get_factor(self, category: str, subcategory: str = None) -> Optional[CarbonFactor]:
        """
        获取碳排放因子
        """
        category_factors = self.factors.get(category, {})
        
        if subcategory and subcategory in category_factors:
            return category_factors[subcategory]
        
        if category_factors:
            return next(iter(category_factors.values()))
        
        return None
    
    def get_all_factors(self) -> Dict:
        """
        获取所有碳排放因子
        """
        return self.factors
    
    def add_factor(self, category: str, subcategory: str, factor: CarbonFactor):
        """
        添加自定义碳排放因子
        """
        if category not in self.factors:
            self.factors[category] = {}
        self.factors[category][subcategory] = factor
    
    def calculate_emissions(self, category: str, subcategory: str, 
                             quantity: float) -> Dict:
        """
        计算碳排放量
        """
        factor = self.get_factor(category, subcategory)
        
        if factor is None:
            return {
                'emissions': 0.0,
                'factor': None,
                'unit': 'kg CO2e',
                'uncertainty': 0.0,
                'message': f'未找到 {category}/{subcategory} 的碳排放因子'
            }
        
        emissions = quantity * factor.factor
        lower_bound = emissions * (1 - factor.uncertainty)
        upper_bound = emissions * (1 + factor.uncertainty)
        
        return {
            'emissions': round(emissions, 4),
            'factor': factor.factor,
            'unit': factor.unit,
            'uncertainty': factor.uncertainty,
            'lower_bound': round(lower_bound, 4),
            'upper_bound': round(upper_bound, 4),
            'description': factor.description,
            'source': factor.source
        }
