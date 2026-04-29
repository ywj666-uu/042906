from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from collections import defaultdict


@dataclass
class CreditBalance:
    """
    碳额度余额
    """
    total_credits: float
    available_credits: float
    pending_credits: float
    locked_credits: float
    credit_history: List[Dict]
    last_updated: str


class CarbonCreditManager:
    """
    碳额度管理器
    管理用户的碳额度获取、存储、交易等
    """
    
    def __init__(self, user_id: str, config: Dict = None):
        """
        初始化碳额度管理器
        """
        self.user_id = user_id
        self.config = config or {}
        self.credit_history: List[Dict] = []
        self.credits_by_type: Dict[str, float] = defaultdict(float)
        
        self.credit_types = {
            'CCER': {'name': '中国核证自愿减排量', 'description': '国家核证的自愿减排项目产生的碳信用'},
            'VER': {'name': '自愿减排量', 'description': '经第三方验证的自愿减排项目产生的碳信用'},
            'PERSONAL': {'name': '个人减排额度', 'description': '个人低碳行为获得的碳信用'}
        }
    
    def add_credits(self, amount: float, credit_type: str = 'PERSONAL',
                    source: str = '', description: str = '') -> Dict:
        """
        添加碳额度
        
        Args:
            amount: 额度数量（吨CO2e）
            credit_type: 额度类型
            source: 来源
            description: 描述
            
        Returns:
            操作结果
        """
        if amount <= 0:
            return {
                'success': False,
                'message': '额度数量必须大于0'
            }
        
        transaction = {
            'id': f'CREDIT_ADD_{datetime.now().strftime("%Y%m%d%H%M%S")}',
            'type': 'ADD',
            'amount': amount,
            'credit_type': credit_type,
            'source': source,
            'description': description,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'balance_before': self.get_total_credits(),
            'balance_after': self.get_total_credits() + amount
        }
        
        self.credit_history.append(transaction)
        self.credits_by_type[credit_type] += amount
        
        return {
            'success': True,
            'message': f'成功添加 {amount} 吨碳额度',
            'transaction': transaction
        }
    
    def deduct_credits(self, amount: float, credit_type: str = None,
                        reason: str = '') -> Dict:
        """
        扣除碳额度
        
        Args:
            amount: 额度数量
            credit_type: 额度类型（None则自动扣除）
            reason: 扣除原因
            
        Returns:
            操作结果
        """
        if amount <= 0:
            return {
                'success': False,
                'message': '额度数量必须大于0'
            }
        
        available = self.get_available_credits()
        if available < amount:
            return {
                'success': False,
                'message': f'可用额度不足。可用: {available} 吨, 需要: {amount} 吨'
            }
        
        if credit_type:
            if self.credits_by_type.get(credit_type, 0) < amount:
                return {
                    'success': False,
                    'message': f'{credit_type} 类型额度不足'
                }
            self.credits_by_type[credit_type] -= amount
        else:
            remaining = amount
            for ctype in sorted(self.credits_by_type.keys()):
                if remaining <= 0:
                    break
                deduct_amount = min(remaining, self.credits_by_type[ctype])
                self.credits_by_type[ctype] -= deduct_amount
                remaining -= deduct_amount
        
        transaction = {
            'id': f'CREDIT_DEDUCT_{datetime.now().strftime("%Y%m%d%H%M%S")}',
            'type': 'DEDUCT',
            'amount': amount,
            'credit_type': credit_type or 'MIXED',
            'reason': reason,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'balance_before': self.get_total_credits() + amount,
            'balance_after': self.get_total_credits()
        }
        
        self.credit_history.append(transaction)
        
        return {
            'success': True,
            'message': f'成功扣除 {amount} 吨碳额度',
            'transaction': transaction
        }
    
    def get_balance(self) -> CreditBalance:
        """
        获取额度余额
        """
        return CreditBalance(
            total_credits=self.get_total_credits(),
            available_credits=self.get_available_credits(),
            pending_credits=0.0,
            locked_credits=0.0,
            credit_history=self.credit_history[-50:],
            last_updated=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
    
    def get_total_credits(self) -> float:
        """
        获取总碳额度
        """
        return sum(self.credits_by_type.values())
    
    def get_available_credits(self) -> float:
        """
        获取可用碳额度
        """
        return self.get_total_credits()
    
    def get_credits_by_type(self) -> Dict[str, float]:
        """
        按类型获取碳额度
        """
        return dict(self.credits_by_type)
    
    def get_transaction_history(self, limit: int = 50) -> List[Dict]:
        """
        获取交易历史
        
        Args:
            limit: 返回记录数限制
            
        Returns:
            交易历史列表
        """
        return self.credit_history[-limit:][::-1]
    
    def calculate_carbon_savings(self, emission_records: List[Dict],
                                  baseline_emissions: float) -> Dict:
        """
        计算碳减排量
        
        Args:
            emission_records: 碳排放记录
            baseline_emissions: 基准排放量
            
        Returns:
            减排计算结果
        """
        if not emission_records:
            return {
                'success': False,
                'message': '没有碳排放记录'
            }
        
        total_emissions = sum(r.get('emissions_kg', 0) for r in emission_records)
        total_emissions_ton = total_emissions / 1000
        
        baseline_ton = baseline_emissions / 1000
        
        savings_ton = max(0, baseline_ton - total_emissions_ton)
        savings_percent = (savings_ton / baseline_ton * 100) if baseline_ton > 0 else 0
        
        return {
            'success': True,
            'baseline_emissions_ton': round(baseline_ton, 4),
            'actual_emissions_ton': round(total_emissions_ton, 4),
            'savings_ton': round(savings_ton, 4),
            'savings_percent': round(savings_percent, 2),
            'equivalent_trees': round(savings_ton / 21.77, 1),
            'equivalent_car_km': round(savings_ton * 1000 / 0.21, 0)
        }
    
    def convert_savings_to_credits(self, savings_ton: float,
                                    conversion_rate: float = 0.8) -> Dict:
        """
        将碳减排量转换为碳额度
        
        Args:
            savings_ton: 减排量（吨）
            conversion_rate: 转化率（0-1之间）
            
        Returns:
            转换结果
        """
        if savings_ton <= 0:
            return {
                'success': False,
                'message': '减排量必须大于0'
            }
        
        conversion_rate = max(0, min(1, conversion_rate))
        credits_earned = savings_ton * conversion_rate
        
        result = self.add_credits(
            amount=credits_earned,
            credit_type='PERSONAL',
            source='carbon_savings_conversion',
            description=f'碳减排量转换: {savings_ton} 吨减排 → {credits_earned} 吨碳额度'
        )
        
        return {
            'success': result['success'],
            'savings_ton': savings_ton,
            'conversion_rate': conversion_rate,
            'credits_earned': credits_earned,
            'message': result.get('message', '')
        }
    
    def get_credit_statistics(self) -> Dict:
        """
        获取碳额度统计信息
        """
        total = self.get_total_credits()
        history = self.credit_history
        
        add_transactions = [t for t in history if t['type'] == 'ADD']
        deduct_transactions = [t for t in history if t['type'] == 'DEDUCT']
        
        total_added = sum(t['amount'] for t in add_transactions)
        total_deducted = sum(t['amount'] for t in deduct_transactions)
        
        return {
            'user_id': self.user_id,
            'current_balance': round(total, 4),
            'total_added': round(total_added, 4),
            'total_deducted': round(total_deducted, 4),
            'by_type': {k: round(v, 4) for k, v in self.credits_by_type.items()},
            'transaction_count': len(history),
            'last_transaction': history[-1] if history else None
        }
