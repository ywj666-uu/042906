from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from collections import defaultdict


@dataclass
class RewardOption:
    """
    权益兑换选项
    """
    id: str
    name: str
    description: str
    category: str
    required_credits: float
    actual_value: float
    stock: int
    image_url: str
    terms: str
    is_available: bool


class GreenRewardSystem:
    """
    绿色权益兑换系统
    允许用户使用碳额度兑换绿色权益
    """
    
    def __init__(self, credit_manager: 'CarbonCreditManager' = None):
        """
        初始化绿色权益系统
        """
        self.credit_manager = credit_manager
        self.reward_options = self._load_default_rewards()
        self.reward_history: List[Dict] = []
    
    def _load_default_rewards(self) -> Dict[str, RewardOption]:
        """
        加载默认权益选项
        """
        rewards = [
            RewardOption(
                id='reward_001',
                name='星巴克免费咖啡券',
                description='使用碳额度兑换一张中杯星巴克咖啡券，可在全国门店兑换任意中杯饮品',
                category='food',
                required_credits=5.0,
                actual_value=38.0,
                stock=100,
                image_url='',
                terms='有效期30天，不可退换，不可与其他优惠同享',
                is_available=True
            ),
            RewardOption(
                id='reward_002',
                name='京东购物卡50元',
                description='使用碳额度兑换50元京东E卡，可在京东商城购物使用',
                category='shopping',
                required_credits=8.0,
                actual_value=50.0,
                stock=200,
                image_url='',
                terms='有效期3年，可绑定京东账户使用',
                is_available=True
            ),
            RewardOption(
                id='reward_003',
                name='共享单车月卡',
                description='使用碳额度兑换哈啰/美团共享单车月卡，享受30天无限次骑行',
                category='transport',
                required_credits=3.0,
                actual_value=25.0,
                stock=500,
                image_url='',
                terms='有效期30天，可绑定个人账户使用',
                is_available=True
            ),
            RewardOption(
                id='reward_004',
                name='腾讯视频会员月卡',
                description='使用碳额度兑换腾讯视频VIP会员月卡，享受海量高清视频',
                category='entertainment',
                required_credits=4.0,
                actual_value=30.0,
                stock=300,
                image_url='',
                terms='有效期30天，可绑定个人账户使用',
                is_available=True
            ),
            RewardOption(
                id='reward_005',
                name='盒马鲜生20元券',
                description='使用碳额度兑换盒马鲜生20元无门槛购物券',
                category='food',
                required_credits=3.5,
                actual_value=20.0,
                stock=150,
                image_url='',
                terms='有效期14天，满20元可用',
                is_available=True
            ),
            RewardOption(
                id='reward_006',
                name='滴滴出行30元券包',
                description='使用碳额度兑换滴滴出行30元出行券包，包含多张优惠券',
                category='transport',
                required_credits=5.0,
                actual_value=30.0,
                stock=400,
                image_url='',
                terms='有效期30天，可拆分使用',
                is_available=True
            ),
            RewardOption(
                id='reward_007',
                name='环保帆布袋',
                description='使用碳额度兑换高品质环保帆布袋，替代塑料袋使用',
                category='eco_product',
                required_credits=2.0,
                actual_value=15.0,
                stock=1000,
                image_url='',
                terms='现货供应，7天内发货',
                is_available=True
            ),
            RewardOption(
                id='reward_008',
                name='植物种子套装',
                description='使用碳额度兑换有机蔬菜种子套装，包含多种易种蔬菜种子',
                category='eco_product',
                required_credits=1.5,
                actual_value=12.0,
                stock=800,
                image_url='',
                terms='现货供应，7天内发货',
                is_available=True
            ),
            RewardOption(
                id='reward_009',
                name='美团外卖20元红包',
                description='使用碳额度兑换美团外卖20元红包，可用于外卖点餐',
                category='food',
                required_credits=3.5,
                actual_value=20.0,
                stock=250,
                image_url='',
                terms='有效期14天，满20元可用',
                is_available=True
            ),
            RewardOption(
                id='reward_010',
                name='爱奇艺会员月卡',
                description='使用碳额度兑换爱奇艺黄金VIP会员月卡',
                category='entertainment',
                required_credits=4.0,
                actual_value=25.0,
                stock=200,
                image_url='',
                terms='有效期30天，可绑定账户使用',
                is_available=True
            )
        ]
        
        return {r.id: r for r in rewards}
    
    def get_available_rewards(self, category: str = None) -> List[RewardOption]:
        """
        获取可用权益列表
        
        Args:
            category: 类别筛选
            
        Returns:
            权益选项列表
        """
        available = [r for r in self.reward_options.values() if r.is_available and r.stock > 0]
        
        if category:
            available = [r for r in available if r.category == category]
        
        return available
    
    def get_reward_by_id(self, reward_id: str) -> Optional[RewardOption]:
        """
        根据ID获取权益信息
        """
        return self.reward_options.get(reward_id)
    
    def redeem_reward(self, reward_id: str, user_id: str = None) -> Dict:
        """
        兑换权益
        
        Args:
            reward_id: 权益ID
            user_id: 用户ID
            
        Returns:
            兑换结果
        """
        reward = self.get_reward_by_id(reward_id)
        
        if not reward:
            return {
                'success': False,
                'message': f'未找到权益: {reward_id}'
            }
        
        if not reward.is_available:
            return {
                'success': False,
                'message': '该权益暂不可兑换'
            }
        
        if reward.stock <= 0:
            return {
                'success': False,
                'message': '库存不足'
            }
        
        if self.credit_manager:
            available_credits = self.credit_manager.get_available_credits()
            if available_credits < reward.required_credits:
                return {
                    'success': False,
                    'message': f'碳额度不足。可用: {available_credits} 吨, 需要: {reward.required_credits} 吨'
                }
            
            deduct_result = self.credit_manager.deduct_credits(
                amount=reward.required_credits,
                reason=f'兑换权益: {reward.name}'
            )
            
            if not deduct_result['success']:
                return {
                    'success': False,
                    'message': '额度扣除失败'
                }
        
        reward.stock -= 1
        
        redemption = {
            'id': f'REDEEM_{datetime.now().strftime("%Y%m%d%H%M%S")}',
            'reward_id': reward_id,
            'reward_name': reward.name,
            'user_id': user_id,
            'credits_used': reward.required_credits,
            'value_received': reward.actual_value,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'status': 'success',
            'redemption_code': self._generate_redemption_code()
        }
        
        self.reward_history.append(redemption)
        
        return {
            'success': True,
            'message': f'成功兑换权益: {reward.name}',
            'redemption': redemption,
            'reward': {
                'id': reward.id,
                'name': reward.name,
                'description': reward.description,
                'actual_value': reward.actual_value,
                'terms': reward.terms
            }
        }
    
    def _generate_redemption_code(self) -> str:
        """
        生成兑换码
        """
        import random
        import string
        
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choice(chars) for _ in range(12))
    
    def get_redemption_history(self, user_id: str = None, limit: int = 50) -> List[Dict]:
        """
        获取兑换历史
        
        Args:
            user_id: 用户ID筛选
            limit: 返回记录数限制
            
        Returns:
            兑换历史列表
        """
        history = self.reward_history
        
        if user_id:
            history = [r for r in history if r.get('user_id') == user_id]
        
        return history[-limit:][::-1]
    
    def get_reward_categories(self) -> List[Dict]:
        """
        获取权益类别
        """
        categories = defaultdict(int)
        for reward in self.reward_options.values():
            if reward.is_available:
                categories[reward.category] += 1
        
        category_names = {
            'food': '餐饮美食',
            'shopping': '购物消费',
            'transport': '交通出行',
            'entertainment': '娱乐休闲',
            'eco_product': '环保产品'
        }
        
        return [
            {
                'category': cat,
                'name': category_names.get(cat, cat),
                'count': count
            }
            for cat, count in categories.items()
        ]
    
    def get_user_reward_summary(self, user_id: str) -> Dict:
        """
        获取用户权益兑换摘要
        """
        user_history = [r for r in self.reward_history if r.get('user_id') == user_id]
        
        if not user_history:
            return {
                'user_id': user_id,
                'total_redemptions': 0,
                'total_credits_used': 0.0,
                'total_value_received': 0.0,
                'by_category': {}
            }
        
        total_credits = sum(r.get('credits_used', 0) for r in user_history)
        total_value = sum(r.get('value_received', 0) for r in user_history)
        
        by_category = defaultdict(lambda: {'count': 0, 'credits': 0.0, 'value': 0.0})
        for r in user_history:
            reward = self.get_reward_by_id(r.get('reward_id', ''))
            if reward:
                by_category[reward.category]['count'] += 1
                by_category[reward.category]['credits'] += r.get('credits_used', 0)
                by_category[reward.category]['value'] += r.get('value_received', 0)
        
        return {
            'user_id': user_id,
            'total_redemptions': len(user_history),
            'total_credits_used': round(total_credits, 2),
            'total_value_received': round(total_value, 2),
            'by_category': dict(by_category),
            'last_redemption': user_history[-1] if user_history else None
        }
