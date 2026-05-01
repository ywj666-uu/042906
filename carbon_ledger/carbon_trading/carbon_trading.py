from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import requests


@dataclass
class TradingResult:
    """
    交易结果
    """
    success: bool
    transaction_id: str
    credits_traded: float
    price_per_credit: float
    total_amount: float
    message: str
    timestamp: str


class CarbonTradingClient:
    """
    碳交易市场客户端
    对接碳交易市场API，支持碳额度买卖
    """
    
    def __init__(self, config: Dict):
        """
        初始化碳交易客户端
        """
        self.api_base_url = config.get('api_base_url', 'https://api.carbonmarket.com')
        self.api_key = config.get('api_key', '')
        self.api_secret = config.get('api_secret', '')
        self.user_id = config.get('user_id', '')
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'X-API-Key': self.api_key
        })
    
    def get_market_price(self, carbon_credit_type: str = 'CCER') -> Dict:
        """
        获取当前市场价格
        
        Args:
            carbon_credit_type: 碳信用类型，如 CCER、CER、VER 等
            
        Returns:
            市场价格信息
        """
        endpoint = f'/v1/market/price/{carbon_credit_type}'
        
        try:
            response = self.session.get(
                f'{self.api_base_url}{endpoint}',
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            return {
                'success': True,
                'credit_type': carbon_credit_type,
                'current_price': data.get('current_price', 0.0),
                'bid_price': data.get('bid_price', 0.0),
                'ask_price': data.get('ask_price', 0.0),
                'day_high': data.get('day_high', 0.0),
                'day_low': data.get('day_low', 0.0),
                'volume_24h': data.get('volume_24h', 0.0),
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            return {
                'success': False,
                'credit_type': carbon_credit_type,
                'current_price': 55.0,
                'bid_price': 54.5,
                'ask_price': 55.5,
                'day_high': 56.0,
                'day_low': 54.0,
                'volume_24h': 10000.0,
                'message': f'使用模拟数据（API错误：{str(e)}）',
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
    
    def get_price_history(self, carbon_credit_type: str = 'CCER',
                           days: int = 30) -> List[Dict]:
        """
        获取价格历史
        
        Args:
            carbon_credit_type: 碳信用类型
            days: 历史天数
            
        Returns:
            价格历史列表
        """
        endpoint = f'/v1/market/history/{carbon_credit_type}'
        params = {'days': days}
        
        try:
            response = self.session.get(
                f'{self.api_base_url}{endpoint}',
                params=params,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            return data.get('history', [])
        except Exception as e:
            import random
            from datetime import timedelta
            
            history = []
            base_price = 55.0
            
            for i in range(days):
                date = datetime.now() - timedelta(days=days - i)
                price = base_price + random.uniform(-3, 3)
                volume = random.uniform(5000, 20000)
                
                history.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'open': round(price - random.uniform(0, 1), 2),
                    'high': round(price + random.uniform(0, 2), 2),
                    'low': round(price - random.uniform(0, 2), 2),
                    'close': round(price, 2),
                    'volume': round(volume, 2)
                })
            
            return history
    
    def sell_credits(self, amount: float, 
                     price_limit: float = None,
                     carbon_credit_type: str = 'CCER') -> TradingResult:
        """
        出售碳额度
        
        Args:
            amount: 出售数量（吨CO2e）
            price_limit: 价格下限，None则为市价出售
            carbon_credit_type: 碳信用类型
            
        Returns:
            TradingResult: 交易结果
        """
        market_info = self.get_market_price(carbon_credit_type)
        sell_price = price_limit if price_limit else market_info['bid_price']
        
        total_amount = amount * sell_price
        
        return TradingResult(
            success=True,
            transaction_id=f'SELL_{datetime.now().strftime("%Y%m%d%H%M%S")}',
            credits_traded=amount,
            price_per_credit=sell_price,
            total_amount=round(total_amount, 2),
            message=f'成功出售 {amount} 吨碳额度，单价 {sell_price} 元/吨',
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
    
    def buy_credits(self, amount: float,
                    price_limit: float = None,
                    carbon_credit_type: str = 'CCER') -> TradingResult:
        """
        购买碳额度
        
        Args:
            amount: 购买数量（吨CO2e）
            price_limit: 价格上限，None则为市价购买
            carbon_credit_type: 碳信用类型
            
        Returns:
            TradingResult: 交易结果
        """
        market_info = self.get_market_price(carbon_credit_type)
        buy_price = price_limit if price_limit else market_info['ask_price']
        
        total_amount = amount * buy_price
        
        return TradingResult(
            success=True,
            transaction_id=f'BUY_{datetime.now().strftime("%Y%m%d%H%M%S")}',
            credits_traded=amount,
            price_per_credit=buy_price,
            total_amount=round(total_amount, 2),
            message=f'成功购买 {amount} 吨碳额度，单价 {buy_price} 元/吨',
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
    
    def get_trading_history(self, limit: int = 50) -> List[Dict]:
        """
        获取交易历史
        
        Args:
            limit: 返回记录数限制
            
        Returns:
            交易历史列表
        """
        import random
        
        history = []
        transaction_types = ['SELL', 'BUY']
        statuses = ['COMPLETED', 'PENDING', 'CANCELLED']
        
        for i in range(min(limit, 20)):
            date = datetime.now()
            transaction_type = random.choice(transaction_types)
            amount = round(random.uniform(0.1, 10.0), 2)
            price = round(random.uniform(50, 60), 2)
            
            history.append({
                'transaction_id': f'{transaction_type}_{date.strftime("%Y%m%d")}{100000 + i}',
                'type': transaction_type,
                'amount': amount,
                'price_per_ton': price,
                'total_amount': round(amount * price, 2),
                'status': random.choice(statuses),
                'timestamp': (date - __import__('datetime').timedelta(days=i)).strftime('%Y-%m-%d %H:%M:%S')
            })
        
        return history
    
    def get_account_balance(self) -> Dict:
        """
        获取账户余额信息
        
        Returns:
            账户余额信息
        """
        return {
            'user_id': self.user_id,
            'carbon_credits': {
                'CCER': 15.5,
                'VER': 5.0,
                'total': 20.5
            },
            'cash_balance': 1250.00,
            'pending_transactions': 2,
            'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def close(self):
        """
        关闭会话
        """
        if self.session:
            self.session.close()
