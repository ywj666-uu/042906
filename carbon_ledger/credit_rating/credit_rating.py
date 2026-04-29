from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import numpy as np
from collections import defaultdict


@dataclass
class RatingResult:
    """
    信用评级结果
    """
    credit_score: int
    credit_rating: str
    rating_description: str
    score_breakdown: Dict[str, float]
    strengths: List[str]
    areas_for_improvement: List[str]
    recommendations: List[str]
    rating_date: str
    
    benchmark_avg_score: int
    benchmark_avg_rating: str
    percentile: float
    
    carbon_savings_potential_kg: float
    equivalent_trees: float
    equivalent_car_km: float


class CreditRatingSystem:
    """
    低碳信用评级系统
    根据用户碳足迹、减排行为等计算信用分数和评级
    """
    
    def __init__(self):
        """
        初始化信用评级系统
        """
        self.rating_scale = {
            (850, 900): {'rating': 'AAA', 'description': '卓越低碳领袖'},
            (800, 849): {'rating': 'AA', 'description': '优秀低碳先锋'},
            (750, 799): {'rating': 'A', 'description': '良好低碳践行者'},
            (700, 749): {'rating': 'BBB', 'description': '中等低碳实践者'},
            (650, 699): {'rating': 'BB', 'description': '需要改进'},
            (600, 649): {'rating': 'B', 'description': '低碳意识不足'},
            (0, 599): {'rating': 'C', 'description': '高碳风险'}
        }
        
        self.scoring_weights = {
            'current_emissions': 0.35,
            'emission_trend': 0.25,
            'low_carbon_behavior': 0.20,
            'consumption_pattern': 0.15,
            'carbon_awareness': 0.05
        }
        
        self.benchmark_data = {
            'avg_score': 680,
            'avg_rating': 'BB',
            'avg_daily_emissions_kg': 5.0,
            'percentiles': {
                90: 800,
                75: 720,
                50: 650,
                25: 580,
                10: 500
            }
        }
    
    def calculate_rating(self, emission_records: List[Dict],
                          low_carbon_actions: List[Dict] = None,
                          user_profile: Dict = None) -> RatingResult:
        """
        计算用户的低碳信用评级
        
        Args:
            emission_records: 碳排放记录列表
            low_carbon_actions: 低碳行为列表（可选）
            user_profile: 用户资料（可选）
            
        Returns:
            RatingResult: 评级结果
        """
        if low_carbon_actions is None:
            low_carbon_actions = []
        if user_profile is None:
            user_profile = {}
        
        score_breakdown = {}
        
        emissions_score = self._calculate_emissions_score(emission_records)
        score_breakdown['current_emissions'] = emissions_score
        
        trend_score = self._calculate_trend_score(emission_records)
        score_breakdown['emission_trend'] = trend_score
        
        behavior_score = self._calculate_behavior_score(low_carbon_actions)
        score_breakdown['low_carbon_behavior'] = behavior_score
        
        consumption_score = self._calculate_consumption_score(emission_records)
        score_breakdown['consumption_pattern'] = consumption_score
        
        awareness_score = self._calculate_awareness_score(user_profile, len(low_carbon_actions))
        score_breakdown['carbon_awareness'] = awareness_score
        
        total_score = int(
            emissions_score * self.scoring_weights['current_emissions'] +
            trend_score * self.scoring_weights['emission_trend'] +
            behavior_score * self.scoring_weights['low_carbon_behavior'] +
            consumption_score * self.scoring_weights['consumption_pattern'] +
            awareness_score * self.scoring_weights['carbon_awareness']
        )
        
        total_score = max(300, min(900, total_score))
        
        credit_rating, rating_description = self._get_rating(total_score)
        
        strengths = self._identify_strengths(score_breakdown, emission_records)
        areas_for_improvement = self._identify_improvement_areas(score_breakdown, emission_records)
        recommendations = self._generate_recommendations(score_breakdown, emission_records)
        
        percentile = self._calculate_percentile(total_score)
        
        daily_emissions = self._get_average_daily_emissions(emission_records)
        carbon_savings_potential = self._calculate_savings_potential(daily_emissions, total_score)
        
        equivalent_trees = carbon_savings_potential / 21.77
        equivalent_car_km = carbon_savings_potential / 0.21
        
        return RatingResult(
            credit_score=total_score,
            credit_rating=credit_rating,
            rating_description=rating_description,
            score_breakdown=score_breakdown,
            strengths=strengths,
            areas_for_improvement=areas_for_improvement,
            recommendations=recommendations,
            rating_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            benchmark_avg_score=self.benchmark_data['avg_score'],
            benchmark_avg_rating=self.benchmark_data['avg_rating'],
            percentile=percentile,
            carbon_savings_potential_kg=round(carbon_savings_potential, 2),
            equivalent_trees=round(equivalent_trees, 1),
            equivalent_car_km=round(equivalent_car_km, 0)
        )
    
    def _calculate_emissions_score(self, records: List[Dict]) -> float:
        """
        计算当前碳排分数
        """
        if not records:
            return 500.0
        
        daily_emissions = defaultdict(float)
        for record in records:
            date = record.get('date', '')
            if not date:
                time_str = record.get('time', '') or record.get('created_time', '')
                if time_str:
                    date = time_str.split()[0]
            emissions = record.get('emissions_kg', 0.0)
            if date:
                daily_emissions[date] += emissions
        
        if not daily_emissions:
            return 500.0
        
        daily_values = list(daily_emissions.values())
        avg_daily = np.mean(daily_values)
        
        score = 900 - (avg_daily - 2) * 50
        score = max(300, min(900, score))
        
        return float(score)
    
    def _calculate_trend_score(self, records: List[Dict]) -> float:
        """
        计算碳排趋势分数
        """
        if not records or len(records) < 10:
            return 600.0
        
        daily_emissions = defaultdict(float)
        for record in records:
            date = record.get('date', '')
            if not date:
                time_str = record.get('time', '') or record.get('created_time', '')
                if time_str:
                    date = time_str.split()[0]
            emissions = record.get('emissions_kg', 0.0)
            if date:
                daily_emissions[date] += emissions
        
        sorted_dates = sorted(daily_emissions.keys())
        if len(sorted_dates) < 7:
            return 600.0
        
        values = [daily_emissions[date] for date in sorted_dates]
        
        x = np.arange(len(values))
        slope, _ = np.polyfit(x, values, 1)
        
        avg_value = np.mean(values)
        relative_slope = slope / avg_value if avg_value > 0 else 0
        
        if relative_slope < -0.05:
            score = 850
        elif relative_slope < -0.02:
            score = 750
        elif abs(relative_slope) < 0.02:
            score = 600
        elif relative_slope < 0.05:
            score = 500
        else:
            score = 400
        
        return float(score)
    
    def _calculate_behavior_score(self, actions: List[Dict]) -> float:
        """
        计算低碳行为分数
        """
        if not actions:
            return 500.0
        
        action_points = {
            'public_transport': 5,
            'bike_walk': 10,
            'energy_saving': 8,
            'plant_based_diet': 15,
            'recycling': 6,
            'water_saving': 4,
            'second_hand': 10,
            'eco_products': 7,
            'carbon_offset': 20,
            'community_activity': 12
        }
        
        total_points = 0
        for action in actions:
            action_type = action.get('type', 'unknown')
            frequency = action.get('frequency', 1)
            points = action_points.get(action_type, 3)
            total_points += points * min(frequency, 7)
        
        max_possible = 100
        normalized_score = min(total_points, max_possible) / max_possible
        
        base_score = 500
        behavior_score = base_score + normalized_score * 400
        
        return float(behavior_score)
    
    def _calculate_consumption_score(self, records: List[Dict]) -> float:
        """
        计算消费模式分数
        """
        if not records:
            return 500.0
        
        category_emissions = defaultdict(float)
        total_emissions = 0.0
        
        for record in records:
            category = record.get('category', 'unknown')
            emissions = record.get('emissions_kg', 0.0)
            category_emissions[category] += emissions
            total_emissions += emissions
        
        if total_emissions == 0:
            return 500.0
        
        green_categories = {
            'bike': 1.0,
            'walk': 1.0,
            'subway': 0.8,
            'bus': 0.7,
            'public_transport': 0.8
        }
        
        high_carbon_categories = {
            'plane': 0.1,
            'taxi': 0.4,
            'private_car': 0.3,
            'beef': 0.2,
            'pork': 0.5
        }
        
        score = 0.0
        for cat, emissions in category_emissions.items():
            proportion = emissions / total_emissions
            
            if cat in green_categories:
                score += proportion * green_categories[cat] * 100
            elif cat in high_carbon_categories:
                score += proportion * high_carbon_categories[cat] * 100
            else:
                score += proportion * 50
        
        normalized_score = score / 100
        consumption_score = 300 + normalized_score * 600
        
        return float(consumption_score)
    
    def _calculate_awareness_score(self, profile: Dict, action_count: int) -> float:
        """
        计算碳意识分数
        """
        base_score = 500.0
        
        if profile.get('has_carbon_knowledge', False):
            base_score += 50
        
        if profile.get('participated_in_challenges', 0) > 0:
            base_score += 30 * min(profile.get('participated_in_challenges', 0), 5)
        
        if action_count > 0:
            base_score += 20 * min(action_count, 10)
        
        return min(900.0, base_score)
    
    def _get_rating(self, score: int) -> tuple:
        """
        根据分数获取评级
        """
        for (min_score, max_score), info in self.rating_scale.items():
            if min_score <= score <= max_score:
                return info['rating'], info['description']
        return 'C', '高碳风险'
    
    def _identify_strengths(self, score_breakdown: Dict, records: List[Dict]) -> List[str]:
        """
        识别优势项
        """
        strengths = []
        
        high_scores = [k for k, v in score_breakdown.items() if v >= 700]
        
        score_names = {
            'current_emissions': '当前碳排放水平',
            'emission_trend': '碳减排趋势',
            'low_carbon_behavior': '低碳行为参与',
            'consumption_pattern': '消费模式环保性',
            'carbon_awareness': '碳意识水平'
        }
        
        for score_key in high_scores:
            name = score_names.get(score_key, score_key)
            if score_key == 'emission_trend':
                strengths.append(f'📈 您的{name}表现优秀，碳足迹正在持续下降')
            elif score_key == 'low_carbon_behavior':
                strengths.append(f'🌟 您的{name}积极，继续保持！')
            else:
                strengths.append(f'✅ 您的{name}优于平均水平')
        
        if not strengths:
            strengths.append('📊 继续努力，您的低碳表现有很大提升空间')
        
        return strengths
    
    def _identify_improvement_areas(self, score_breakdown: Dict, records: List[Dict]) -> List[str]:
        """
        识别需要改进的领域
        """
        improvement_areas = []
        
        low_scores = [k for k, v in score_breakdown.items() if v < 600]
        
        score_names = {
            'current_emissions': '当前碳排放水平',
            'emission_trend': '碳减排趋势',
            'low_carbon_behavior': '低碳行为参与',
            'consumption_pattern': '消费模式环保性',
            'carbon_awareness': '碳意识水平'
        }
        
        for score_key in low_scores:
            name = score_names.get(score_key, score_key)
            improvement_areas.append(f'⚠️ {name}需要关注和改进')
        
        if not improvement_areas:
            improvement_areas.append('💪 继续保持良好的低碳习惯，追求更高评级')
        
        return improvement_areas
    
    def _generate_recommendations(self, score_breakdown: Dict, records: List[Dict]) -> List[str]:
        """
        生成个性化建议
        """
        recommendations = []
        
        category_emissions = defaultdict(float)
        for record in records:
            category = record.get('category', 'unknown')
            category_emissions[category] += record.get('emissions_kg', 0)
        
        high_carbon_cats = sorted(category_emissions.items(), key=lambda x: x[1], reverse=True)[:3]
        
        category_names = {
            'transport': '交通出行',
            'home_energy': '家庭能源',
            'food': '餐饮饮食',
            'shopping': '购物消费',
            'entertainment': '娱乐休闲'
        }
        
        for cat, emissions in high_carbon_cats:
            if emissions > 0:
                cat_name = category_names.get(cat, cat)
                
                if cat == 'transport':
                    recommendations.append(
                        f'🚗 【{cat_name}】是您最大的碳排放来源，建议：'
                        f'每周减少2-3次私家车使用，改用公共交通或共享单车'
                    )
                elif cat == 'home_energy':
                    recommendations.append(
                        f'💡 【{cat_name}】碳排放较高，建议：'
                        f'将空调温度夏季调高1-2℃，冬季调低1-2℃'
                    )
                elif cat == 'food':
                    recommendations.append(
                        f'🥩 【{cat_name}】碳排放较高，建议：'
                        f'每周尝试1-2天素食日，减少红肉消费'
                    )
                elif cat == 'shopping':
                    recommendations.append(
                        f'🛍️ 【{cat_name}】碳排放较高，建议：'
                        f'购买前考虑是否真正需要，优先选择二手或环保产品'
                    )
        
        recommendations.extend([
            '🌱 参与碳抵消项目，抵消无法避免的碳排放',
            '📱 持续记录您的碳足迹，追踪减排进度',
            '👥 邀请朋友一起参与低碳挑战，互相激励'
        ])
        
        return recommendations
    
    def _calculate_percentile(self, score: int) -> float:
        """
        计算用户在基准中的百分位
        """
        percentiles = self.benchmark_data['percentiles']
        
        if score >= percentiles[90]:
            return 90.0
        elif score >= percentiles[75]:
            return 75.0
        elif score >= percentiles[50]:
            return 50.0
        elif score >= percentiles[25]:
            return 25.0
        else:
            return 10.0
    
    def _get_average_daily_emissions(self, records: List[Dict]) -> float:
        """
        获取平均每日碳排放量
        """
        if not records:
            return 5.0
        
        daily_emissions = defaultdict(float)
        for record in records:
            date = record.get('date', '')
            if not date:
                time_str = record.get('time', '') or record.get('created_time', '')
                if time_str:
                    date = time_str.split()[0]
            emissions = record.get('emissions_kg', 0.0)
            if date:
                daily_emissions[date] += emissions
        
        if not daily_emissions:
            return 5.0
        
        return float(np.mean(list(daily_emissions.values())))
    
    def _calculate_savings_potential(self, daily_emissions: float, score: int) -> float:
        """
        计算年度碳减排潜力
        """
        target_daily = 3.0
        if daily_emissions <= target_daily:
            return 0.0
        
        potential_per_day = daily_emissions - target_daily
        annual_potential = potential_per_day * 365
        
        if score >= 700:
            annual_potential *= 0.5
        elif score >= 600:
            annual_potential *= 0.7
        
        return annual_potential
