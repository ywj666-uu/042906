from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import numpy as np
from collections import defaultdict


@dataclass
class PredictionResult:
    """
    预测结果数据类
    """
    period_days: int
    mean_emissions_kg: float
    median_emissions_kg: float
    std_emissions_kg: float
    min_emissions_kg: float
    max_emissions_kg: float
    percentile_5: float
    percentile_25: float
    percentile_75: float
    percentile_95: float
    daily_predictions: List[Dict]
    category_predictions: Dict[str, Dict]
    num_simulations: int
    simulation_date: str


class MonteCarloPredictor:
    """
    蒙特卡洛模拟预测器
    基于历史碳排放数据预测未来碳足迹趋势
    """
    
    def __init__(self, num_simulations: int = 10000, random_seed: int = 42):
        """
        初始化蒙特卡洛预测器
        
        Args:
            num_simulations: 模拟次数
            random_seed: 随机种子
        """
        self.num_simulations = num_simulations
        self.random_seed = random_seed
        np.random.seed(random_seed)
        
        self.seasonal_patterns = self._load_seasonal_patterns()
        self.weekday_patterns = self._load_weekday_patterns()
    
    def _load_seasonal_patterns(self) -> Dict:
        """
        加载季节性模式
        基于气候、节假日等因素的碳排季节性变化
        """
        return {
            'winter': {'heating_factor': 1.4, 'transport_factor': 1.1, 'months': [11, 12, 1, 2, 3]},
            'spring': {'heating_factor': 1.0, 'transport_factor': 1.0, 'months': [4, 5]},
            'summer': {'heating_factor': 0.8, 'cooling_factor': 1.3, 'transport_factor': 0.95, 'months': [6, 7, 8]},
            'autumn': {'heating_factor': 1.0, 'transport_factor': 1.05, 'months': [9, 10]}
        }
    
    def _load_weekday_patterns(self) -> Dict:
        """
        加载周几模式
        工作日和周末的碳排放差异
        """
        return {
            0: {'factor': 1.0, 'label': 'Monday'},
            1: {'factor': 1.0, 'label': 'Tuesday'},
            2: {'factor': 1.0, 'label': 'Wednesday'},
            3: {'factor': 1.0, 'label': 'Thursday'},
            4: {'factor': 1.05, 'label': 'Friday'},
            5: {'factor': 1.2, 'label': 'Saturday'},
            6: {'factor': 1.15, 'label': 'Sunday'}
        }
    
    def analyze_historical_data(self, emission_records: List[Dict]) -> Dict:
        """
        分析历史数据，提取统计特征
        
        Args:
            emission_records: 碳排放记录列表，每条记录应包含：
                - date: 日期 (YYYY-MM-DD)
                - emissions_kg: 碳排放量
                - category: 类别（可选）
                
        Returns:
            统计特征字典
        """
        if not emission_records:
            return {
                'daily_stats': {'mean': 5.0, 'std': 1.5, 'min': 2.0, 'max': 12.0},
                'category_stats': {},
                'trend_rate': 0.0,
                'data_points': 0
            }
        
        daily_emissions = defaultdict(float)
        category_emissions = defaultdict(list)
        
        for record in emission_records:
            date = record.get('date', '')
            emissions = record.get('emissions_kg', 0.0)
            category = record.get('category', 'unknown')
            
            if date:
                daily_emissions[date] += emissions
            category_emissions[category].append(emissions)
        
        daily_values = list(daily_emissions.values())
        
        if not daily_values:
            daily_values = [5.0]
        
        category_stats = {}
        for cat, values in category_emissions.items():
            if values:
                category_stats[cat] = {
                    'mean': np.mean(values),
                    'std': np.std(values) if len(values) > 1 else 0.5,
                    'min': np.min(values),
                    'max': np.max(values),
                    'count': len(values),
                    'proportion': sum(values) / sum(daily_values) if daily_values else 0
                }
        
        if len(daily_values) > 1:
            trend_rate = np.polyfit(range(len(daily_values)), daily_values, 1)[0]
        else:
            trend_rate = 0.0
        
        return {
            'daily_stats': {
                'mean': np.mean(daily_values),
                'std': np.std(daily_values) if len(daily_values) > 1 else 1.0,
                'min': np.min(daily_values),
                'max': np.max(daily_values),
                'count': len(daily_values)
            },
            'category_stats': category_stats,
            'trend_rate': trend_rate,
            'data_points': len(daily_emissions)
        }
    
    def predict(self, emission_records: List[Dict], 
                forecast_days: int = 30) -> PredictionResult:
        """
        执行蒙特卡洛模拟预测
        
        Args:
            emission_records: 历史碳排放记录
            forecast_days: 预测天数
            
        Returns:
            PredictionResult: 预测结果
        """
        stats = self.analyze_historical_data(emission_records)
        
        daily_mean = stats['daily_stats']['mean']
        daily_std = max(stats['daily_stats']['std'], 0.1)
        trend_rate = stats['trend_rate']
        category_stats = stats['category_stats']
        
        start_date = datetime.now()
        
        all_simulations = []
        daily_results = []
        
        for day in range(forecast_days):
            prediction_date = start_date + timedelta(days=day)
            month = prediction_date.month
            weekday = prediction_date.weekday()
            
            seasonal_factor = self._get_seasonal_factor(month)
            weekday_factor = self._get_weekday_factor(weekday)
            
            trend_adjustment = 1 + (trend_rate / daily_mean) * day if daily_mean > 0 else 1
            
            base_mean = daily_mean * seasonal_factor * weekday_factor * trend_adjustment
            base_std = daily_std * seasonal_factor
            
            day_simulations = np.random.normal(
                loc=base_mean,
                scale=base_std,
                size=self.num_simulations
            )
            
            day_simulations = np.maximum(day_simulations, 0)
            
            all_simulations.extend(day_simulations)
            
            daily_results.append({
                'date': prediction_date.strftime('%Y-%m-%d'),
                'day_of_week': weekday,
                'mean': float(np.mean(day_simulations)),
                'median': float(np.median(day_simulations)),
                'std': float(np.std(day_simulations)),
                'min': float(np.min(day_simulations)),
                'max': float(np.max(day_simulations)),
                'percentile_5': float(np.percentile(day_simulations, 5)),
                'percentile_25': float(np.percentile(day_simulations, 25)),
                'percentile_75': float(np.percentile(day_simulations, 75)),
                'percentile_95': float(np.percentile(day_simulations, 95)),
                'seasonal_factor': seasonal_factor,
                'weekday_factor': weekday_factor
            })
        
        all_simulations = np.array(all_simulations)
        
        category_predictions = {}
        for cat, cat_stat in category_stats.items():
            cat_mean = cat_stat['mean'] * (forecast_days / stats['daily_stats'].get('count', 1))
            cat_std = cat_stat['std'] * np.sqrt(forecast_days / stats['daily_stats'].get('count', 1))
            
            cat_simulations = np.random.normal(loc=cat_mean, scale=cat_std, size=self.num_simulations)
            cat_simulations = np.maximum(cat_simulations, 0)
            
            category_predictions[cat] = {
                'mean': float(np.mean(cat_simulations)),
                'median': float(np.median(cat_simulations)),
                'std': float(np.std(cat_simulations)),
                'min': float(np.min(cat_simulations)),
                'max': float(np.max(cat_simulations)),
                'percentile_5': float(np.percentile(cat_simulations, 5)),
                'percentile_95': float(np.percentile(cat_simulations, 95))
            }
        
        return PredictionResult(
            period_days=forecast_days,
            mean_emissions_kg=float(np.mean(all_simulations)) * forecast_days / self.num_simulations,
            median_emissions_kg=float(np.median(all_simulations)) * forecast_days / self.num_simulations,
            std_emissions_kg=float(np.std(all_simulations)),
            min_emissions_kg=float(np.min(all_simulations)) * forecast_days / self.num_simulations,
            max_emissions_kg=float(np.max(all_simulations)) * forecast_days / self.num_simulations,
            percentile_5=float(np.percentile(all_simulations, 5)),
            percentile_25=float(np.percentile(all_simulations, 25)),
            percentile_75=float(np.percentile(all_simulations, 75)),
            percentile_95=float(np.percentile(all_simulations, 95)),
            daily_predictions=daily_results,
            category_predictions=category_predictions,
            num_simulations=self.num_simulations,
            simulation_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
    
    def _get_seasonal_factor(self, month: int) -> float:
        """
        获取季节性因子
        """
        for season, pattern in self.seasonal_patterns.items():
            if month in pattern['months']:
                factor = 1.0
                if 'heating_factor' in pattern:
                    factor *= pattern['heating_factor']
                if 'cooling_factor' in pattern:
                    factor *= pattern['cooling_factor']
                if 'transport_factor' in pattern:
                    factor = (factor + pattern['transport_factor']) / 2
                return factor
        return 1.0
    
    def _get_weekday_factor(self, weekday: int) -> float:
        """
        获取周几因子
        """
        return self.weekday_patterns.get(weekday, {}).get('factor', 1.0)
    
    def predict_with_scenarios(self, emission_records: List[Dict],
                                 forecast_days: int = 30) -> Dict:
        """
        多情景预测
        返回不同情景下的预测结果
        """
        base_result = self.predict(emission_records, forecast_days)
        
        optimistic_adjustment = 0.7
        pessimistic_adjustment = 1.4
        
        stats = self.analyze_historical_data(emission_records)
        
        optimistic_records = []
        pessimistic_records = []
        
        for record in emission_records:
            opt_record = record.copy()
            opt_record['emissions_kg'] = record['emissions_kg'] * optimistic_adjustment
            optimistic_records.append(opt_record)
            
            pess_record = record.copy()
            pess_record['emissions_kg'] = record['emissions_kg'] * pessimistic_adjustment
            pessimistic_records.append(pess_record)
        
        optimistic_result = self.predict(optimistic_records, forecast_days)
        pessimistic_result = self.predict(pessimistic_records, forecast_days)
        
        return {
            'base_case': {
                'total_emissions_kg': base_result.mean_emissions_kg,
                'range': (base_result.percentile_5 * forecast_days / self.num_simulations,
                          base_result.percentile_95 * forecast_days / self.num_simulations)
            },
            'optimistic_case': {
                'description': '采取积极减排措施（减少30%排放）',
                'total_emissions_kg': optimistic_result.mean_emissions_kg,
                'carbon_savings_kg': base_result.mean_emissions_kg - optimistic_result.mean_emissions_kg
            },
            'pessimistic_case': {
                'description': '未采取减排措施（增加40%排放）',
                'total_emissions_kg': pessimistic_result.mean_emissions_kg,
                'additional_emissions_kg': pessimistic_result.mean_emissions_kg - base_result.mean_emissions_kg
            },
            'daily_predictions': base_result.daily_predictions,
            'forecast_days': forecast_days
        }
