from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
import numpy as np
from collections import defaultdict


@dataclass
class TrendAnalysisResult:
    """
    趋势分析结果
    """
    overall_trend: str
    trend_direction: int
    trend_strength: float
    average_daily_emissions: float
    emissions_change_percent: float
    best_category: str
    worst_category: str
    recommendations: List[str]
    analysis_date: str


class TrendAnalyzer:
    """
    趋势分析器
    分析碳排放历史数据的趋势变化
    """
    
    def __init__(self):
        """
        初始化趋势分析器
        """
        self.trend_thresholds = {
            'strong_reduction': -0.05,
            'moderate_reduction': -0.02,
            'stable': 0.02,
            'moderate_increase': 0.05,
            'strong_increase': float('inf')
        }
    
    def analyze(self, emission_records: List[Dict], 
                 compare_period_days: int = 30) -> TrendAnalysisResult:
        """
        分析碳排放趋势
        
        Args:
            emission_records: 碳排放记录列表
            compare_period_days: 对比周期天数
            
        Returns:
            TrendAnalysisResult: 趋势分析结果
        """
        if not emission_records:
            return TrendAnalysisResult(
                overall_trend='unknown',
                trend_direction=0,
                trend_strength=0.0,
                average_daily_emissions=0.0,
                emissions_change_percent=0.0,
                best_category='unknown',
                worst_category='unknown',
                recommendations=['请提供更多碳排放数据进行分析'],
                analysis_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            )
        
        daily_emissions = self._aggregate_daily_emissions(emission_records)
        category_emissions = self._aggregate_category_emissions(emission_records)
        
        if not daily_emissions:
            return self._create_empty_result()
        
        sorted_dates = sorted(daily_emissions.keys())
        values = [daily_emissions[date] for date in sorted_dates]
        
        if len(values) > 1:
            x = np.arange(len(values))
            slope, intercept = np.polyfit(x, values, 1)
        else:
            slope = 0.0
        
        avg_emissions = np.mean(values)
        
        old_period, new_period = self._split_periods(daily_emissions, compare_period_days)
        
        if old_period and new_period:
            old_avg = np.mean(old_period)
            new_avg = np.mean(new_period)
            change_percent = ((new_avg - old_avg) / old_avg * 100) if old_avg > 0 else 0
        else:
            change_percent = 0.0
        
        trend_direction = 0
        trend_strength = abs(slope)
        
        if slope < -self.trend_thresholds['strong_reduction'] * avg_emissions:
            overall_trend = '显著下降'
            trend_direction = -2
        elif slope < -self.trend_thresholds['moderate_reduction'] * avg_emissions:
            overall_trend = '轻微下降'
            trend_direction = -1
        elif abs(slope) < self.trend_thresholds['stable'] * avg_emissions:
            overall_trend = '基本稳定'
            trend_direction = 0
        elif slope < self.trend_thresholds['moderate_increase'] * avg_emissions:
            overall_trend = '轻微上升'
            trend_direction = 1
        else:
            overall_trend = '显著上升'
            trend_direction = 2
        
        best_category, worst_category = self._analyze_categories(category_emissions)
        
        recommendations = self._generate_recommendations(
            trend_direction,
            category_emissions,
            change_percent
        )
        
        return TrendAnalysisResult(
            overall_trend=overall_trend,
            trend_direction=trend_direction,
            trend_strength=trend_strength,
            average_daily_emissions=float(avg_emissions),
            emissions_change_percent=float(change_percent),
            best_category=best_category,
            worst_category=worst_category,
            recommendations=recommendations,
            analysis_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
    
    def _aggregate_daily_emissions(self, records: List[Dict]) -> Dict[str, float]:
        """
        按日聚合碳排放量
        """
        daily = defaultdict(float)
        for record in records:
            date = record.get('date', '')
            if not date:
                time_str = record.get('time', '') or record.get('created_time', '')
                if time_str:
                    date = time_str.split()[0]
            
            emissions = record.get('emissions_kg', 0.0)
            if date:
                daily[date] += emissions
        
        return dict(daily)
    
    def _aggregate_category_emissions(self, records: List[Dict]) -> Dict[str, Dict]:
        """
        按类别聚合碳排放量
        """
        categories = defaultdict(lambda: {'total': 0.0, 'count': 0, 'daily_totals': defaultdict(float)})
        
        for record in records:
            category = record.get('category', 'unknown')
            emissions = record.get('emissions_kg', 0.0)
            
            date = record.get('date', '')
            if not date:
                time_str = record.get('time', '') or record.get('created_time', '')
                if time_str:
                    date = time_str.split()[0]
            
            categories[category]['total'] += emissions
            categories[category]['count'] += 1
            if date:
                categories[category]['daily_totals'][date] += emissions
        
        result = {}
        for cat, data in categories.items():
            daily_values = list(data['daily_totals'].values())
            if daily_values:
                avg_daily = np.mean(daily_values)
            else:
                avg_daily = data['total'] / max(data['count'], 1)
            
            result[cat] = {
                'total_emissions': data['total'],
                'count': data['count'],
                'average_daily': avg_daily,
                'daily_values': daily_values
            }
        
        return result
    
    def _split_periods(self, daily_emissions: Dict[str, float], 
                        compare_period_days: int) -> tuple:
        """
        分割数据为新旧两个周期
        """
        sorted_dates = sorted(daily_emissions.keys())
        
        if len(sorted_dates) < 2:
            return [], []
        
        split_index = max(0, len(sorted_dates) - compare_period_days)
        
        old_dates = sorted_dates[:split_index]
        new_dates = sorted_dates[split_index:]
        
        if not old_dates:
            mid = len(sorted_dates) // 2
            old_dates = sorted_dates[:mid]
            new_dates = sorted_dates[mid:]
        
        old_period = [daily_emissions[date] for date in old_dates]
        new_period = [daily_emissions[date] for date in new_dates]
        
        return old_period, new_period
    
    def _analyze_categories(self, category_emissions: Dict[str, Dict]) -> tuple:
        """
        分析各类别表现，找出最优和最差类别
        """
        if not category_emissions:
            return 'unknown', 'unknown'
        
        category_trends = {}
        
        for cat, data in category_emissions.items():
            daily_values = data['daily_values']
            if len(daily_values) > 1:
                x = np.arange(len(daily_values))
                slope, _ = np.polyfit(x, daily_values, 1)
                category_trends[cat] = {
                    'slope': slope,
                    'avg_daily': data['average_daily']
                }
        
        if not category_trends:
            return 'unknown', 'unknown'
        
        sorted_by_trend = sorted(
            category_trends.items(),
            key=lambda x: x[1]['slope']
        )
        
        sorted_by_amount = sorted(
            category_trends.items(),
            key=lambda x: x[1]['avg_daily'],
            reverse=True
        )
        
        best_category = sorted_by_trend[0][0]
        worst_category = sorted_by_amount[0][0]
        
        return best_category, worst_category
    
    def _generate_recommendations(self, trend_direction: int,
                                    category_emissions: Dict[str, Dict],
                                    change_percent: float) -> List[str]:
        """
        生成减排建议
        """
        recommendations = []
        
        if trend_direction >= 1:
            recommendations.append(
                '⚠️ 您的碳足迹呈上升趋势，建议采取以下减排措施：'
            )
        elif trend_direction <= -1:
            recommendations.append(
                '🎉 恭喜！您的碳足迹正在下降，继续保持良好的低碳习惯！'
            )
        else:
            recommendations.append(
                '📊 您的碳足迹基本稳定，可采取以下措施进一步降低碳排放：'
            )
        
        if category_emissions:
            high_emission_cats = sorted(
                category_emissions.items(),
                key=lambda x: x[1]['average_daily'],
                reverse=True
            )[:3]
            
            category_names = {
                'transport': '交通出行',
                'home_energy': '家庭能源',
                'food': '餐饮饮食',
                'shopping': '购物消费',
                'entertainment': '娱乐休闲',
                'healthcare': '医疗健康',
                'education': '教育服务'
            }
            
            for cat, data in high_emission_cats:
                cat_name = category_names.get(cat, cat)
                
                if cat == 'transport':
                    recommendations.append(
                        f'🚗 【{cat_name}】是您最大的碳排放来源（日均{data["average_daily"]:.2f}kg CO2e），'
                        f'建议多使用公共交通、共享单车或步行'
                    )
                elif cat == 'home_energy':
                    recommendations.append(
                        f'💡 【{cat_name}】碳排放较高（日均{data["average_daily"]:.2f}kg CO2e），'
                        f'建议使用节能家电、随手关灯、合理设置空调温度'
                    )
                elif cat == 'food':
                    recommendations.append(
                        f'🍽️ 【{cat_name}】碳排放较高（日均{data["average_daily"]:.2f}kg CO2e），'
                        f'建议减少红肉消费、选择本地食材、减少食物浪费'
                    )
                elif cat == 'shopping':
                    recommendations.append(
                        f'🛍️ 【{cat_name}】碳排放较高（日均{data["average_daily"]:.2f}kg CO2e），'
                        f'建议购买二手商品、延长物品使用寿命、选择环保品牌'
                    )
        
        recommendations.extend([
            '🌱 每周选择1-2天素食日，可显著减少碳足迹',
            '🚲 短途出行优先选择共享单车或步行',
            '📱 使用电子账单替代纸质账单',
            '♻️ 做好垃圾分类，回收可再生物品'
        ])
        
        return recommendations
    
    def _create_empty_result(self) -> TrendAnalysisResult:
        """
        创建空结果
        """
        return TrendAnalysisResult(
            overall_trend='unknown',
            trend_direction=0,
            trend_strength=0.0,
            average_daily_emissions=0.0,
            emissions_change_percent=0.0,
            best_category='unknown',
            worst_category='unknown',
            recommendations=['数据不足，无法进行趋势分析'],
            analysis_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
