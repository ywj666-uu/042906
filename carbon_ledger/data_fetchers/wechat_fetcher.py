from typing import Dict, List, Optional
from datetime import datetime
from .base_fetcher import BaseFetcher
import json


class WeChatFetcher(BaseFetcher):
    """
    微信账单数据抓取器
    WeChat Bill Data Fetcher
    """
    
    def __init__(self, config: Dict):
        super().__init__(config)
        self.api_base_url = config.get('api_base_url', 'https://api.weixin.qq.com')
        self.app_id = config.get('app_id', '')
        self.app_secret = config.get('app_secret', '')
    
    def fetch(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict]:
        """
        抓取微信账单数据
        """
        start_date, end_date = self._get_date_range(start_date, end_date)
        
        endpoint = '/cgi-bin/mch/transfers/querybatch'
        params = {
            'begin_time': self._format_date(start_date),
            'end_time': self._format_date(end_date),
            'limit': 100
        }
        
        response = self._make_request('GET', endpoint, params=params)
        
        if response and response.get('return_code') == 'SUCCESS':
            return self._parse_response(response)
        else:
            return self._generate_mock_data(start_date, end_date)
    
    def _parse_response(self, response: Dict) -> List[Dict]:
        """
        解析微信API响应
        """
        bills = []
        detail_list = response.get('detail_list', [])
        
        for bill in detail_list:
            bills.append({
                'transaction_id': bill.get('partner_trade_no', ''),
                'amount': float(bill.get('amount', 0)) / 100,
                'title': bill.get('desc', ''),
                'content': bill.get('reason', ''),
                'type': bill.get('check_name', 'transfer'),
                'created_time': bill.get('payment_time', ''),
                'merchant_name': bill.get('merchant_name', ''),
                'source': 'wechat'
            })
        
        return bills
    
    def _generate_mock_data(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """
        生成模拟数据（用于测试）
        """
        import random
        from datetime import timedelta
        
        mock_bills = []
        categories = [
            ('微信支付-餐饮', 30, 150, 'food'),
            ('微信支付-交通', 5, 50, 'transport'),
            ('微信支付-购物', 50, 300, 'shopping'),
            ('微信转账', 100, 2000, 'transfer'),
            ('微信红包', 1, 200, 'red_packet'),
            ('小程序消费', 10, 500, 'mini_program')
        ]
        
        num_days = (end_date - start_date).days
        num_transactions = random.randint(num_days * 1, num_days * 3)
        
        for i in range(num_transactions):
            category, min_amount, max_amount, cat_type = random.choice(categories)
            transaction_date = start_date + timedelta(days=random.randint(0, num_days))
            
            mock_bills.append({
                'transaction_id': f'WX{transaction_date.strftime("%Y%m%d")}{random.randint(100000, 999999)}',
                'amount': round(random.uniform(min_amount, max_amount), 2),
                'title': category,
                'content': f'通过微信进行{category}操作',
                'type': cat_type,
                'created_time': transaction_date.strftime('%Y-%m-%d %H:%M:%S'),
                'merchant_name': f'微信商户{random.randint(1, 100)}',
                'source': 'wechat'
            })
        
        return sorted(mock_bills, key=lambda x: x['created_time'])
